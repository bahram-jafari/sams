"""Grade management (FR-GRADE-001 to 015, BR-GRADE-001 to 008)."""
import csv
import time
from decimal import Decimal, InvalidOperation

from django.db import transaction

from apps.assignments.models import Assignment
from apps.audit import services as audit
from apps.core.errors import Conflict, NotFound, PermissionDenied, ValidationFailed
from apps.core.permissions import is_admin
from apps.core.rules import bands_valid, category_for, course_percentage, letter_for, q2, weights_valid
from apps.core.timeutils import now
from apps.courses.access import get_managed_course, get_visible_course, require_manager
from apps.courses.models import Course, Enrollment
from apps.exams.models import Examination
from apps.notifications import services as notifications

from .models import Grade, GradeBand, GradingRule

_band_cache = {'at': 0.0, 'bands': None}
BAND_TTL = 300


def cached_bands():
    if _band_cache['bands'] is None or time.time() - _band_cache['at'] > BAND_TTL:
        _band_cache['bands'] = [(b.min_percent, b.letter) for b in GradeBand.objects.all()]
        _band_cache['at'] = time.time()
    return _band_cache['bands']


def _clear_band_cache():
    _band_cache['bands'] = None


def _require_reason(reason):
    if len((reason or '').strip()) < 10:
        raise ValidationFailed(details={'reason': ['Enter a reason of at least 10 characters.']})


def _marks(value, maximum):
    try:
        marks = Decimal(str(value))
    except InvalidOperation:
        raise ValidationFailed(details={'marks': ['Enter a number.']})
    if marks < 0 or marks > maximum or q2(marks) != marks:
        raise ValidationFailed(details={'marks': [f'Marks must be between 0 and {maximum} with at most two decimals.']})
    return marks


def _stale(grade, sent):
    return sent is not None and grade.updated_at.replace(microsecond=0) != sent.replace(microsecond=0)


# ---------- calculation (BR-GRADE-002, 003, 005) ----------
def compute_for(enrollment, rule, only_released):
    qs = Grade.objects.filter(enrollment=enrollment).select_related('examination')
    if only_released:
        qs = qs.filter(is_released=True)
    tuples = [(category_for(g.component_type, g.examination.exam_type if g.examination_id else None), g.marks, g.max_marks)
              for g in qs]
    pct = course_percentage(tuples, rule.weights())
    return pct, letter_for(pct, cached_bands())


# ---------- grading rule and bands ----------
def get_rule(course):
    return GradingRule.objects.filter(course=course).first()


@transaction.atomic
def set_grading_rule(course_id, weights, pass_percentage, reason, actor):
    course = get_managed_course(actor, course_id, admin_allowed=True)
    if not weights_valid(weights):
        raise ValidationFailed(details={'weights': ['Each weight must be 0 to 100 and the four weights must add up to 100.']})
    released = Grade.objects.filter(enrollment__course=course, is_released=True).exists()
    existing = get_rule(course)
    if released and existing:
        if not is_admin(actor):
            raise Conflict('Weights cannot change after grades have been released.', code='RULE_LOCKED')
        _require_reason(reason)
    rule = existing or GradingRule(course=course)
    old = {k: str(v) for k, v in rule.weights().items()} if existing else None
    rule.assignment_weight, rule.midterm_weight = weights['assignment'], weights['midterm']
    rule.final_weight, rule.other_weight = weights['final'], weights['other']
    rule.pass_percentage = pass_percentage
    rule.save()
    audit.log(actor, 'GRADING_RULE_SET', 'Course', course.id, old=old, new={k: str(v) for k, v in weights.items()}, reason=reason)
    _recompute_finals(course, rule)
    return rule


@transaction.atomic
def replace_grade_bands(bands, actor):
    pairs = [(b['min_percent'], b['letter'].strip()) for b in bands]
    if not bands_valid(pairs):
        raise ValidationFailed(details={'bands': ['Use unique letters and minimums between 0 and 100, with one band starting at 0.']})
    old = [(str(b.min_percent), b.letter) for b in GradeBand.objects.all()]
    GradeBand.objects.all().delete()
    GradeBand.objects.bulk_create([GradeBand(letter=l, min_percent=m) for m, l in pairs])
    _clear_band_cache()
    audit.log(actor, 'GRADE_BANDS_REPLACED', 'GradeBand', None, old=old, new=[(str(m), l) for m, l in pairs])
    return list(GradeBand.objects.all())


# ---------- entering marks ----------
def sync_assignment_grade(enrollment, assignment, marks, actor, reason=''):
    """Called by assignments.services.mark_submission (FR-GRADE-002)."""
    grade = Grade.objects.select_for_update().filter(enrollment=enrollment, assignment=assignment).first()
    if grade is None:
        return Grade.objects.create(enrollment=enrollment, component_type='ASSIGNMENT', assignment=assignment,
                                    marks=marks, max_marks=assignment.max_marks, updated_by=actor)
    if grade.is_released and grade.marks != marks:
        _require_reason(reason)
        audit.log(actor, 'RELEASED_GRADE_CHANGED', 'Grade', grade.id, old=str(grade.marks), new=str(marks), reason=reason)
        notifications.on_commit(notifications.grades_released, enrollment.course, [enrollment.student_id], True)
    grade.marks, grade.max_marks, grade.updated_by = marks, assignment.max_marks, actor
    grade.save()
    _recompute_enrollment_final(enrollment)
    return grade


@transaction.atomic
def enter_exam_marks(exam_id, rows, reason, actor):
    exam = Examination.objects.select_related('course').filter(pk=exam_id).first()
    if exam is None:
        raise NotFound()
    get_visible_course(actor, exam.course_id)
    require_manager(actor, exam.course, admin_allowed=True)
    if exam.status == Examination.Status.CANCELLED:
        raise Conflict('This examination was cancelled.', code='EXAM_CANCELLED')
    saved, changed_students = [], []
    for row in rows:
        enr = (Enrollment.objects.filter(course=exam.course, student_id=row['student_id'])
               .exclude(status=Enrollment.Status.DROPPED).first())
        if enr is None:
            raise ValidationFailed(details={'rows': [f'Student {row["student_id"]} is not enrolled.']})
        marks = _marks(row['marks'], exam.max_marks)
        grade = Grade.objects.select_for_update().filter(enrollment=enr, examination=exam).first()
        if grade is None:
            saved.append(Grade.objects.create(enrollment=enr, component_type='EXAM', examination=exam, marks=marks,
                                              max_marks=exam.max_marks, updated_by=actor))
            continue
        if _stale(grade, row.get('updated_at')):
            raise Conflict('A mark changed since you loaded it. Reload and try again.', code='STALE_UPDATE')
        if grade.marks == marks:
            saved.append(grade)
            continue
        if grade.is_released:
            _require_reason(reason)
            audit.log(actor, 'RELEASED_GRADE_CHANGED', 'Grade', grade.id, old=str(grade.marks), new=str(marks), reason=reason)
            changed_students.append(enr.student_id)
        grade.marks, grade.max_marks, grade.updated_by = marks, exam.max_marks, actor
        grade.save()
        saved.append(grade)
    for enr in {g.enrollment_id for g in saved}:
        _recompute_enrollment_final(Enrollment.objects.get(pk=enr))
    if changed_students:
        notifications.on_commit(notifications.grades_released, exam.course, changed_students, True)
    return saved


@transaction.atomic
def change_released_grade(grade_id, marks, reason, sent_updated_at, actor):
    grade = Grade.objects.select_for_update().select_related('enrollment__course').filter(pk=grade_id).first()
    if grade is None:
        raise NotFound()
    course = grade.enrollment.course
    get_visible_course(actor, course.id)
    require_manager(actor, course, admin_allowed=True)
    marks = _marks(marks, grade.max_marks)
    if _stale(grade, sent_updated_at):
        raise Conflict('This mark changed since you loaded it. Reload and try again.', code='STALE_UPDATE')
    if grade.is_released:
        _require_reason(reason)                                                       # FR-GRADE-011
        audit.log(actor, 'RELEASED_GRADE_CHANGED', 'Grade', grade.id, old=str(grade.marks), new=str(marks), reason=reason)
        notifications.on_commit(notifications.grades_released, course, [grade.enrollment.student_id], True)
    grade.marks, grade.updated_by = marks, actor
    grade.save()
    _recompute_enrollment_final(grade.enrollment)
    return grade


# ---------- release (FR-GRADE-005, 006, 010, BR-GRADE-004) ----------
@transaction.atomic
def release_component(course_id, kind, component_id, actor):
    course = get_managed_course(actor, course_id, admin_allowed=True)
    if kind == 'assignment':
        qs = Grade.objects.filter(enrollment__course=course, assignment_id=component_id)
    elif kind == 'exam':
        qs = Grade.objects.filter(enrollment__course=course, examination_id=component_id)
    else:
        raise ValidationFailed(details={'scope': ['Use assignment, exam or final.']})
    pending = list(qs.filter(is_released=False).select_related('enrollment'))
    if not pending:
        raise Conflict('There are no unreleased grades for this component.', code='NOTHING_TO_RELEASE')
    qs.filter(is_released=False).update(is_released=True, released_at=now())
    audit.log(actor, 'GRADES_RELEASED', 'Course', course.id, new={'kind': kind, 'id': component_id, 'count': len(pending)})
    notifications.on_commit(notifications.grades_released, course, [g.enrollment.student_id for g in pending])
    return len(pending)


def _required_components(course):
    due = list(Assignment.objects.filter(course=course, status__in=['PUBLISHED', 'CLOSED'], deadline__lt=now()))
    exams = list(Examination.objects.filter(course=course, status='PUBLISHED'))
    return [('a', a.id, f'assignment:{a.id}') for a in due] + [('e', e.id, f'exam:{e.id}') for e in exams]


@transaction.atomic
def release_final(course_id, actor):
    course = get_managed_course(actor, course_id, admin_allowed=True)
    course = Course.objects.select_for_update().get(pk=course.pk)
    rule = get_rule(course)
    if rule is None:
        raise Conflict('Define the grading rule before releasing final results.', code='NO_GRADING_RULE')
    required = _required_components(course)
    enrollments = list(Enrollment.objects.filter(course=course).exclude(status='DROPPED').select_related('student__user'))
    have = {}
    for g in Grade.objects.filter(enrollment__in=enrollments):
        have.setdefault(g.enrollment_id, set()).add(('a', g.assignment_id) if g.assignment_id else ('e', g.examination_id))
    missing = [{'student_id': e.student_id, 'student_name': e.student.user.full_name, 'component': label}
               for e in enrollments for kind, cid, label in required if (kind, cid) not in have.get(e.id, set())]
    if missing:
        raise Conflict('Some due components have no grade.', code='FINAL_INCOMPLETE', details={'missing': missing})
    for e in enrollments:
        pct, letter = compute_for(e, rule, only_released=False)
        e.final_percentage, e.final_letter, e.results_released = pct, letter, True
        e.save(update_fields=['final_percentage', 'final_letter', 'results_released'])
    Grade.objects.filter(enrollment__in=enrollments, is_released=False).update(is_released=True, released_at=now())
    audit.log(actor, 'RELEASE_FINAL', 'Course', course.id, new={'students': len(enrollments)})
    notifications.on_commit(notifications.grades_released, course, [e.student_id for e in enrollments])
    return len(enrollments)


def _recompute_enrollment_final(enrollment):
    if not enrollment.results_released:
        return
    rule = get_rule(enrollment.course)
    if rule:
        pct, letter = compute_for(enrollment, rule, only_released=False)
        enrollment.final_percentage, enrollment.final_letter = pct, letter
        enrollment.save(update_fields=['final_percentage', 'final_letter'])


def _recompute_finals(course, rule):
    for e in Enrollment.objects.filter(course=course, results_released=True):
        pct, letter = compute_for(e, rule, only_released=False)
        e.final_percentage, e.final_letter = pct, letter
        e.save(update_fields=['final_percentage', 'final_letter'])


# ---------- reads ----------
def student_grades(user, course_id=None):
    qs = Enrollment.objects.filter(student_id=user.pk).select_related('course')
    if course_id:
        qs = qs.filter(course_id=course_id)
    result = []
    for e in qs.order_by('course__code'):
        rule = get_rule(e.course)
        released = (Grade.objects.filter(enrollment=e, is_released=True)
                    .select_related('assignment', 'examination').order_by('id'))
        components = [{'type': g.component_type,
                       'title': g.assignment.title if g.assignment_id else g.examination.title,
                       'marks': g.marks, 'max_marks': g.max_marks,
                       'percentage': q2(g.marks / g.max_marks * 100)} for g in released]
        if e.results_released:
            pct, letter, provisional = e.final_percentage, e.final_letter, False
        elif rule:
            pct, letter = compute_for(e, rule, only_released=True)
            provisional = True
        else:
            pct, letter, provisional = None, None, True
        passed = None if (pct is None or rule is None) else pct >= rule.pass_percentage
        result.append({'course_id': e.course_id, 'course_code': e.course.code, 'course_title': e.course.title,
                       'components': components, 'course_percentage': pct, 'letter': letter,
                       'provisional': provisional, 'passed': passed if not provisional else None})
    return result


def course_matrix(user, course_id):
    course = get_visible_course(user, course_id)
    require_manager(user, course, admin_allowed=True)
    rule = get_rule(course)
    comps = ([{'key': f'assignment:{a.id}', 'type': 'ASSIGNMENT', 'id': a.id, 'title': a.title, 'max_marks': a.max_marks,
               'category': 'assignment'}
              for a in Assignment.objects.filter(course=course).exclude(status='DRAFT').order_by('deadline', 'id')]
             + [{'key': f'exam:{x.id}', 'type': 'EXAM', 'id': x.id, 'title': x.title, 'max_marks': x.max_marks,
                 'category': category_for('EXAM', x.exam_type), 'exam_type': x.exam_type}
                for x in Examination.objects.filter(course=course).exclude(status__in=['CANCELLED', 'DRAFT'])
                .order_by('exam_date', 'id')])
    rows = []
    for e in (Enrollment.objects.filter(course=course).exclude(status='DROPPED').select_related('student__user')
              .order_by('student__user__last_name', 'id')):
        grades = {}
        for g in Grade.objects.filter(enrollment=e):
            grades[f'assignment:{g.assignment_id}' if g.assignment_id else f'exam:{g.examination_id}'] = {
                'id': g.id, 'marks': g.marks, 'is_released': g.is_released, 'updated_at': g.updated_at}
        pct, letter = compute_for(e, rule, only_released=False) if rule else (None, None)
        rows.append({'student_id': e.student_id, 'enrollment_id': e.id, 'student_number': e.student.student_number,
                     'student_name': e.student.user.full_name, 'grades': grades, 'percentage': pct, 'letter': letter,
                     'results_released': e.results_released})
    return {'course': course.code, 'rule': None if rule is None else {
        **{k: v for k, v in rule.weights().items()}, 'pass_percentage': rule.pass_percentage},
        'components': comps, 'rows': rows}


def matrix_csv_lines(matrix):
    class Echo:
        def write(self, value):
            return value
    writer = csv.writer(Echo())
    head = ['Student number', 'Name'] + [c['title'] for c in matrix['components']] + ['Course %', 'Letter']
    yield writer.writerow(head)
    for r in matrix['rows']:
        marks = [r['grades'].get(c['key'], {}).get('marks', '') for c in matrix['components']]
        yield writer.writerow([r['student_number'], r['student_name'], *marks,
                               '' if r['percentage'] is None else r['percentage'], r['letter'] or ''])

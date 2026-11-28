"""Examination scheduling (FR-EXAM-001 to 011, BR-EXAM-001 to 007)."""
import zlib

from django.db import connection, transaction

from apps.audit import services as audit
from apps.core.errors import Conflict, NotFound, PermissionDenied, ValidationFailed
from apps.core.permissions import is_student
from apps.core.timeutils import now, today_local
from apps.courses.access import get_managed_course, get_visible_course, require_manager
from apps.courses.models import Enrollment
from apps.notifications import services as notifications

from .models import Examination

TIME_FIELDS = ('exam_date', 'start_time', 'end_time', 'location')


def _validate_times(date, start, end, creating):
    if end <= start:
        raise ValidationFailed(details={'end_time': ['The end time must be later than the start time.']})
    if creating and date < today_local():
        raise ValidationFailed(details={'exam_date': ['The examination date cannot be in the past.']})


def _lock_room(location, date):
    """Serialise concurrent bookings of one room and day (D-09). PostgreSQL only; other engines skip."""
    if connection.vendor == 'postgresql':
        key = zlib.crc32(f'{location.strip().lower()}|{date}'.encode())
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(%s)', [key])


def _overlapping(date, start, end, exclude_id=None):
    qs = Examination.objects.filter(exam_date=date, start_time__lt=end, end_time__gt=start).exclude(
        status=Examination.Status.CANCELLED)
    return qs.exclude(pk=exclude_id) if exclude_id else qs


def assert_no_hard_conflict(course_id, date, start, end, location, exclude_id=None):
    """FR-EXAM-003, 004 / BR-EXAM-002, 003. Touching intervals do not overlap."""
    _lock_room(location, date)
    overlap = _overlapping(date, start, end, exclude_id)
    if overlap.filter(location__iexact=location.strip()).exists():
        raise Conflict('This room is already booked at that time.', code='ROOM_CONFLICT')
    if overlap.filter(course_id=course_id).exists():
        raise Conflict('Another examination of this course overlaps in time.', code='COURSE_OVERLAP')


def student_conflicts(exam):
    """Students of this course who have another non-cancelled examination at an overlapping time (FR-EXAM-005)."""
    mine = Enrollment.objects.filter(course=exam.course, status='ACTIVE').values('student_id')
    others = _overlapping(exam.exam_date, exam.start_time, exam.end_time, exam.pk).exclude(course=exam.course)
    result = []
    for other in others.select_related('course'):
        rows = (Enrollment.objects.filter(course=other.course, status='ACTIVE', student_id__in=mine)
                .select_related('student__user'))
        for r in rows:
            result.append({'id': r.student_id, 'name': r.student.user.full_name,
                           'other_exam': {'course': other.course.code, 'title': other.title,
                                          'start': other.start_time.strftime('%H:%M'),
                                          'end': other.end_time.strftime('%H:%M')}})
    return result


def get_exam_for_manage(user, exam_id):
    exam = Examination.objects.select_related('course').filter(pk=exam_id).first()
    if exam is None:
        raise NotFound()
    get_visible_course(user, exam.course_id)
    require_manager(user, exam.course, admin_allowed=True)
    return exam


def get_exam_for_read(user, exam_id):
    exam = Examination.objects.select_related('course').filter(pk=exam_id).first()
    if exam is None:
        raise NotFound()
    get_visible_course(user, exam.course_id)
    if is_student(user) and not student_can_see(exam):
        raise NotFound()
    return exam


def student_can_see(exam):
    """BR-EXAM-005: published, or cancelled after having been published."""
    return exam.status == Examination.Status.PUBLISHED or (
        exam.status == Examination.Status.CANCELLED and exam.published_at is not None)


@transaction.atomic
def create_exam(course_id, data, actor):
    course = get_managed_course(actor, course_id, admin_allowed=True)
    _validate_times(data['exam_date'], data['start_time'], data['end_time'], creating=True)
    assert_no_hard_conflict(course.id, data['exam_date'], data['start_time'], data['end_time'], data['location'])
    exam = Examination.objects.create(course=course, created_by=actor, **data)
    audit.log(actor, 'EXAM_CREATED', 'Examination', exam.id)
    return exam


@transaction.atomic
def update_exam(exam_id, data, actor):
    exam = get_exam_for_manage(actor, exam_id)
    if exam.status == Examination.Status.CANCELLED:
        raise Conflict('A cancelled examination cannot be changed.', code='EXAM_CANCELLED')
    if exam.status == Examination.Status.PUBLISHED and 'max_marks' in data and data['max_marks'] != exam.max_marks:
        raise Conflict('Maximum marks can only change while the examination is a draft.', code='FIELD_LOCKED')   # DI-04
    changed_schedule = any(f in data and data[f] != getattr(exam, f) for f in TIME_FIELDS)
    new = {f: data.get(f, getattr(exam, f)) for f in TIME_FIELDS}
    _validate_times(new['exam_date'], new['start_time'], new['end_time'], creating=False)
    if exam.status == Examination.Status.PUBLISHED and new['exam_date'] < today_local():
        raise ValidationFailed(details={'exam_date': ['A published examination cannot move into the past.']})  # BR-EXAM-006
    if changed_schedule:
        assert_no_hard_conflict(exam.course_id, new['exam_date'], new['start_time'], new['end_time'], new['location'], exam.pk)
    for field, value in data.items():
        setattr(exam, field, value)
    exam.save()
    if exam.status == Examination.Status.PUBLISHED and changed_schedule:
        notifications.on_commit(notifications.exam_event, exam, True)
    audit.log(actor, 'EXAM_UPDATED', 'Examination', exam.id, new=sorted(data))
    return exam


@transaction.atomic
def publish_exam(exam_id, actor, acknowledge=False):
    exam = get_exam_for_manage(actor, exam_id)
    if exam.status != Examination.Status.DRAFT:
        raise Conflict('Only a draft examination can be published.', code='NOT_DRAFT')
    assert_no_hard_conflict(exam.course_id, exam.exam_date, exam.start_time, exam.end_time, exam.location, exam.pk)
    conflicts = student_conflicts(exam)
    if conflicts and not acknowledge:
        raise Conflict(f'{len(conflicts)} student(s) have an overlapping examination.', code='STUDENT_CONFLICTS',
                       details={'students': conflicts})
    exam.status, exam.published_at = Examination.Status.PUBLISHED, now()
    exam.save(update_fields=['status', 'published_at', 'updated_at'])
    notifications.on_commit(notifications.exam_event, exam, False)
    audit.log(actor, 'EXAM_PUBLISHED', 'Examination', exam.id, new={'student_conflicts': len(conflicts)})
    return exam


@transaction.atomic
def cancel_exam(exam_id, actor):
    exam = get_exam_for_manage(actor, exam_id)
    if exam.status == Examination.Status.CANCELLED:
        raise Conflict('The examination is already cancelled.', code='EXAM_CANCELLED')
    was_published = exam.published_at is not None
    exam.status = Examination.Status.CANCELLED
    exam.save(update_fields=['status', 'updated_at'])
    if was_published:
        notifications.on_commit(notifications.exam_event, exam, True)
    audit.log(actor, 'EXAM_CANCELLED', 'Examination', exam.id)
    return exam


def exams_for_student(user, course_id=None):
    from django.db.models import Q
    qs = (Examination.objects.filter(course__in=Enrollment.objects.filter(student_id=user.pk, status='ACTIVE')
                                     .values('course_id'))
          .filter(Q(status='PUBLISHED') | Q(status='CANCELLED', published_at__isnull=False)).select_related('course'))
    return qs.filter(course_id=course_id) if course_id else qs


def conflict_report(term):
    """FR-EXAM-010: room and student conflicts among non-cancelled examinations of a term."""
    exams = list(Examination.objects.filter(course__term=term).exclude(status='CANCELLED').select_related('course')
                 .order_by('exam_date', 'start_time'))
    members = {}
    for e in Enrollment.objects.filter(course__term=term, status='ACTIVE').select_related('student__user'):
        members.setdefault(e.course_id, {})[e.student_id] = e.student.user.full_name
    report = []
    for i, a in enumerate(exams):
        for b in exams[i + 1:]:
            if b.exam_date != a.exam_date:
                break
            if not (a.start_time < b.end_time and a.end_time > b.start_time):
                continue
            if a.location.strip().lower() == b.location.strip().lower():
                report.append({'type': 'ROOM', 'date': a.exam_date, 'location': a.location,
                               'exams': [a.id, b.id], 'courses': [a.course.code, b.course.code], 'students': []})
            if a.course_id != b.course_id:
                shared = set(members.get(a.course_id, {})) & set(members.get(b.course_id, {}))
                if shared:
                    report.append({'type': 'STUDENT', 'date': a.exam_date, 'location': None, 'exams': [a.id, b.id],
                                   'courses': [a.course.code, b.course.code],
                                   'students': [members[a.course_id][s] for s in sorted(shared)]})
    return report

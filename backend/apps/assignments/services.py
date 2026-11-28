"""Assignments and submissions (FR-ASSIGN-001 to 015, BR-ASSIGN-001 to 007)."""
from decimal import Decimal, InvalidOperation

from django.db import transaction

from apps.audit import services as audit
from apps.core.errors import Conflict, DeadlinePassed, NotFound, PermissionDenied, ValidationFailed
from apps.core.permissions import is_admin, is_student, is_teacher
from apps.core.rules import q2
from apps.core.storage import delete_private, save_private, validate_upload
from apps.core.timeutils import now
from apps.courses.access import get_managed_course, get_visible_course, has_active_enrollment, require_manager
from apps.courses.models import Course, Enrollment
from apps.notifications import services as notifications

from .models import Assignment, AssignmentSubmission


# ---------- helpers ----------
def get_assignment_for_read(user, assignment_id):
    assignment = Assignment.objects.select_related('course__instructor').filter(pk=assignment_id).first()
    if assignment is None:
        raise NotFound()
    get_visible_course(user, assignment.course_id)                     # NotFound when the course is not visible
    if is_student(user) and assignment.status == Assignment.Status.DRAFT:
        raise NotFound()
    return assignment


def get_assignment_for_manage(user, assignment_id, admin_allowed=False):
    assignment = Assignment.objects.select_related('course').filter(pk=assignment_id).first()
    if assignment is None:
        raise NotFound()
    get_visible_course(user, assignment.course_id)
    require_manager(user, assignment.course, admin_allowed)
    return assignment


def _store_attachment(assignment, upload):
    validate_upload(upload)
    old = assignment.attachment_path
    assignment.attachment_path = save_private(f'attachments/{assignment.course_id}', upload)
    assignment.attachment_name = upload.name[:255]
    return old


# ---------- teacher operations ----------
@transaction.atomic
def create_assignment(course_id, data, upload, actor):
    course = get_managed_course(actor, course_id, admin_allowed=False)
    assignment = Assignment(course=course, created_by_id=actor.pk, status=Assignment.Status.DRAFT, **data)
    if upload:
        _store_attachment(assignment, upload)
    assignment.save()
    audit.log(actor, 'ASSIGNMENT_CREATED', 'Assignment', assignment.id)
    return assignment


@transaction.atomic
def publish_assignment(assignment_id, actor):
    assignment = get_assignment_for_manage(actor, assignment_id)
    if assignment.course.status != Course.Status.ACTIVE:
        raise PermissionDenied('This course is archived and read-only.', code='COURSE_ARCHIVED')
    if assignment.status != Assignment.Status.DRAFT:
        raise Conflict('Only a draft can be published.', code='NOT_DRAFT')
    if assignment.deadline <= now():
        raise ValidationFailed(details={'deadline': ['The deadline must be in the future.']})
    assignment.status = Assignment.Status.PUBLISHED
    assignment.published_at = now()
    assignment.save(update_fields=['status', 'published_at', 'updated_at'])
    notifications.on_commit(notifications.assignment_published, assignment)
    return assignment


@transaction.atomic
def update_assignment(assignment_id, data, upload, actor):
    assignment = get_assignment_for_manage(actor, assignment_id)
    if assignment.status == Assignment.Status.CLOSED:
        raise Conflict('A closed assignment cannot be edited.', code='ASSIGNMENT_CLOSED')
    extended = False
    if assignment.status == Assignment.Status.PUBLISHED:
        locked = {'max_marks', 'allow_late'} & set(data)               # DI-04
        if locked:
            raise Conflict('Maximum marks and the late-submission setting cannot change after publication.',
                           code='FIELD_LOCKED')
        if 'deadline' in data:
            if data['deadline'] <= assignment.deadline:
                raise ValidationFailed(details={'deadline': ['A deadline can only be extended.']})   # BR-ASSIGN-004
            extended = True
    for field, value in data.items():
        setattr(assignment, field, value)
    old_file = _store_attachment(assignment, upload) if upload else None
    assignment.save()
    if old_file:
        transaction.on_commit(lambda: delete_private(old_file))
    if extended:
        notifications.on_commit(notifications.assignment_published, assignment, True)
    audit.log(actor, 'ASSIGNMENT_UPDATED', 'Assignment', assignment.id, new=sorted(data))
    return assignment


@transaction.atomic
def close_assignment(assignment_id, actor):
    assignment = get_assignment_for_manage(actor, assignment_id)
    if assignment.status != Assignment.Status.PUBLISHED:
        raise Conflict('Only a published assignment can be closed.', code='NOT_PUBLISHED')
    assignment.status = Assignment.Status.CLOSED
    assignment.save(update_fields=['status', 'updated_at'])
    audit.log(actor, 'ASSIGNMENT_CLOSED', 'Assignment', assignment.id)
    return assignment


@transaction.atomic
def delete_assignment(assignment_id, actor):
    assignment = get_assignment_for_manage(actor, assignment_id)
    if assignment.status != Assignment.Status.DRAFT:
        raise Conflict('Only drafts can be deleted. Close a published assignment instead.', code='NOT_DRAFT')
    path = assignment.attachment_path
    assignment.delete()
    transaction.on_commit(lambda: delete_private(path))


# ---------- student submission (FR-ASSIGN-007 to 011, BR-ASSIGN-001 to 003) ----------
def submit_assignment(assignment_id, student, upload):
    assignment = Assignment.objects.select_related('course').filter(pk=assignment_id).first()
    if (assignment is None or assignment.status == Assignment.Status.DRAFT
            or not has_active_enrollment(student, assignment.course_id)):
        raise NotFound()
    if assignment.status == Assignment.Status.CLOSED:
        raise PermissionDenied('This assignment is closed.', code='ASSIGNMENT_CLOSED')
    current = now()                                                    # server time, UTC
    is_late = current > assignment.deadline
    if is_late and not assignment.allow_late:
        raise DeadlinePassed()
    validate_upload(upload)
    path = save_private(f'submissions/{assignment.id}', upload)
    try:
        with transaction.atomic():
            sub, created = AssignmentSubmission.objects.select_for_update().get_or_create(
                assignment=assignment, student_id=student.pk,
                defaults=dict(file_path=path, original_filename=upload.name[:255], file_size=upload.size,
                              content_type=(upload.content_type or '')[:100], submitted_at=current, is_late=is_late,
                              status=AssignmentSubmission.Status.LATE if is_late else AssignmentSubmission.Status.SUBMITTED))
            old_path = None
            if not created:
                if sub.status == AssignmentSubmission.Status.GRADED:
                    raise Conflict('This submission has already been marked.', code='ALREADY_GRADED')   # DI-03
                old_path = sub.file_path
                sub.file_path, sub.original_filename = path, upload.name[:255]
                sub.file_size, sub.content_type = upload.size, (upload.content_type or '')[:100]
                sub.submitted_at, sub.is_late = current, is_late
                sub.status = AssignmentSubmission.Status.LATE if is_late else AssignmentSubmission.Status.SUBMITTED
                sub.resubmission_count += 1
                sub.save()
            if old_path:
                transaction.on_commit(lambda: delete_private(old_path))
    except Exception:
        delete_private(path)                                           # no partial file (NFR-REL-003)
        raise
    return sub, created


@transaction.atomic
def mark_submission(submission_id, actor, marks, feedback, reason=''):
    sub = (AssignmentSubmission.objects.select_for_update().select_related('assignment__course')
           .filter(pk=submission_id).first())
    if sub is None:
        raise NotFound()
    course = sub.assignment.course
    get_visible_course(actor, course.id)
    require_manager(actor, course, admin_allowed=False)
    if course.status != Course.Status.ACTIVE:
        raise PermissionDenied('This course is archived and read-only.', code='COURSE_ARCHIVED')
    try:
        marks = Decimal(str(marks))
    except InvalidOperation:
        raise ValidationFailed(details={'marks': ['Enter a number.']})
    if marks < 0 or marks > sub.assignment.max_marks or q2(marks) != marks:
        raise ValidationFailed(details={'marks': [f'Marks must be between 0 and {sub.assignment.max_marks} with at most two decimals.']})
    enrollment = (Enrollment.objects.filter(student_id=sub.student_id, course=course)
                  .exclude(status=Enrollment.Status.DROPPED).first())
    if enrollment is None:
        raise Conflict('The student is no longer enrolled in this course.', code='NOT_ENROLLED')
    from apps.grades import services as grade_services
    grade_services.sync_assignment_grade(enrollment, sub.assignment, marks, actor, reason)
    sub.marks, sub.feedback = marks, feedback
    sub.graded_by_id, sub.graded_at, sub.status = actor.pk, now(), AssignmentSubmission.Status.GRADED
    sub.save()
    return sub


# ---------- reads ----------
def student_view_rows(user, params):
    """Assignments of the student's courses with derived status and released marks (FR-ASSIGN-006, 010, 014)."""
    from apps.grades.models import Grade
    qs = (Assignment.objects.exclude(status=Assignment.Status.DRAFT)
          .filter(course__in=Enrollment.objects.filter(student_id=user.pk).values('course_id'))
          .select_related('course'))
    if params.get('course'):
        qs = qs.filter(course_id=params['course'])
    subs = {s.assignment_id: s for s in AssignmentSubmission.objects.filter(student_id=user.pk)}
    released = {g.assignment_id: g.marks for g in Grade.objects.filter(
        enrollment__student_id=user.pk, component_type='ASSIGNMENT', is_released=True)}
    current = now()
    rows = []
    for a in qs.order_by('deadline', 'id'):
        sub = subs.get(a.id)
        overdue = sub is None and current > a.deadline
        status = sub.status if sub else 'NOT_SUBMITTED'
        row = {'id': a.id, 'course_id': a.course_id, 'course_code': a.course.code, 'title': a.title,
               'deadline': a.deadline, 'max_marks': a.max_marks, 'allow_late': a.allow_late,
               'assignment_status': a.status, 'status': status, 'overdue': overdue,
               'submitted_at': sub.submitted_at if sub else None,
               'marks': released.get(a.id), 'feedback': sub.feedback if (sub and a.id in released) else None}
        wanted = params.get('status')
        if wanted and not ((wanted == 'OVERDUE' and overdue) or (wanted != 'OVERDUE' and wanted == status)):
            continue
        rows.append(row)
    return rows


def roster_with_submissions(assignment, status=None):
    """Active students with their submission status; NOT_SUBMITTED rows form the missing-students list."""
    subs = {s.student_id: s for s in assignment.submissions.all()}
    current = now()
    rows = []
    enrollments = (Enrollment.objects.filter(course_id=assignment.course_id, status=Enrollment.Status.ACTIVE)
                   .select_related('student__user').order_by('student__user__last_name', 'id'))
    for e in enrollments:
        sub = subs.get(e.student_id)
        st = sub.status if sub else 'NOT_SUBMITTED'
        if status and status != st and not (status == 'OVERDUE' and sub is None and current > assignment.deadline):
            continue
        rows.append({'student_id': e.student_id, 'student_number': e.student.student_number,
                     'student_name': e.student.user.full_name, 'submission_id': sub.id if sub else None,
                     'status': st, 'overdue': sub is None and current > assignment.deadline,
                     'submitted_at': sub.submitted_at if sub else None, 'is_late': sub.is_late if sub else False,
                     'resubmission_count': sub.resubmission_count if sub else 0,
                     'original_filename': sub.original_filename if sub else None,
                     'marks': sub.marks if sub else None, 'feedback': sub.feedback if sub else None})
    return rows


def awaiting_marking_count(teacher):
    return AssignmentSubmission.objects.filter(
        assignment__course__instructor_id=teacher.pk, assignment__course__status='ACTIVE',
        status__in=['SUBMITTED', 'LATE']).count()

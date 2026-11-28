"""Notifications (FR-NOTIF-001 to 012). Callers invoke these through transaction.on_commit (D-06)."""
from django.db import transaction

from apps.accounts.models import User
from apps.core.errors import NotFound, PermissionDenied, ValidationFailed
from apps.core.permissions import is_admin, is_teacher
from apps.core.timeutils import now

from .models import Announcement, Notification

CHUNK = 500


def notify(recipient_ids, type_, title, message, related=None, email=True):
    """Create one in-app notification per recipient; e-mail is queued only for users who enabled it."""
    ids = list(dict.fromkeys(recipient_ids))
    prefs = dict(User.objects.filter(pk__in=ids, is_active=True).values_list('id', 'email_notifications'))
    rel_type, rel_id = related if related else (None, None)
    rows = [Notification(recipient_id=uid, type=type_, title=title[:150], message=message, related_type=rel_type,
                         related_id=rel_id,
                         email_status=Notification.EmailStatus.PENDING if (email and prefs[uid]) else Notification.EmailStatus.NONE)
            for uid in ids if uid in prefs]
    for start in range(0, len(rows), CHUNK):
        Notification.objects.bulk_create(rows[start:start + CHUNK])
    return len(rows)


def on_commit(func, *args, **kwargs):
    transaction.on_commit(lambda: func(*args, **kwargs))


def _students(course_id):
    from apps.courses.access import active_students_user_ids
    return active_students_user_ids(course_id)


def assignment_published(assignment, extended=False):
    course = assignment.course
    title = f'Deadline extended in {course.code}' if extended else f'New assignment in {course.code}'
    notify(_students(course.id), Notification.Type.ASSIGNMENT_PUBLISHED, title,
           f'{assignment.title} is due on {assignment.deadline:%d %b %Y, %H:%M}.', ('assignment', assignment.id))


def exam_event(exam, changed):
    course = exam.course
    if changed:
        notify(_students(course.id), Notification.Type.EXAM_CHANGED, 'Examination changed',
               f'{exam.title} for {course.code} was rescheduled or cancelled. Current details: {exam.exam_date:%d %b %Y} '
               f'{exam.start_time:%H:%M}, {exam.location} ({exam.status.lower()}).', ('exam', exam.id))
    else:
        notify(_students(course.id), Notification.Type.EXAM_PUBLISHED, 'Examination scheduled',
               f'{exam.title} for {course.code} on {exam.exam_date:%d %b %Y} at {exam.start_time:%H:%M}, {exam.location}.',
               ('exam', exam.id))


def grades_released(course, student_user_ids=None, changed=False):
    ids = student_user_ids if student_user_ids is not None else _students(course.id)
    title = 'A grade was changed' if changed else 'Grades released'
    message = (f'A released grade for {course.code} was corrected.' if changed
               else f'New grades are available for {course.code}.')
    notify(ids, Notification.Type.GRADE_RELEASED, title, message, ('course', course.id))


def low_attendance(student_user_id, course, percentage):
    notify([student_user_id], Notification.Type.LOW_ATTENDANCE, 'Low attendance',
           f'Your attendance in {course.code} is {percentage}%, below the required {course.low_attendance_threshold:g}%.',
           ('course', course.id))


@transaction.atomic
def create_announcements(author, course_ids, title, body):
    """Teacher: own active courses only. Administrator: given courses, or all students when none are given (DI-05)."""
    from apps.courses.models import Course
    created = []
    if is_teacher(author):
        if not course_ids:
            raise ValidationFailed(details={'course_ids': ['Choose at least one of your courses.']})
        courses = list(Course.objects.filter(pk__in=course_ids, instructor_id=author.pk, status='ACTIVE'))
        if len(courses) != len(set(course_ids)):
            raise PermissionDenied('You can only post to your own active courses.')
    elif is_admin(author):
        courses = list(Course.objects.filter(pk__in=course_ids)) if course_ids else [None]
        if course_ids and len(courses) != len(set(course_ids)):
            raise NotFound()
    else:
        raise PermissionDenied()
    for course in courses:
        ann = Announcement.objects.create(course=course, author=author, title=title, body=body)
        if course:
            recipients = _students(course.id)
        else:
            recipients = list(User.objects.filter(role='STUDENT', is_active=True).values_list('id', flat=True))
        text = body if len(body) <= 200 else body[:197] + '...'
        transaction.on_commit(lambda r=recipients, a=ann, t=text: notify(
            r, Notification.Type.ANNOUNCEMENT, a.title, t, ('announcement', a.id)))
        created.append(ann)
    return created


def visible_announcements(user):
    from apps.courses.access import courses_visible_to
    from django.db.models import Q
    qs = Announcement.objects.select_related('course', 'author')
    if is_admin(user):
        return qs
    return qs.filter(Q(course__isnull=True) | Q(course__in=courses_visible_to(user)))


def mark_read(user, notification_id):
    updated = Notification.objects.filter(pk=notification_id, recipient=user).update(is_read=True, read_at=now())
    if not updated:
        raise NotFound()


def mark_all_read(user):
    return Notification.objects.filter(recipient=user, is_read=False).update(is_read=True, read_at=now())


def unread_count(user):
    return Notification.objects.filter(recipient=user, is_read=False).count()

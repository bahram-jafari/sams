"""Object-level authorization helpers (Section 4.4). Invisible objects are NotFound, visible but
not modifiable ones are PermissionDenied."""
from apps.core.errors import NotFound, PermissionDenied
from apps.core.permissions import is_admin, is_student, is_teacher

from .models import Course, Enrollment


def courses_visible_to(user, active_only=False):
    if is_admin(user):
        return Course.objects.all()
    if is_teacher(user):
        return Course.objects.filter(instructor_id=user.pk)
    qs = Enrollment.objects.filter(student_id=user.pk)
    if active_only:
        qs = qs.filter(status=Enrollment.Status.ACTIVE)
    return Course.objects.filter(pk__in=qs.values('course_id'))


def get_visible_course(user, course_id):
    course = courses_visible_to(user).select_related('instructor__user').filter(pk=course_id).first()
    if course is None:
        raise NotFound()
    return course


def is_instructor(user, course):
    return is_teacher(user) and course.instructor_id == user.pk


def require_manager(user, course, admin_allowed=True):
    """Instructor of the course, or an Administrator where the SRS grants it."""
    if is_instructor(user, course) or (admin_allowed and is_admin(user)):
        return
    raise PermissionDenied()


def get_managed_course(user, course_id, admin_allowed=True, require_active=True):
    course = get_visible_course(user, course_id)
    require_manager(user, course, admin_allowed)
    if require_active and course.status != Course.Status.ACTIVE:
        raise PermissionDenied('This course is archived and read-only.', code='COURSE_ARCHIVED')
    return course


def has_active_enrollment(user, course_id):
    return is_student(user) and Enrollment.objects.filter(
        student_id=user.pk, course_id=course_id, status=Enrollment.Status.ACTIVE).exists()


def active_students_user_ids(course_id):
    return list(Enrollment.objects.filter(course_id=course_id, status=Enrollment.Status.ACTIVE)
                .values_list('student_id', flat=True))

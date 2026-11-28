"""Course management and enrollment (FR-COURSE-001 to 012, BR-ENR-001 to 006, BR-COURSE-001 to 005)."""
from django.db import transaction

from apps.accounts.models import Student, Teacher
from apps.audit import services as audit
from apps.core.errors import Conflict, NotFound, ValidationFailed
from apps.core.rules import schedule_has_overlap
from apps.core.timeutils import now

from .models import Course, CourseScheduleSlot, Enrollment


@transaction.atomic
def create_course(data, actor):
    if Course.objects.filter(code__iexact=data['code']).exists():
        raise ValidationFailed(details={'code': ['A course with this code already exists.']})
    course = Course.objects.create(**data)
    audit.log(actor, 'COURSE_CREATED', 'Course', course.id, new={'code': course.code})
    return course


@transaction.atomic
def update_course(course_id, data, actor):
    course = Course.objects.select_for_update().filter(pk=course_id).first()
    if course is None:
        raise NotFound()
    if course.status == Course.Status.ARCHIVED:
        raise Conflict('An archived course is read-only.', code='COURSE_ARCHIVED')
    if 'code' in data and data['code'] != course.code:
        if course.enrollments.exists():
            raise Conflict('The course code cannot change once students are enrolled.', code='CODE_LOCKED')
        if Course.objects.filter(code__iexact=data['code']).exclude(pk=course.pk).exists():
            raise ValidationFailed(details={'code': ['A course with this code already exists.']})
    for field, value in data.items():
        setattr(course, field, value)
    course.save()
    audit.log(actor, 'COURSE_UPDATED', 'Course', course.id, new=data)
    return course


@transaction.atomic
def archive_course(course_id, actor):
    course = Course.objects.select_for_update().filter(pk=course_id).first()
    if course is None:
        raise NotFound()
    if course.status == Course.Status.ARCHIVED:
        raise Conflict('The course is already archived.', code='COURSE_ARCHIVED')
    course.status = Course.Status.ARCHIVED
    course.save(update_fields=['status'])
    count = Enrollment.objects.filter(course=course, status=Enrollment.Status.ACTIVE).update(
        status=Enrollment.Status.COMPLETED)                                   # BR-ENR-006
    audit.log(actor, 'COURSE_ARCHIVED', 'Course', course.id, new={'completed_enrollments': count})
    return course


@transaction.atomic
def assign_instructor(course_id, teacher_id, actor):
    course = Course.objects.select_for_update().filter(pk=course_id).first()
    teacher = Teacher.objects.select_related('user').filter(pk=teacher_id).first()
    if course is None or teacher is None:
        raise NotFound()
    if not teacher.user.is_active:
        raise ValidationFailed(details={'teacher_id': ['This teacher account is not active.']})
    old = course.instructor_id
    course.instructor = teacher
    course.save(update_fields=['instructor'])
    audit.log(actor, 'INSTRUCTOR_ASSIGNED', 'Course', course.id, old=old, new=teacher_id)
    return course


@transaction.atomic
def set_schedule(course_id, slots, actor):
    course = Course.objects.select_for_update().filter(pk=course_id).first()
    if course is None:
        raise NotFound()
    for s in slots:
        if s['end_time'] <= s['start_time']:
            raise ValidationFailed(details={'slots': ['The end time must be later than the start time.']})
    if schedule_has_overlap([(s['weekday'], s['start_time'], s['end_time']) for s in slots]):
        raise ValidationFailed(details={'slots': ['Schedule slots of one course must not overlap.']})
    course.slots.all().delete()
    CourseScheduleSlot.objects.bulk_create([CourseScheduleSlot(course=course, **s) for s in slots])
    audit.log(actor, 'SCHEDULE_SET', 'Course', course.id, new={'slots': len(slots)})
    return list(course.slots.all())


@transaction.atomic
def enroll_students(course_id, student_ids, actor):
    """BR-ENR-001 to 004. Returns a list of (student_id, result)."""
    course = Course.objects.select_for_update().filter(pk=course_id).first()   # serialises one course (DR-INT-004)
    if course is None:
        raise NotFound()
    if course.status != Course.Status.ACTIVE:
        raise Conflict('Students can only be enrolled in active courses.', code='COURSE_NOT_ACTIVE')
    active = Enrollment.objects.filter(course=course, status=Enrollment.Status.ACTIVE).count()
    results = []
    for sid in student_ids:
        student = Student.objects.select_related('user').filter(pk=sid).first()
        if student is None:
            results.append((sid, 'NOT_FOUND'))
            continue
        if not student.user.is_active:
            results.append((sid, 'INACTIVE'))
            continue
        existing = Enrollment.objects.filter(course=course, student=student).first()
        if existing and existing.status == Enrollment.Status.ACTIVE:
            results.append((sid, 'DUPLICATE'))
            continue
        if course.capacity and active >= course.capacity:
            results.append((sid, 'COURSE_FULL'))
            continue
        if existing:                                                          # BR-ENR-002: re-activate
            existing.status, existing.dropped_at = Enrollment.Status.ACTIVE, None
            existing.save(update_fields=['status', 'dropped_at'])
        else:
            Enrollment.objects.create(course=course, student=student)
        active += 1
        results.append((sid, 'ENROLLED'))
    audit.log(actor, 'ENROLL', 'Course', course.id, new={'results': results})
    if student_ids and all(r == 'COURSE_FULL' for _, r in results):
        raise Conflict('The course is full.', code='CAPACITY_FULL')
    return results


def enroll_by_numbers(course_id, numbers, actor):
    found = {s.student_number: s.pk for s in Student.objects.filter(student_number__in=numbers)}
    ids, results, order = [], [], []
    for number in numbers:
        if number in found:
            ids.append(found[number])
            order.append(number)
        else:
            results.append({'student_number': number, 'result': 'NOT_FOUND'})
    for number, (sid, result) in zip(order, enroll_students(course_id, ids, actor)):
        results.append({'student_number': number, 'student_id': sid, 'result': result})
    return results


@transaction.atomic
def drop_enrollment(enrollment_id, actor):
    enrollment = Enrollment.objects.select_for_update().filter(pk=enrollment_id).first()
    if enrollment is None:
        raise NotFound()
    if enrollment.status != Enrollment.Status.ACTIVE:
        raise Conflict('Only active enrollments can be dropped.', code='NOT_ACTIVE')
    enrollment.status = Enrollment.Status.DROPPED
    enrollment.dropped_at = now()
    enrollment.save(update_fields=['status', 'dropped_at'])
    audit.log(actor, 'ENROLLMENT_DROPPED', 'Enrollment', enrollment.id)
    return enrollment

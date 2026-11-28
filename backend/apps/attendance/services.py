"""Attendance (FR-ATT-001 to 011, BR-ATT-001 to 005)."""
import csv
from datetime import date as date_cls

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.audit import services as audit
from apps.core.errors import Conflict, NotFound, PermissionDenied, ValidationFailed
from apps.core.permissions import is_admin
from apps.core.rules import attendance_percentage, is_low_attendance
from apps.core.timeutils import today_local
from apps.courses.access import get_managed_course, get_visible_course, require_manager
from apps.courses.models import Enrollment
from apps.notifications import services as notifications

from .models import Attendance

STATUSES = ('PRESENT', 'ABSENT', 'LATE', 'EXCUSED')


def parse_date(value):
    try:
        return date_cls.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValidationFailed(details={'date': ['Use the format YYYY-MM-DD.']})


def stats(enrollment_ids):
    """enrollment id -> counts per status (one aggregate query)."""
    rows = (Attendance.objects.filter(enrollment_id__in=enrollment_ids).order_by().values('enrollment_id')
            .annotate(present=Count('id', filter=Q(status='PRESENT')), late=Count('id', filter=Q(status='LATE')),
                      absent=Count('id', filter=Q(status='ABSENT')), excused=Count('id', filter=Q(status='EXCUSED'))))
    out = {eid: dict(present=0, late=0, absent=0, excused=0) for eid in enrollment_ids}
    for r in rows:
        out[r['enrollment_id']] = {k: r[k] for k in ('present', 'late', 'absent', 'excused')}
    return out


def percentage(counts):
    attended = counts['present'] + counts['late']
    counted = attended + counts['absent']                    # EXCUSED is excluded (BR-ATT-002)
    return attendance_percentage(attended, counted)


def _eligible_enrollments(course, session_date):
    """BR-ATT-005: enrolled on the session date (ACTIVE, or dropped after that date)."""
    rows = Enrollment.objects.filter(course=course).select_related('student__user').order_by('student__user__last_name', 'id')
    out = []
    for e in rows:
        if timezone.localtime(e.enrolled_at).date() > session_date:
            continue
        if e.status == 'DROPPED' and e.dropped_at and timezone.localtime(e.dropped_at).date() <= session_date:
            continue
        if e.status in ('ACTIVE', 'COMPLETED', 'DROPPED'):
            out.append(e)
    return out


def _check_window(actor, session_date, reason):
    if session_date > today_local():
        raise ValidationFailed(details={'session_date': ['The session date cannot be in the future.']})
    age = (today_local() - session_date).days
    if age > settings.ATTENDANCE_EDIT_WINDOW_DAYS:
        if not is_admin(actor):
            raise PermissionDenied(f'Attendance can only be recorded or changed within '
                                   f'{settings.ATTENDANCE_EDIT_WINDOW_DAYS} days. Ask an administrator.', code='EDIT_WINDOW')
        if len((reason or '').strip()) < 10:
            raise ValidationFailed(details={'reason': ['Enter a reason of at least 10 characters.']})   # FR-ATT-004


def _stale(existing, sent):
    return sent is not None and existing.updated_at.replace(microsecond=0) != sent.replace(microsecond=0)


@transaction.atomic
def record_attendance(course_id, session_date, entries, actor, reason=''):
    course = get_managed_course(actor, course_id, admin_allowed=True)
    _check_window(actor, session_date, reason)
    eligible = {e.student_id: e for e in _eligible_enrollments(course, session_date)}
    before = {eid: percentage(c) for eid, c in stats([e.id for e in eligible.values()]).items()}
    saved = []
    for entry in entries:
        enr = eligible.get(entry['student_id'])
        if enr is None:
            raise ValidationFailed(details={'entries': [f'Student {entry["student_id"]} was not enrolled on that date.']})
        existing = Attendance.objects.select_for_update().filter(enrollment=enr, session_date=session_date).first()
        if existing is None:
            saved.append(Attendance.objects.create(enrollment=enr, session_date=session_date, status=entry['status'],
                                                   recorded_by=actor))
            continue
        if _stale(existing, entry.get('updated_at')):
            raise Conflict('This record changed since you loaded it. Reload and try again.', code='STALE_UPDATE')
        if existing.status != entry['status']:
            audit.log(actor, 'ATTENDANCE_CHANGED', 'Attendance', existing.id, old=existing.status, new=entry['status'],
                      reason=reason)
            existing.status, existing.recorded_by = entry['status'], actor
            existing.save()
        saved.append(existing)
    _notify_crossings(course, before, eligible)
    return saved


def _notify_crossings(course, before, eligible):
    after = {eid: percentage(c) for eid, c in stats(list(before)).items()}
    for e in eligible.values():
        was_low = is_low_attendance(before.get(e.id), course.low_attendance_threshold)
        now_low = is_low_attendance(after.get(e.id), course.low_attendance_threshold)
        if now_low and not was_low:                                       # FR-ATT-009: once per crossing
            notifications.on_commit(notifications.low_attendance, e.student_id, course, after[e.id])


@transaction.atomic
def correct_attendance(attendance_id, status, sent_updated_at, reason, actor):
    record = Attendance.objects.select_for_update().select_related('enrollment__course').filter(pk=attendance_id).first()
    if record is None:
        raise NotFound()
    course = record.enrollment.course
    get_visible_course(actor, course.id)
    require_manager(actor, course, admin_allowed=True)
    _check_window(actor, record.session_date, reason)
    if _stale(record, sent_updated_at):
        raise Conflict('This record changed since you loaded it. Reload and try again.', code='STALE_UPDATE')
    before = {record.enrollment_id: percentage(stats([record.enrollment_id])[record.enrollment_id])}
    if record.status != status:
        audit.log(actor, 'ATTENDANCE_CHANGED', 'Attendance', record.id, old=record.status, new=status, reason=reason)
        record.status, record.recorded_by = status, actor
        record.save()
        _notify_crossings(course, before, {record.enrollment.student_id: record.enrollment})
    return record


def attendance_sheet(user, course_id, session_date):
    course = get_visible_course(user, course_id)
    require_manager(user, course, admin_allowed=True)
    existing = {a.enrollment_id: a for a in Attendance.objects.filter(enrollment__course=course, session_date=session_date)}
    return [{'enrollment_id': e.id, 'student_id': e.student_id, 'student_number': e.student.student_number,
             'student_name': e.student.user.full_name, 'attendance_id': existing[e.id].id if e.id in existing else None,
             'status': existing[e.id].status if e.id in existing else None,
             'updated_at': existing[e.id].updated_at if e.id in existing else None}
            for e in _eligible_enrollments(course, session_date)]


def course_summary(user, course_id, low_only=False):
    course = get_visible_course(user, course_id)
    require_manager(user, course, admin_allowed=True)
    enrollments = list(Enrollment.objects.filter(course=course, status='ACTIVE').select_related('student__user')
                       .order_by('student__user__last_name', 'id'))
    counts = stats([e.id for e in enrollments])
    rows = []
    for e in enrollments:
        pct = percentage(counts[e.id])
        low = is_low_attendance(pct, course.low_attendance_threshold)
        if low_only and not low:
            continue
        rows.append({'student_id': e.student_id, 'student_number': e.student.student_number,
                     'student_name': e.student.user.full_name, **counts[e.id], 'percentage': pct, 'low': low})
    return course, rows


def write_summary_csv(course, rows, out):
    writer = csv.writer(out)
    writer.writerow(['Student number', 'Name', 'Present', 'Late', 'Absent', 'Excused', 'Percentage', 'Low attendance'])
    for r in rows:
        writer.writerow([r['student_number'], r['student_name'], r['present'], r['late'], r['absent'], r['excused'],
                         '' if r['percentage'] is None else r['percentage'], 'yes' if r['low'] else 'no'])


def my_attendance(user, course_id=None):
    qs = Enrollment.objects.filter(student_id=user.pk).select_related('course')
    if course_id:
        qs = qs.filter(course_id=course_id)
    result = []
    for e in qs.order_by('course__code'):
        c = stats([e.id])[e.id]
        pct = percentage(c)
        history = Attendance.objects.filter(enrollment=e).order_by('-session_date').values('session_date', 'status')
        result.append({'course_id': e.course_id, 'course_code': e.course.code, 'course_title': e.course.title,
                       'enrollment_status': e.status, 'threshold': e.course.low_attendance_threshold, **c,
                       'percentage': pct, 'low': is_low_attendance(pct, e.course.low_attendance_threshold),
                       'history': list(history)})
    return result

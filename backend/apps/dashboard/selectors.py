"""Read-only aggregates for the dashboards (FR-DASH-001 to 011)."""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Count

from apps.accounts.models import User
from apps.assignments.models import Assignment, AssignmentSubmission
from apps.attendance import services as attendance
from apps.audit.models import AuditLog
from apps.core.rules import is_low_attendance, q2
from apps.core.timeutils import now, today_local
from apps.courses.models import Course, Enrollment
from apps.exams.models import Examination
from apps.grades import services as grades


def student_dashboard(user):
    today, current = today_local(), now()
    horizon = today + timedelta(days=settings.DASHBOARD_UPCOMING_DAYS)
    enrollments = list(Enrollment.objects.filter(student_id=user.pk, status='ACTIVE').select_related('course'))
    course_ids = [e.course_id for e in enrollments]
    assignments = list(Assignment.objects.filter(course_id__in=course_ids).exclude(status='DRAFT'))
    submitted = set(AssignmentSubmission.objects.filter(student_id=user.pk, assignment__in=assignments)
                    .values_list('assignment_id', flat=True))
    counts = attendance.stats([e.id for e in enrollments])
    grade_rows = {g['course_id']: g for g in grades.student_grades(user)}
    exams = (Examination.objects.filter(course_id__in=course_ids, status='PUBLISHED', exam_date__gte=today,
                                        exam_date__lte=horizon).select_related('course').order_by('exam_date', 'start_time'))
    courses, percentages = [], []
    for e in enrollments:
        mine = [a for a in assignments if a.course_id == e.course_id]
        pct = attendance.percentage(counts[e.id])
        g = grade_rows.get(e.course_id, {})
        if g.get('course_percentage') is not None:
            percentages.append(g['course_percentage'])
        courses.append({
            'course_id': e.course_id, 'code': e.course.code, 'title': e.course.title,
            'attendance_percentage': pct, 'attendance_threshold': e.course.low_attendance_threshold,
            'attendance_low': is_low_attendance(pct, e.course.low_attendance_threshold),
            'course_percentage': g.get('course_percentage'), 'letter': g.get('letter'),
            'provisional': g.get('provisional', True),
            'assignments_total': len(mine), 'assignments_submitted': sum(1 for a in mine if a.id in submitted),
            'assignments_overdue': sum(1 for a in mine if a.id not in submitted and a.deadline < current)})
    open_assignments = sum(1 for a in assignments if a.id not in submitted and a.deadline >= current
                           and a.status == 'PUBLISHED')
    average = q2(sum(percentages, Decimal(0)) / len(percentages)) if percentages else None
    return {'role': 'STUDENT',
            'cards': {'enrolled_courses': len(enrollments), 'open_assignments': open_assignments,
                      'upcoming_exams': exams.count(), 'average_percentage': average},
            'courses': courses,
            'upcoming_exams': [{'exam_id': x.id, 'course_code': x.course.code, 'title': x.title, 'date': x.exam_date,
                                'start': x.start_time.strftime('%H:%M'), 'end': x.end_time.strftime('%H:%M'),
                                'location': x.location} for x in exams],
            'upcoming_days': settings.DASHBOARD_UPCOMING_DAYS}


def teacher_dashboard(user):
    today = today_local()
    horizon = today + timedelta(days=settings.DASHBOARD_UPCOMING_DAYS)
    courses = list(Course.objects.filter(instructor_id=user.pk, status='ACTIVE')
                   .annotate(students=Count('enrollments')).order_by('code'))
    low = []
    for c in courses:
        _, rows = attendance.course_summary(user, c.id, low_only=True)
        if rows:
            low.append({'course_id': c.id, 'code': c.code, 'students': [r['student_name'] for r in rows]})
    from apps.assignments.services import awaiting_marking_count
    exams = (Examination.objects.filter(course__in=courses, exam_date__gte=today, exam_date__lte=horizon)
             .exclude(status='CANCELLED').select_related('course').order_by('exam_date', 'start_time'))
    return {'role': 'TEACHER',
            'courses': [{'course_id': c.id, 'code': c.code, 'title': c.title, 'term': c.term} for c in courses],
            'awaiting_marking': awaiting_marking_count(user), 'low_attendance': low,
            'upcoming_exams': [{'exam_id': x.id, 'course_code': x.course.code, 'title': x.title, 'date': x.exam_date,
                                'start': x.start_time.strftime('%H:%M'), 'location': x.location, 'status': x.status}
                               for x in exams]}


def admin_dashboard(user):
    by_role = {r: User.objects.filter(role=r, is_active=True).count() for r in ('ADMIN', 'TEACHER', 'STUDENT')}
    events = AuditLog.objects.select_related('user')[:10]
    return {'role': 'ADMIN', 'active_users': by_role,
            'active_courses': Course.objects.filter(status='ACTIVE').count(),
            'active_enrollments': Enrollment.objects.filter(status='ACTIVE').count(),
            'recent_events': [{'id': e.id, 'action': e.action, 'entity_type': e.entity_type, 'entity_id': e.entity_id,
                               'user_email': e.user.email if e.user_id else None, 'created_at': e.created_at}
                              for e in events]}


def dashboard_for(user):
    return {'STUDENT': student_dashboard, 'TEACHER': teacher_dashboard, 'ADMIN': admin_dashboard}[user.role](user)

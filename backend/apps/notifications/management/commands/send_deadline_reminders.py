from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.accounts.models import User
from apps.assignments.models import Assignment, AssignmentSubmission
from apps.core.timeutils import now
from apps.courses.models import Enrollment
from apps.notifications.models import Notification


class Command(BaseCommand):
    help = 'Create DEADLINE_REMINDER notifications for deadlines within the reminder window (idempotent, FR-NOTIF-002).'

    def handle(self, *args, **options):
        current = now()
        window = timedelta(hours=settings.REMINDER_HOURS)
        due = Assignment.objects.filter(status='PUBLISHED', deadline__gt=current, deadline__lte=current + window)
        created = 0
        for a in due.select_related('course').iterator():
            if a.published_at and a.published_at >= a.deadline - window:
                continue                      # DI-01: published inside the window, no reminder moment exists
            submitted = AssignmentSubmission.objects.filter(assignment=a).values('student_id')
            students = (Enrollment.objects.filter(course_id=a.course_id, status='ACTIVE')
                        .exclude(student_id__in=submitted).values_list('student_id', flat=True))
            prefs = dict(User.objects.filter(pk__in=list(students), is_active=True)
                         .values_list('id', 'email_notifications'))
            rows = [Notification(recipient_id=sid, type='DEADLINE_REMINDER', related_type='assignment', related_id=a.id,
                                 title='Deadline in 24 hours',
                                 message=f'{a.title} in {a.course.code} is due on {a.deadline:%d %b %Y, %H:%M} '
                                         'and you have not submitted yet.',
                                 email_status='PENDING' if prefs.get(sid) else 'NONE')
                    for sid in prefs]
            created += len(Notification.objects.bulk_create(rows, ignore_conflicts=True))
        self.stdout.write(f'reminders assignments={due.count()} created={created}')

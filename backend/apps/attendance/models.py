from django.conf import settings
from django.db import models
from django.db.models import Q


class Attendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = 'PRESENT'
        ABSENT = 'ABSENT'
        LATE = 'LATE'
        EXCUSED = 'EXCUSED'

    enrollment = models.ForeignKey('courses.Enrollment', on_delete=models.PROTECT, related_name='attendance')
    session_date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    recorded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['enrollment', 'session_date'], name='uq_attendance'),
            models.CheckConstraint(condition=Q(status__in=['PRESENT', 'ABSENT', 'LATE', 'EXCUSED']), name='ck_att_status'),
        ]
        ordering = ['-session_date', 'id']

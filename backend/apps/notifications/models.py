from django.conf import settings
from django.db import models
from django.db.models import Q


class Announcement(models.Model):
    course = models.ForeignKey('courses.Course', null=True, blank=True, on_delete=models.PROTECT,
                               related_name='announcements')            # empty = system-wide
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    title = models.CharField(max_length=150)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']


class Notification(models.Model):
    class Type(models.TextChoices):
        ASSIGNMENT_PUBLISHED = 'ASSIGNMENT_PUBLISHED'
        DEADLINE_REMINDER = 'DEADLINE_REMINDER'
        EXAM_PUBLISHED = 'EXAM_PUBLISHED'
        EXAM_CHANGED = 'EXAM_CHANGED'
        GRADE_RELEASED = 'GRADE_RELEASED'
        LOW_ATTENDANCE = 'LOW_ATTENDANCE'
        ANNOUNCEMENT = 'ANNOUNCEMENT'

    class EmailStatus(models.TextChoices):      # proposed change CR-01 of the SDD
        NONE = 'NONE'
        PENDING = 'PENDING'
        SENT = 'SENT'
        FAILED = 'FAILED'

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    type = models.CharField(max_length=30, choices=Type.choices)
    title = models.CharField(max_length=150)
    message = models.TextField()
    related_type = models.CharField(max_length=30, null=True, blank=True)
    related_id = models.BigIntegerField(null=True, blank=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    email_status = models.CharField(max_length=10, choices=EmailStatus.choices, default=EmailStatus.NONE)
    email_attempts = models.SmallIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['recipient', 'related_id'], condition=Q(type='DEADLINE_REMINDER'),
                                               name='uq_reminder')]
        indexes = [models.Index(fields=['recipient', 'is_read', '-created_at'], name='ix_notif_recipient'),
                   models.Index(fields=['email_status'], name='ix_notif_email')]
        ordering = ['-created_at', '-id']

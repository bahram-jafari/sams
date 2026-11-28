from django.db import models
from django.db.models import Q


class Assignment(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT'
        PUBLISHED = 'PUBLISHED'
        CLOSED = 'CLOSED'

    course = models.ForeignKey('courses.Course', on_delete=models.PROTECT, related_name='assignments')
    created_by = models.ForeignKey('accounts.Teacher', on_delete=models.PROTECT, related_name='+')
    title = models.CharField(max_length=150)
    description = models.TextField()
    deadline = models.DateTimeField()
    max_marks = models.DecimalField(max_digits=7, decimal_places=2)
    allow_late = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    attachment_path = models.CharField(max_length=255, blank=True, default='')
    attachment_name = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(max_marks__gt=0, max_marks__lte=1000), name='ck_asg_marks')]
        indexes = [models.Index(fields=['course', 'deadline'], name='ix_asg_course_deadline'),
                   models.Index(fields=['status', 'deadline'], name='ix_asg_status_deadline')]
        ordering = ['deadline', 'id']


class AssignmentSubmission(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = 'SUBMITTED'
        LATE = 'LATE'
        GRADED = 'GRADED'

    assignment = models.ForeignKey(Assignment, on_delete=models.PROTECT, related_name='submissions')
    student = models.ForeignKey('accounts.Student', on_delete=models.PROTECT, related_name='submissions')
    file_path = models.CharField(max_length=255)
    original_filename = models.CharField(max_length=255)
    file_size = models.IntegerField()
    content_type = models.CharField(max_length=100, blank=True, default='')
    submitted_at = models.DateTimeField()
    resubmission_count = models.SmallIntegerField(default=0)
    is_late = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SUBMITTED)
    marks = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    feedback = models.TextField(null=True, blank=True)
    graded_by = models.ForeignKey('accounts.Teacher', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    graded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['assignment', 'student'], name='uq_submission'),
            models.CheckConstraint(condition=Q(file_size__lte=10485760), name='ck_sub_size'),
            models.CheckConstraint(condition=Q(marks__isnull=True) | Q(marks__gte=0), name='ck_sub_marks'),
        ]
        indexes = [models.Index(fields=['assignment', 'status'], name='ix_sub_assignment_status')]

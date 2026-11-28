from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Examination(models.Model):
    class Type(models.TextChoices):
        MIDTERM = 'MIDTERM'
        FINAL = 'FINAL'
        QUIZ = 'QUIZ'
        OTHER = 'OTHER'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT'
        PUBLISHED = 'PUBLISHED'
        CANCELLED = 'CANCELLED'

    course = models.ForeignKey('courses.Course', on_delete=models.PROTECT, related_name='exams')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    title = models.CharField(max_length=150)
    exam_type = models.CharField(max_length=10, choices=Type.choices)
    exam_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    location = models.CharField(max_length=100)
    max_marks = models.DecimalField(max_digits=7, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField(null=True, blank=True)       # proposed change CR-02
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(end_time__gt=F('start_time')), name='ck_exam_time'),
            models.CheckConstraint(condition=Q(max_marks__gt=0), name='ck_exam_max'),
        ]
        indexes = [models.Index(fields=['exam_date', 'location'], name='ix_exam_date_loc'),
                   models.Index(fields=['course', 'exam_date'], name='ix_exam_course_date')]
        ordering = ['exam_date', 'start_time', 'id']

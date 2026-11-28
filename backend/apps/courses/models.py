from django.db import models
from django.db.models import F, Q
from django.utils import timezone


class Course(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE'
        ARCHIVED = 'ARCHIVED'

    code = models.CharField(max_length=20, unique=True)
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True, default='')
    credit_hours = models.SmallIntegerField()
    term = models.CharField(max_length=30)
    capacity = models.IntegerField(null=True, blank=True)
    low_attendance_threshold = models.DecimalField(max_digits=5, decimal_places=2, default=75)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    instructor = models.ForeignKey('accounts.Teacher', null=True, blank=True, on_delete=models.PROTECT,
                                   related_name='courses')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(credit_hours__gte=1, credit_hours__lte=10), name='ck_course_credit'),
            models.CheckConstraint(condition=Q(capacity__isnull=True) | Q(capacity__gt=0), name='ck_course_capacity'),
            models.CheckConstraint(condition=Q(low_attendance_threshold__gte=0, low_attendance_threshold__lte=100),
                                   name='ck_course_thresh'),
            models.CheckConstraint(condition=Q(status__in=['ACTIVE', 'ARCHIVED']), name='ck_course_status'),
        ]
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.title}'


class CourseScheduleSlot(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='slots')
    weekday = models.SmallIntegerField()          # 1 = Monday ... 7 = Sunday
    start_time = models.TimeField()
    end_time = models.TimeField()
    room = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(end_time__gt=F('start_time')), name='ck_slot_time'),
            models.CheckConstraint(condition=Q(weekday__gte=1, weekday__lte=7), name='ck_slot_weekday'),
        ]
        ordering = ['weekday', 'start_time']


class Enrollment(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE'
        DROPPED = 'DROPPED'
        COMPLETED = 'COMPLETED'

    student = models.ForeignKey('accounts.Student', on_delete=models.PROTECT, related_name='enrollments')
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name='enrollments')
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    enrolled_at = models.DateTimeField(default=timezone.now)
    dropped_at = models.DateTimeField(null=True, blank=True)
    final_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    final_letter = models.CharField(max_length=3, null=True, blank=True)
    results_released = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['student', 'course'], name='uq_enrollment'),
            models.CheckConstraint(condition=Q(status__in=['ACTIVE', 'DROPPED', 'COMPLETED']), name='ck_enr_status'),
        ]
        indexes = [
            models.Index(fields=['course', 'status'], name='ix_enr_course_status'),
            models.Index(fields=['student', 'status'], name='ix_enr_student_status'),
        ]

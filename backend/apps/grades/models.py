from django.conf import settings
from django.db import models
from django.db.models import F, Q


class GradingRule(models.Model):
    course = models.OneToOneField('courses.Course', on_delete=models.CASCADE, related_name='grading_rule')
    assignment_weight = models.DecimalField(max_digits=5, decimal_places=2)
    midterm_weight = models.DecimalField(max_digits=5, decimal_places=2)
    final_weight = models.DecimalField(max_digits=5, decimal_places=2)
    other_weight = models.DecimalField(max_digits=5, decimal_places=2)
    pass_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=50)
    # The weights-sum-to-100 rule (FR-GRADE-001) is enforced in grades.services.set_grading_rule.

    def weights(self):
        return {'assignment': self.assignment_weight, 'midterm': self.midterm_weight,
                'final': self.final_weight, 'other': self.other_weight}


class GradeBand(models.Model):
    letter = models.CharField(max_length=3, unique=True)
    min_percent = models.DecimalField(max_digits=5, decimal_places=2, unique=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(min_percent__gte=0, min_percent__lte=100), name='ck_band_range')]
        ordering = ['-min_percent']


class Grade(models.Model):
    class Component(models.TextChoices):
        ASSIGNMENT = 'ASSIGNMENT'
        EXAM = 'EXAM'

    enrollment = models.ForeignKey('courses.Enrollment', on_delete=models.PROTECT, related_name='grades')
    component_type = models.CharField(max_length=10, choices=Component.choices)
    assignment = models.ForeignKey('assignments.Assignment', null=True, blank=True, on_delete=models.PROTECT,
                                   related_name='grades')
    examination = models.ForeignKey('exams.Examination', null=True, blank=True, on_delete=models.PROTECT,
                                    related_name='grades')
    marks = models.DecimalField(max_digits=7, decimal_places=2)
    max_marks = models.DecimalField(max_digits=7, decimal_places=2)
    is_released = models.BooleanField(default=False)
    released_at = models.DateTimeField(null=True, blank=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(Q(component_type='ASSIGNMENT', assignment__isnull=False, examination__isnull=True)
                           | Q(component_type='EXAM', examination__isnull=False, assignment__isnull=True)),
                name='ck_grade_source'),
            models.CheckConstraint(condition=Q(marks__gte=0, marks__lte=F('max_marks')), name='ck_grade_marks'),
            models.UniqueConstraint(fields=['enrollment', 'assignment'], condition=Q(assignment__isnull=False),
                                    name='uq_grade_assignment'),
            models.UniqueConstraint(fields=['enrollment', 'examination'], condition=Q(examination__isnull=False),
                                    name='uq_grade_exam'),
        ]
        indexes = [models.Index(fields=['enrollment', 'is_released'], name='ix_grade_enr_released')]

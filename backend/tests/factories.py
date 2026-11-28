"""Small test-data helpers (one record per test; no shared mutable fixtures)."""
import itertools
from datetime import timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile

from apps.accounts.models import Student, Teacher, User
from apps.assignments.models import Assignment
from apps.courses.models import Course, Enrollment
from apps.core.timeutils import now

_n = itertools.count(1)
PASSWORD = 'Str0ngPassw0rd!'


def make_user(role, **extra):
    i = next(_n)
    return User.objects.create_user(f'{role.lower()}{i}@example.edu', PASSWORD, first_name=role.title(), last_name=f'User{i}',
                                    role=role, must_change_password=extra.pop('must_change_password', False), **extra)


def make_admin():
    return make_user('ADMIN')


def make_teacher():
    u = make_user('TEACHER')
    return Teacher.objects.create(user=u, employee_number=f'T{u.id:05d}', department='Computer Science')


def make_student():
    u = make_user('STUDENT')
    return Student.objects.create(user=u, student_number=f'S{u.id:05d}', program='Software Engineering', admission_year=2024)


def make_course(instructor=None, **extra):
    i = next(_n)
    data = dict(code=f'CS{100 + i}', title=f'Course {i}', credit_hours=3, term='Fall 2026')
    data.update(extra)
    return Course.objects.create(instructor=instructor, **data)


def enroll(student, course, days_ago=60):
    return Enrollment.objects.create(student=student, course=course, enrolled_at=now() - timedelta(days=days_ago))


def make_assignment(course, teacher, hours=48, status='PUBLISHED', **extra):
    data = dict(title='Homework', description='Solve it', deadline=now() + timedelta(hours=hours),
                max_marks=Decimal('50'), status=status, published_at=now() - timedelta(days=3) if status != 'DRAFT' else None)
    data.update(extra)
    return Assignment.objects.create(course=course, created_by=teacher, **data)


def pdf(name='work.pdf', size=2048):
    return SimpleUploadedFile(name, b'%PDF-1.4\n' + b'x' * size, content_type='application/pdf')

"""Generate demo data for development and demonstrations (SC-P04: never real student data)."""
import random
from datetime import date, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import Student, Teacher, User
from apps.assignments.models import Assignment, AssignmentSubmission
from apps.attendance.models import Attendance
from apps.core.timeutils import now
from apps.courses.models import Course, CourseScheduleSlot, Enrollment
from apps.exams.models import Examination
from apps.grades.models import Grade, GradingRule

PASSWORD = 'Demo-Passw0rd-2026'
FIRST = ['Ahmad', 'Zahra', 'Bahram', 'Maryam', 'Farid', 'Laila', 'Omid', 'Nilofar', 'Javid', 'Sima', 'Hamid', 'Roya']
LAST = ['Rahimi', 'Ahmadi', 'Karimi', 'Noori', 'Sharifi', 'Jafari', 'Popal', 'Safi', 'Wardak', 'Hashimi', 'Amini', 'Faizi']


class Command(BaseCommand):
    help = 'Create demo users, courses, assignments, attendance and grades. Refuses to run when DEBUG is off unless --force.'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true')

    def handle(self, *args, **opts):
        if not settings.DEBUG and not opts['force']:
            raise CommandError('seed_demo only runs with DJANGO_DEBUG=1 (or --force on a throw-away database).')
        if User.objects.filter(email='admin@demo.sams').exists():
            self.stdout.write('Demo data already present.')
            return
        random.seed(42)
        call_command('seed_defaults')
        User.objects.create_user('admin@demo.sams', PASSWORD, first_name='Demo', last_name='Admin', role='ADMIN',
                                 must_change_password=False)
        teachers = []
        for i in range(3):
            u = User.objects.create_user(f'teacher{i + 1}@demo.sams', PASSWORD, first_name=FIRST[i], last_name=LAST[i],
                                         role='TEACHER', must_change_password=False)
            teachers.append(Teacher.objects.create(user=u, employee_number=f'T{i + 1:04d}', department='Computer Science'))
        students = []
        for i in range(12):
            u = User.objects.create_user(f'student{i + 1}@demo.sams', PASSWORD, first_name=FIRST[(i + 3) % 12],
                                         last_name=LAST[(i * 5 + 1) % 12], role='STUDENT', must_change_password=False)
            students.append(Student.objects.create(user=u, student_number=f'S{2024000 + i}', program='Software Engineering',
                                                   admission_year=2024))
        specs = [('CS201', 'Data Structures', 3), ('CS230', 'Databases', 3), ('SE310', 'Software Design', 4), ('MA110', 'Discrete Mathematics', 3)]
        today, current = date.today(), now()
        for n, (code, title, credits) in enumerate(specs):
            course = Course.objects.create(code=code, title=title, credit_hours=credits, term='Fall 2026', capacity=30,
                                           description=f'{title}: lectures, exercises and assessments.',
                                           instructor=teachers[n % 3])
            CourseScheduleSlot.objects.create(course=course, weekday=1 + n, start_time=time(9), end_time=time(10, 30), room=f'Room {101 + n}')
            enrollments = [Enrollment.objects.create(student=s, course=course, enrolled_at=current - timedelta(days=60)) for s in students]
            GradingRule.objects.create(course=course, assignment_weight=30, midterm_weight=20, final_weight=50, other_weight=0)
            past = Assignment.objects.create(course=course, created_by=teachers[n % 3], title='Problem set 1', description='Weekly problems.',
                                             deadline=current - timedelta(days=10), max_marks=Decimal('50'), status='PUBLISHED',
                                             published_at=current - timedelta(days=24))
            Assignment.objects.create(course=course, created_by=teachers[n % 3], title='Problem set 2', description='Weekly problems.',
                                      deadline=current + timedelta(days=4 + n), max_marks=Decimal('50'), status='PUBLISHED',
                                      published_at=current - timedelta(days=2))
            Examination.objects.create(course=course, created_by=teachers[n % 3].user, title='Midterm', exam_type='MIDTERM',
                                       exam_date=today + timedelta(days=9 + 2 * n), start_time=time(9), end_time=time(11),
                                       location=f'Hall {"ABCD"[n]}', max_marks=Decimal('100'), status='PUBLISHED', published_at=current)
            for e in enrollments:
                for d in range(1, 9):
                    status = random.choices(['PRESENT', 'LATE', 'ABSENT', 'EXCUSED'], [70, 10, 15, 5])[0]
                    Attendance.objects.create(enrollment=e, session_date=today - timedelta(days=d * 3), status=status,
                                              recorded_by=teachers[n % 3].user)
                if random.random() < 0.85:
                    AssignmentSubmission.objects.create(assignment=past, student=e.student, file_path='demo/none.pdf',
                                                        original_filename='problem-set-1.pdf', file_size=1024,
                                                        submitted_at=past.deadline - timedelta(hours=5), status='GRADED',
                                                        marks=Decimal(random.randint(25, 50)), graded_by=teachers[n % 3],
                                                        graded_at=current - timedelta(days=8))
                    sub = AssignmentSubmission.objects.get(assignment=past, student=e.student)
                    Grade.objects.create(enrollment=e, component_type='ASSIGNMENT', assignment=past, marks=sub.marks,
                                         max_marks=past.max_marks, is_released=True, released_at=current - timedelta(days=7),
                                         updated_by=teachers[n % 3].user)
        self.stdout.write(self.style.SUCCESS(
            f'Demo data created. Sign in with admin@demo.sams, teacher1@demo.sams or student1@demo.sams, password {PASSWORD}'))

from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.core.timeutils import today_local
from tests import factories as f
from tests.conftest import client_for

pytestmark = pytest.mark.django_db


def record(client, course, student, status, day=None, reason=''):
    day = day or today_local()
    return client.put(reverse('course-attendance', args=[course.id]), {
        'session_date': day.isoformat(), 'reason': reason, 'entries': [{'student_id': student.pk, 'status': status}]}, format='json')


@pytest.mark.tc('TC-ATT-003')
def test_future_dates_are_rejected(teacher_client, course, student):
    assert record(teacher_client, course, student, 'PRESENT', today_local() + timedelta(days=1)).status_code == 400


@pytest.mark.tc('TC-ATT-004')
def test_teacher_window_and_admin_correction_with_reason(teacher_client, admin_client, course, student):
    old = today_local() - timedelta(days=8)
    assert record(teacher_client, course, student, 'PRESENT', old).status_code == 403
    assert record(admin_client, course, student, 'PRESENT', old).status_code == 400            # reason missing
    assert record(admin_client, course, student, 'PRESENT', old, 'Teacher was on leave').status_code == 200


@pytest.mark.tc('TC-ATT-006')
def test_percentage_excludes_excused_sessions(teacher_client, student_client, course, student):
    today = today_local()
    plan = ['PRESENT'] * 3 + ['LATE'] + ['EXCUSED'] + ['ABSENT']       # 4 of 5 counted -> 80.0
    for i, status in enumerate(plan):
        assert record(teacher_client, course, student, status, today - timedelta(days=i)).status_code == 200
    data = student_client.get(reverse('my-attendance')).data['courses'][0]
    assert data['percentage'] == Decimal('80.0') or str(data['percentage']) == '80.0'
    assert data['low'] is False


@pytest.mark.tc('TC-ATT-002')
def test_saving_twice_updates_instead_of_duplicating(teacher_client, course, student):
    from apps.attendance.models import Attendance
    record(teacher_client, course, student, 'PRESENT')
    record(teacher_client, course, student, 'ABSENT')
    assert Attendance.objects.count() == 1 and Attendance.objects.get().status == 'ABSENT'


def rule(client, course, **w):
    body = {'assignment_weight': '30', 'midterm_weight': '20', 'final_weight': '50', 'other_weight': '0', **w}
    return client.put(reverse('grading-rule', args=[course.id]), body, format='json')


@pytest.mark.tc('TC-GRADE-001')
def test_weights_must_sum_to_100(teacher_client, course):
    assert rule(teacher_client, course, final_weight='40').status_code == 400
    assert rule(teacher_client, course).status_code == 200


@pytest.mark.tc('TC-GRADE-006')
def test_final_release_requires_complete_grades_then_computes(teacher_client, student_client, course, teacher, student):
    from apps.grades.services import cached_bands
    from django.core.management import call_command
    call_command('seed_defaults')
    rule(teacher_client, course)
    a = f.make_assignment(course, teacher, hours=-5, allow_late=True)
    url = reverse('grades-release', args=[course.id])
    r = teacher_client.post(url, {'scope': 'final'}, format='json')
    assert r.status_code == 409 and r.data['code'] == 'FINAL_INCOMPLETE'
    sub = student_client.post(reverse('assignment-submission', args=[a.id]), {'file': f.pdf()}, format='multipart').data['id']
    teacher_client.patch(reverse('submission-mark', args=[sub]), {'marks': '45'}, format='json')
    assert teacher_client.post(url, {'scope': 'final'}, format='json').status_code == 200
    mine = student_client.get(reverse('my-grades')).data['courses'][0]
    assert mine['provisional'] is False and str(mine['course_percentage']) == '90.00' and mine['letter'] == 'A'


@pytest.mark.tc('TC-GRADE-011')
def test_changing_a_released_grade_needs_a_reason_and_is_audited(teacher_client, course, teacher, student):
    from apps.audit.models import AuditLog
    from apps.grades.models import Grade
    from apps.courses.models import Enrollment
    enr = Enrollment.objects.get(student=student, course=course)
    a = f.make_assignment(course, teacher)
    g = Grade.objects.create(enrollment=enr, component_type='ASSIGNMENT', assignment=a, marks=Decimal('30'),
                             max_marks=a.max_marks, is_released=True, updated_by=teacher.user)
    url = reverse('grade-change', args=[g.id])
    assert teacher_client.patch(url, {'marks': '35'}, format='json').status_code == 400
    assert teacher_client.patch(url, {'marks': '35', 'reason': 'Marking error corrected'}, format='json').status_code == 200
    log = AuditLog.objects.get(action='RELEASED_GRADE_CHANGED')
    assert log.old_value == '30.00' and log.new_value == '35.00'


@pytest.mark.tc('TC-GRADE-012')
def test_student_cannot_change_grades(student_client, course):
    assert student_client.patch(reverse('grade-change', args=[1]), {'marks': '1'}, format='json').status_code == 403

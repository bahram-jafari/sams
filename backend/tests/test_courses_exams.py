from datetime import date, time, timedelta

import pytest
from django.urls import reverse

from apps.courses.models import Enrollment
from tests import factories as f
from tests.conftest import client_for

pytestmark = pytest.mark.django_db


@pytest.mark.tc('TC-COURSE-006')
def test_capacity_is_enforced_and_results_are_per_student(admin_client, teacher):
    course = f.make_course(instructor=teacher, capacity=1)
    a, b = f.make_student(), f.make_student()
    r = admin_client.post(reverse('course-enrollments', args=[course.id]), {'student_ids': [a.pk, b.pk]}, format='json')
    assert r.status_code == 200
    assert [x['result'] for x in r.data['results']] == ['ENROLLED', 'COURSE_FULL']
    again = admin_client.post(reverse('course-enrollments', args=[course.id]), {'student_ids': [a.pk]}, format='json')
    assert again.data['results'][0]['result'] == 'DUPLICATE'


@pytest.mark.tc('TC-COURSE-007')
def test_dropping_keeps_the_record_and_allows_reenrolling(admin_client, course, student):
    enr = Enrollment.objects.get(student=student, course=course)
    assert admin_client.delete(reverse('enrollment-drop', args=[enr.id])).status_code == 204
    enr.refresh_from_db()
    assert enr.status == 'DROPPED' and enr.dropped_at
    r = admin_client.post(reverse('course-enrollments', args=[course.id]), {'student_ids': [student.pk]}, format='json')
    assert r.data['results'][0]['result'] == 'ENROLLED'
    assert Enrollment.objects.filter(student=student, course=course).count() == 1


def _exam(client, course, start='09:00', end='11:00', location='Hall B', day=None, title='Midterm'):
    day = day or (date.today() + timedelta(days=10))
    return client.post(reverse('course-exams', args=[course.id]), {
        'title': title, 'exam_type': 'MIDTERM', 'exam_date': day.isoformat(), 'start_time': start, 'end_time': end,
        'location': location, 'max_marks': '100'}, format='json')


@pytest.mark.tc('TC-EXAM-003')
def test_room_conflict_rejected_but_touching_times_allowed(teacher_client, course):
    assert _exam(teacher_client, course).status_code == 201
    r = _exam(teacher_client, course, '10:00', '12:00', title='Quiz')
    assert r.status_code == 409 and r.data['code'] in ('ROOM_CONFLICT', 'COURSE_OVERLAP')
    assert _exam(teacher_client, course, '11:00', '12:00', title='Quiz').status_code == 201


@pytest.mark.tc('TC-EXAM-005')
def test_student_conflict_needs_acknowledgement(teacher_client, course, student):
    other_course = f.make_course(instructor=course.instructor)
    f.enroll(student, other_course)
    assert _exam(teacher_client, other_course, location='Hall A').status_code == 201
    created = _exam(teacher_client, course, '10:00', '12:00', location='Hall C')
    assert created.status_code == 201
    url = reverse('exam-publish', args=[created.data['id']])
    r = teacher_client.post(url, {}, format='json')
    assert r.status_code == 409 and r.data['code'] == 'STUDENT_CONFLICTS' and len(r.data['details']['students']) == 1
    assert teacher_client.post(url, {'acknowledge_conflicts': True}, format='json').status_code == 200


@pytest.mark.tc('TC-EXAM-009')
def test_students_only_see_published_exams(teacher_client, student_client, course):
    created = _exam(teacher_client, course)
    assert student_client.get(reverse('my-exams')).data['count'] == 0
    teacher_client.post(reverse('exam-publish', args=[created.data['id']]), {}, format='json')
    assert student_client.get(reverse('my-exams')).data['count'] == 1

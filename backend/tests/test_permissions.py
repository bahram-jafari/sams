"""AC-02: every endpoint answers 401 without a token and 403 to roles outside its declared set."""
import pytest
from django.urls import reverse

from tests.conftest import client_for

pytestmark = pytest.mark.django_db

# (method, url name, url args, allowed roles). Extend this list whenever a route is added.
ENDPOINTS = [
    ('get', 'user-list', [], {'ADMIN'}),
    ('post', 'course-list', [], {'ADMIN'}),
    ('get', 'course-list', [], {'ADMIN', 'TEACHER', 'STUDENT'}),
    ('get', 'audit-log', [], {'ADMIN'}),
    ('get', 'exam-conflicts', [], {'ADMIN'}),
    ('put', 'grade-bands', [], {'ADMIN'}),
    ('get', 'my-assignments', [], {'STUDENT'}),
    ('get', 'my-attendance', [], {'STUDENT'}),
    ('get', 'my-grades', [], {'STUDENT'}),
    ('get', 'my-exams', [], {'STUDENT'}),
    ('get', 'my-dashboard', [], {'ADMIN', 'TEACHER', 'STUDENT'}),
    ('get', 'notification-list', [], {'ADMIN', 'TEACHER', 'STUDENT'}),
    ('post', 'announcement-list', [], {'ADMIN', 'TEACHER'}),
]


@pytest.mark.tc('TC-AUTH-014')
@pytest.mark.parametrize('method,name,args,allowed', ENDPOINTS)
def test_role_matrix(method, name, args, allowed, anon, admin, teacher, student):
    url = reverse(name, args=args)
    assert getattr(anon, method)(url).status_code == 401
    for role, user in (('ADMIN', admin), ('TEACHER', teacher.user), ('STUDENT', student.user)):
        status = getattr(client_for(user), method)(url, {}, format='json').status_code
        assert (status != 403) == (role in allowed), f'{method} {name} as {role} gave {status}'


@pytest.mark.tc('TC-AUTH-015')
def test_teacher_cannot_see_another_teachers_course(teacher_client, course):
    from tests import factories as f
    other = f.make_course(instructor=f.make_teacher())
    assert teacher_client.get(reverse('course-detail', args=[other.id])).status_code == 404
    assert teacher_client.get(reverse('course-detail', args=[course.id])).status_code == 200


@pytest.mark.tc('TC-AUTH-015')
def test_student_cannot_see_a_course_they_are_not_enrolled_in(student_client):
    from tests import factories as f
    other = f.make_course(instructor=f.make_teacher())
    assert student_client.get(reverse('course-detail', args=[other.id])).status_code == 404

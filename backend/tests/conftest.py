import pytest
from rest_framework.test import APIClient

from tests import factories as f


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def anon():
    return APIClient()


@pytest.fixture
def admin(db):
    return f.make_admin()


@pytest.fixture
def teacher(db):
    return f.make_teacher()


@pytest.fixture
def student(db):
    return f.make_student()


@pytest.fixture
def admin_client(admin):
    return client_for(admin)


@pytest.fixture
def teacher_client(teacher):
    return client_for(teacher.user)


@pytest.fixture
def student_client(student):
    return client_for(student.user)


@pytest.fixture
def course(teacher, student):
    c = f.make_course(instructor=teacher)
    f.enroll(student, c)
    return c

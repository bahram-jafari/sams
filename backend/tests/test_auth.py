import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User
from tests import factories as f

pytestmark = pytest.mark.django_db


def login(client, email, password=f.PASSWORD):
    return client.post(reverse('login'), {'email': email, 'password': password}, format='json')


@pytest.mark.tc('TC-AUTH-001')
def test_login_returns_access_token_and_refresh_cookie(student):
    r = login(APIClient(), student.user.email)
    assert r.status_code == 200 and r.data['access'] and r.data['user']['role'] == 'STUDENT'
    cookie = r.cookies['sams_refresh']
    assert cookie['httponly'] and cookie['samesite'] == 'Strict'


@pytest.mark.tc('TC-AUTH-002')
def test_wrong_password_and_unknown_email_give_the_same_error(student):
    a = login(APIClient(), student.user.email, 'wrong')
    b = login(APIClient(), 'nobody@example.edu', 'wrong')
    assert a.status_code == b.status_code == 401 and a.data['code'] == b.data['code'] == 'INVALID_CREDENTIALS'


@pytest.mark.tc('TC-AUTH-003')
def test_account_locks_after_five_failures(student):
    c = APIClient()
    for _ in range(5):
        assert login(c, student.user.email, 'wrong').status_code == 401
    r = login(c, student.user.email)                      # correct password, but locked
    assert r.status_code == 403 and r.data['code'] == 'ACCOUNT_UNAVAILABLE'


@pytest.mark.tc('TC-AUTH-004')
def test_refresh_rotates_and_logout_revokes(student):
    c = APIClient()
    r = login(c, student.user.email)
    assert c.post(reverse('refresh')).status_code == 200      # cookie is sent by the test client
    assert c.post(reverse('logout')).status_code == 204
    assert c.post(reverse('refresh')).status_code == 401


@pytest.mark.tc('TC-AUTH-011')
def test_deactivated_user_cannot_log_in(admin_client, student):
    assert admin_client.post(reverse('user-deactivate', args=[student.user.id])).status_code == 200
    assert login(APIClient(), student.user.email).status_code == 403


@pytest.mark.tc('TC-AUTH-009')
def test_admin_creates_student_with_temporary_password(admin_client):
    r = admin_client.post(reverse('user-list'), {'email': 'new@example.edu', 'first_name': 'New', 'last_name': 'Student',
                                                 'role': 'STUDENT', 'student_number': 'S99999', 'program': 'SE',
                                                 'admission_year': 2026}, format='json')
    assert r.status_code == 201 and r.data['temporary_password'] and r.data['must_change_password'] is True
    user = User.objects.get(email='new@example.edu')
    assert user.student.student_number == 'S99999'


@pytest.mark.tc('TC-AUTH-013')
def test_forced_password_change_blocks_other_endpoints(db):
    user = f.make_user('STUDENT', must_change_password=True)
    c = APIClient()
    c.force_authenticate(user)
    assert c.get(reverse('my-courses')).data['code'] == 'PASSWORD_CHANGE_REQUIRED'
    assert c.get(reverse('me')).status_code == 200
    r = c.post(reverse('change-password'), {'current_password': f.PASSWORD, 'new_password': 'An0therStrongPass'}, format='json')
    assert r.status_code == 204


@pytest.mark.tc('TC-AUTH-008')
def test_password_reset_token_is_single_use(student, mailoutbox, django_capture_on_commit_callbacks):
    c = APIClient()
    with django_capture_on_commit_callbacks(execute=True):
        assert c.post(reverse('password-reset'), {'email': student.user.email}, format='json').status_code == 202
    token = mailoutbox[0].body.split('token=')[1].split()[0]
    body = {'token': token, 'new_password': 'Brand-New-Pass9'}
    assert c.post(reverse('password-reset-confirm'), body, format='json').status_code == 204
    assert c.post(reverse('password-reset-confirm'), body, format='json').status_code == 400

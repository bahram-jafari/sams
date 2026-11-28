"""Authentication and user management (FR-AUTH-001 to 018, BR-PERM-001 to 008)."""
import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone as dt_timezone

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import transaction
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit import services as audit
from apps.core.errors import (AccountUnavailable, Conflict, InvalidCredentials, NotFound, SessionExpired,
                              ValidationFailed)
from apps.core.rules import password_policy_errors
from apps.core.timeutils import now

from .models import PasswordResetToken, Student, Teacher, User

log = logging.getLogger(__name__)
_DUMMY_HASH = make_password('dummy-password-for-timing')


# ---------- passwords ----------
def check_new_password(password, field='new_password'):
    errors = password_policy_errors(password)
    try:
        validate_password(password)
    except DjangoValidationError as exc:
        errors += [m for m in exc.messages if m not in errors]
    if errors:
        raise ValidationFailed(details={field: errors})


def generate_temporary_password():
    while True:
        candidate = secrets.token_urlsafe(12)
        if not password_policy_errors(candidate, 12):
            return candidate


def _revoke_all_tokens(user):
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
    for outstanding in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=outstanding)


# ---------- login, refresh, logout (FR-AUTH-001 to 004, 018) ----------
def _attempt(user, password, ip):
    """Returns 'ok', 'invalid' or 'unavailable'. Runs inside a transaction so the counter is saved."""
    current = now()
    if user is None:
        check_password(password, _DUMMY_HASH)               # equalise timing for unknown e-mails
        audit.log(None, 'LOGIN_FAILED', 'User', None, new={'ip': ip})
        return 'invalid'
    if (user.locked_until and user.locked_until > current) or not user.is_active:
        audit.log(user, 'LOGIN_BLOCKED', 'User', user.id, new={'ip': ip})
        return 'unavailable'
    if not user.check_password(password):
        user.failed_login_count += 1
        if user.failed_login_count >= settings.LOGIN_MAX_FAILURES:
            user.locked_until = current + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
            user.failed_login_count = 0
            audit.log(user, 'ACCOUNT_LOCKED', 'User', user.id, new={'ip': ip})
        user.save(update_fields=['failed_login_count', 'locked_until'])
        audit.log(user, 'LOGIN_FAILED', 'User', user.id, new={'ip': ip})
        return 'invalid'
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login = current
    user.save(update_fields=['failed_login_count', 'locked_until', 'last_login'])
    return 'ok'


def login(email, password, ip=''):
    with transaction.atomic():
        user = User.objects.select_for_update().filter(email__iexact=(email or '').strip()).first()
        outcome = _attempt(user, password, ip)
    if outcome == 'invalid':
        raise InvalidCredentials()
    if outcome == 'unavailable':
        raise AccountUnavailable()
    return user


def issue_tokens(user):
    refresh = RefreshToken.for_user(user)
    refresh['role'] = user.role
    return str(refresh.access_token), str(refresh)


def refresh(raw_token):
    """Rotate the refresh token. Refused when idle for more than REFRESH_IDLE_MINUTES (FR-AUTH-018)."""
    if not raw_token:
        raise SessionExpired()
    try:
        token = RefreshToken(raw_token)
    except TokenError:
        raise SessionExpired()
    issued = datetime.fromtimestamp(token['iat'], tz=dt_timezone.utc)
    if now() - issued > timedelta(minutes=settings.REFRESH_IDLE_MINUTES):
        try:
            token.blacklist()
        except TokenError:
            pass
        raise SessionExpired()
    user = User.objects.filter(pk=token['user_id']).first()
    if user is None or not user.is_active:
        raise SessionExpired()
    token.blacklist()
    return user, *issue_tokens(user)


def logout(raw_token):
    try:
        RefreshToken(raw_token).blacklist()
    except (TokenError, TypeError):
        pass


# ---------- account administration (FR-AUTH-009 to 012, 016) ----------
@transaction.atomic
def create_user_with_profile(data, actor):
    email = data['email'].strip().lower()
    role = data['role']
    if User.objects.filter(email__iexact=email).exists():
        raise ValidationFailed(details={'email': ['An account with this e-mail already exists.']})
    if role == User.Role.STUDENT and Student.objects.filter(student_number=data['student_number']).exists():
        raise ValidationFailed(details={'student_number': ['This student number is already used.']})
    if role == User.Role.TEACHER and Teacher.objects.filter(employee_number=data['employee_number']).exists():
        raise ValidationFailed(details={'employee_number': ['This employee number is already used.']})
    temporary = generate_temporary_password()
    user = User.objects.create_user(email, temporary, first_name=data['first_name'].strip(),
                                    last_name=data['last_name'].strip(), phone=data.get('phone', ''),
                                    role=role, must_change_password=True)
    if role == User.Role.STUDENT:
        Student.objects.create(user=user, student_number=data['student_number'], program=data['program'],
                               admission_year=data['admission_year'])
    else:
        Teacher.objects.create(user=user, employee_number=data['employee_number'], department=data['department'])
    audit.log(actor, 'USER_CREATED', 'User', user.id, new={'email': email, 'role': role})
    return user, temporary


@transaction.atomic
def update_user(user_id, data, actor):
    user = User.objects.filter(pk=user_id).first()
    if user is None:
        raise NotFound()
    if 'email' in data:
        email = data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
            raise ValidationFailed(details={'email': ['An account with this e-mail already exists.']})
        user.email = email
    for field in ('first_name', 'last_name', 'phone'):
        if field in data:
            setattr(user, field, data[field])
    user.save()
    if user.role == User.Role.STUDENT and hasattr(user, 'student'):
        s = user.student
        if 'student_number' in data and data['student_number'] != s.student_number:
            if Student.objects.filter(student_number=data['student_number']).exclude(pk=s.pk).exists():
                raise ValidationFailed(details={'student_number': ['This student number is already used.']})
            s.student_number = data['student_number']
        for field in ('program', 'admission_year'):
            if field in data:
                setattr(s, field, data[field])
        s.save()
    if user.role == User.Role.TEACHER and hasattr(user, 'teacher'):
        t = user.teacher
        if 'employee_number' in data and data['employee_number'] != t.employee_number:
            if Teacher.objects.filter(employee_number=data['employee_number']).exclude(pk=t.pk).exists():
                raise ValidationFailed(details={'employee_number': ['This employee number is already used.']})
            t.employee_number = data['employee_number']
        if 'department' in data:
            t.department = data['department']
        t.save()
    audit.log(actor, 'USER_UPDATED', 'User', user.id, new={k: v for k, v in data.items() if k != 'password'})
    return user


@transaction.atomic
def deactivate_user(user_id, actor):
    from apps.courses.models import Course
    user = User.objects.filter(pk=user_id).first()
    if user is None:
        raise NotFound()
    if user.pk == actor.pk:
        raise Conflict('You cannot deactivate your own account.')
    if user.role == User.Role.TEACHER and Course.objects.filter(instructor_id=user.pk, status='ACTIVE').exists():
        raise Conflict('Reassign this teacher\'s active courses before deactivating the account.',
                       code='TEACHER_HAS_ACTIVE_COURSES')
    user.is_active = False
    user.save(update_fields=['is_active'])
    _revoke_all_tokens(user)
    audit.log(actor, 'USER_DEACTIVATED', 'User', user.id)
    return user


@transaction.atomic
def reactivate_user(user_id, actor):
    user = User.objects.filter(pk=user_id).first()
    if user is None:
        raise NotFound()
    user.is_active = True
    user.failed_login_count = 0
    user.locked_until = None
    user.save(update_fields=['is_active', 'failed_login_count', 'locked_until'])
    audit.log(actor, 'USER_REACTIVATED', 'User', user.id)
    return user


def update_profile(user, data):
    for field in ('first_name', 'last_name', 'phone', 'email_notifications'):
        if field in data:
            setattr(user, field, data[field])
    user.save()
    return user


@transaction.atomic
def change_password(user, current, new):
    if not user.check_password(current):
        raise ValidationFailed(details={'current_password': ['The current password is not correct.']})
    check_new_password(new)
    user.set_password(new)
    user.must_change_password = False
    user.save(update_fields=['password', 'must_change_password'])
    _revoke_all_tokens(user)
    audit.log(user, 'PASSWORD_CHANGED', 'User', user.id)


# ---------- password reset (FR-AUTH-007, 008) ----------
def _hash(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def request_password_reset(email):
    """Always behaves the same to the caller, whether or not the account exists."""
    user = User.objects.filter(email__iexact=(email or '').strip(), is_active=True).first()
    if user is None:
        return
    with transaction.atomic():
        PasswordResetToken.objects.filter(user=user, used_at__isnull=True).update(used_at=now())
        raw = secrets.token_urlsafe(32)
        PasswordResetToken.objects.create(user=user, token_hash=_hash(raw),
                                          expires_at=now() + timedelta(minutes=settings.RESET_TOKEN_MINUTES))
        link = f'{settings.FRONTEND_URL}/reset-password?token={raw}'
        transaction.on_commit(lambda: _send_reset_email(user.email, link))
        audit.log(user, 'PASSWORD_RESET_REQUESTED', 'User', user.id)


def _send_reset_email(address, link):
    try:
        send_mail('Reset your SAMS password',
                  f'Use this link within {settings.RESET_TOKEN_MINUTES} minutes to set a new password:\n{link}\n\n'
                  'If you did not ask for this, ignore this message.',
                  settings.DEFAULT_FROM_EMAIL, [address], fail_silently=False)
    except Exception:
        log.exception('Password reset e-mail could not be sent')


@transaction.atomic
def confirm_password_reset(raw_token, new_password):
    record = (PasswordResetToken.objects.select_for_update()
              .filter(token_hash=_hash(raw_token or '')).select_related('user').first())
    if record is None or record.used_at or record.expires_at < now() or not record.user.is_active:
        raise ValidationFailed('This reset link is not valid or has expired.', details={'token': ['Invalid or expired.']})
    check_new_password(new_password)
    user = record.user
    user.set_password(new_password)
    user.must_change_password = False
    user.failed_login_count = 0
    user.locked_until = None
    user.save(update_fields=['password', 'must_change_password', 'failed_login_count', 'locked_until'])
    record.used_at = now()
    record.save(update_fields=['used_at'])
    _revoke_all_tokens(user)
    audit.log(user, 'PASSWORD_RESET_DONE', 'User', user.id)

import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.db import IntegrityError
from django.http import Http404
from rest_framework import exceptions as drf
from rest_framework.response import Response


log = logging.getLogger(__name__)


class DomainError(Exception):
    """Raised by services; converted to {code, message, details} (API-003)."""
    status = 400
    code = 'ERROR'
    message = 'The request could not be completed.'

    def __init__(self, message=None, code=None, details=None, status=None):
        super().__init__(message or self.message)
        self.message = message or self.message
        self.code = code or self.code
        self.details = details or {}
        self.status = status or self.status


class ValidationFailed(DomainError):
    status, code, message = 400, 'VALIDATION_ERROR', 'The submitted data is not valid.'


class NotAuthenticated(DomainError):
    status, code, message = 401, 'NOT_AUTHENTICATED', 'Sign in to continue.'


class InvalidCredentials(DomainError):
    status, code, message = 401, 'INVALID_CREDENTIALS', 'The e-mail or password is not correct.'


class SessionExpired(DomainError):
    status, code, message = 401, 'SESSION_EXPIRED', 'Your session has ended. Sign in again.'


class PermissionDenied(DomainError):
    status, code, message = 403, 'FORBIDDEN', 'You do not have permission to do this.'


class AccountUnavailable(PermissionDenied):
    code, message = 'ACCOUNT_UNAVAILABLE', 'This account is locked or deactivated. Try again later or contact an administrator.'


class PasswordChangeRequired(PermissionDenied):
    code, message = 'PASSWORD_CHANGE_REQUIRED', 'Change your temporary password before continuing.'


class DeadlinePassed(PermissionDenied):
    code, message = 'DEADLINE_PASSED', 'The deadline has passed and this assignment does not accept late submissions.'


class NotFound(DomainError):
    status, code, message = 404, 'NOT_FOUND', 'Not found.'


class Conflict(DomainError):
    status, code, message = 409, 'CONFLICT', 'The request conflicts with the current state.'


class FileTooLarge(DomainError):
    status, code, message = 413, 'FILE_TOO_LARGE', 'The file is larger than the allowed size.'


def _body(code, message, details=None):
    return {'code': code, 'message': message, 'details': details or {}}


def api_exception_handler(exc, context):
    from rest_framework.views import exception_handler as drf_exception_handler  # lazy import: avoids circular import

    if isinstance(exc, DomainError):
        return Response(_body(exc.code, exc.message, exc.details), status=exc.status)
    if isinstance(exc, Http404):
        return Response(_body('NOT_FOUND', 'Not found.'), status=404)
    if isinstance(exc, DjangoPermissionDenied):
        return Response(_body('FORBIDDEN', 'You do not have permission to do this.'), status=403)
    if isinstance(exc, IntegrityError):
        log.warning('Integrity error: %s', exc)
        return Response(_body('CONFLICT', 'The data conflicts with an existing record.'), status=409)
    response = drf_exception_handler(exc, context)
    if response is None:
        log.exception('Unhandled error')
        return Response(_body('SERVER_ERROR', 'Something went wrong. Try again later.'), status=500)
    if isinstance(exc, drf.ValidationError):
        data = response.data
        details = data if isinstance(data, dict) else {'non_field_errors': data}
        response.data = _body('VALIDATION_ERROR', 'The submitted data is not valid.', details)
    elif isinstance(exc, (drf.NotAuthenticated, drf.AuthenticationFailed)):
        response.data = _body('NOT_AUTHENTICATED', 'Sign in to continue.')
    elif isinstance(exc, drf.PermissionDenied):
        response.data = _body('FORBIDDEN', 'You do not have permission to do this.')
    elif isinstance(exc, drf.Throttled):
        response.data = _body('RATE_LIMITED', 'Too many requests. Wait a moment and try again.')
    elif isinstance(exc, drf.NotFound):
        response.data = _body('NOT_FOUND', 'Not found.')
    else:
        response.data = _body('ERROR', str(getattr(exc, 'detail', exc)))
    return response

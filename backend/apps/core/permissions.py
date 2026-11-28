from rest_framework.permissions import BasePermission

from .errors import PasswordChangeRequired

ADMIN, TEACHER, STUDENT = 'ADMIN', 'TEACHER', 'STUDENT'
ALL_ROLES = frozenset({ADMIN, TEACHER, STUDENT})
# endpoints reachable while must_change_password is true (BR-PERM-008)
PASSWORD_GATE_ALLOWED = {'me', 'change-password', 'logout'}


class IsAuthenticatedActive(BasePermission):
    """Level 1 (Section 4.4): valid token, active user, no pending forced password change."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        match = getattr(request, 'resolver_match', None)
        name = match.url_name if match else None
        if user.must_change_password and name not in PASSWORD_GATE_ALLOWED:
            raise PasswordChangeRequired()
        return True


class HasRole(BasePermission):
    """Level 2: view.required_roles is a set, or a dict {HTTP method: set}. Missing = deny (default deny)."""

    def has_permission(self, request, view):
        roles = getattr(view, 'required_roles', None)
        if roles is None:
            return False
        if isinstance(roles, dict):
            roles = roles.get(request.method, ())
        return request.user.role in roles


def is_admin(user):
    return user.role == ADMIN


def is_teacher(user):
    return user.role == TEACHER


def is_student(user):
    return user.role == STUDENT

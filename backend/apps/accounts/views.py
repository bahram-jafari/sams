from django.conf import settings
from django.db.models import Q
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.errors import NotFound, PermissionDenied, SessionExpired
from apps.core.pagination import paginate
from apps.core.permissions import ADMIN, ALL_ROLES

from . import services
from .models import User
from .serializers import (ChangePasswordSerializer, LoginSerializer, PasswordResetConfirmSerializer,
                          PasswordResetRequestSerializer, ProfileUpdateSerializer, UserCreateSerializer,
                          UserOutSerializer, UserUpdateSerializer, user_payload)


def _set_refresh_cookie(response, token):
    response.set_cookie(settings.REFRESH_COOKIE_NAME, token, httponly=True, secure=settings.COOKIE_SECURE,
                        samesite='Strict', path=settings.REFRESH_COOKIE_PATH,
                        max_age=int(settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'].total_seconds()))


def _clear_refresh_cookie(response):
    response.delete_cookie(settings.REFRESH_COOKIE_NAME, path=settings.REFRESH_COOKIE_PATH, samesite='Strict')


def _check_origin(request):
    """CSRF defence for the cookie-based endpoints (NFR-SEC-004)."""
    if settings.FRONTEND_ORIGIN:
        origin = request.headers.get('Origin')
        if origin != settings.FRONTEND_ORIGIN:
            raise PermissionDenied('Request origin is not allowed.')


def _client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    return (forwarded.split(',')[0].strip() if forwarded else request.META.get('REMOTE_ADDR', ''))


class _PublicAuthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'


class LoginView(_PublicAuthView):
    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = services.login(s.validated_data['email'], s.validated_data['password'], _client_ip(request))
        access, refresh = services.issue_tokens(user)
        response = Response({'access': access, 'user': user_payload(user)})
        _set_refresh_cookie(response, refresh)
        return response


class RefreshView(_PublicAuthView):
    def post(self, request):
        _check_origin(request)
        try:
            user, access, refresh = services.refresh(request.COOKIES.get(settings.REFRESH_COOKIE_NAME))
        except SessionExpired:
            response = Response({'code': 'SESSION_EXPIRED', 'message': 'Your session has ended. Sign in again.',
                                 'details': {}}, status=401)
            _clear_refresh_cookie(response)
            return response
        response = Response({'access': access, 'user': user_payload(user)})
        _set_refresh_cookie(response, refresh)
        return response


class LogoutView(_PublicAuthView):
    throttle_classes = []

    def post(self, request):
        _check_origin(request)
        services.logout(request.COOKIES.get(settings.REFRESH_COOKIE_NAME))
        response = Response(status=204)
        _clear_refresh_cookie(response)
        return response


class PasswordResetRequestView(_PublicAuthView):
    def post(self, request):
        s = PasswordResetRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.request_password_reset(s.validated_data['email'])
        return Response({'message': 'If the account exists, a reset link has been sent.'}, status=202)


class PasswordResetConfirmView(_PublicAuthView):
    def post(self, request):
        s = PasswordResetConfirmSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.confirm_password_reset(s.validated_data['token'], s.validated_data['new_password'])
        return Response(status=204)


class ChangePasswordView(APIView):
    required_roles = ALL_ROLES

    def post(self, request):
        s = ChangePasswordSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.change_password(request.user, s.validated_data['current_password'], s.validated_data['new_password'])
        return Response(status=204)


class MeView(APIView):
    required_roles = ALL_ROLES

    def get(self, request):
        return Response(user_payload(request.user))

    def patch(self, request):
        s = ProfileUpdateSerializer(data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        return Response(user_payload(services.update_profile(request.user, s.validated_data)))


class UserListCreateView(APIView):
    required_roles = {ADMIN}

    def get(self, request):
        qs = User.objects.all().order_by('last_name', 'first_name', 'id')
        p = request.query_params
        if p.get('role'):
            qs = qs.filter(role=p['role'])
        if p.get('is_active') in ('true', 'false'):
            qs = qs.filter(is_active=p['is_active'] == 'true')
        if p.get('search'):
            term = p['search']
            qs = qs.filter(Q(first_name__icontains=term) | Q(last_name__icontains=term) | Q(email__icontains=term)
                           | Q(student__student_number__icontains=term) | Q(teacher__employee_number__icontains=term))
        return paginate(request, qs.select_related('student', 'teacher'), UserOutSerializer)

    def post(self, request):
        s = UserCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user, temporary = services.create_user_with_profile(s.validated_data, request.user)
        return Response({**user_payload(user), 'temporary_password': temporary}, status=201)


class UserDetailView(APIView):
    required_roles = {ADMIN}

    def _get(self, pk):
        user = User.objects.select_related('student', 'teacher').filter(pk=pk).first()
        if user is None:
            raise NotFound()
        return user

    def get(self, request, pk):
        return Response(user_payload(self._get(pk)))

    def patch(self, request, pk):
        self._get(pk)
        s = UserUpdateSerializer(data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        return Response(user_payload(services.update_user(pk, s.validated_data, request.user)))


class UserDeactivateView(APIView):
    required_roles = {ADMIN}

    def post(self, request, pk):
        return Response(user_payload(services.deactivate_user(pk, request.user)))


class UserActivateView(APIView):
    required_roles = {ADMIN}

    def post(self, request, pk):
        return Response(user_payload(services.reactivate_user(pk, request.user)))

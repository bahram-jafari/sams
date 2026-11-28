from django.db import connection
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.settings import api_settings
from rest_framework.views import APIView

from django.conf import settings

from .permissions import ADMIN, HasRole, IsAuthenticatedActive


class HealthView(APIView):
    """NFR-AVAIL-003."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
            return Response({'status': 'ok', 'database': 'ok'})
        except Exception:
            return Response({'status': 'error', 'database': 'unavailable'}, status=503)


class AdminOnlyMixin:
    """API documentation is for Administrators in production (API-006)."""
    required_roles = {ADMIN}
    authentication_classes = api_settings.DEFAULT_AUTHENTICATION_CLASSES

    def get_permissions(self):
        if settings.DEBUG:
            return [AllowAny()]
        return [IsAuthenticatedActive(), HasRole()]

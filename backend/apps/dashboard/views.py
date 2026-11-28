from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import ALL_ROLES

from .selectors import dashboard_for


class DashboardView(APIView):
    required_roles = ALL_ROLES

    def get(self, request):
        response = Response(dashboard_for(request.user))     # scoped to the authenticated user (FR-DASH-010)
        response['Cache-Control'] = 'private, no-store'
        return response

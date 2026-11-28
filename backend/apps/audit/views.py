from rest_framework import serializers
from rest_framework.views import APIView

from apps.core.pagination import paginate
from apps.core.permissions import ADMIN

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    user_email = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = ['id', 'user', 'user_email', 'action', 'entity_type', 'entity_id', 'old_value', 'new_value',
                  'reason', 'created_at']

    def get_user_email(self, obj):
        return obj.user.email if obj.user_id else None


class AuditLogView(APIView):
    required_roles = {ADMIN}

    def get(self, request):
        qs = AuditLog.objects.select_related('user')
        p = request.query_params
        if p.get('user'):
            qs = qs.filter(user_id=p['user'])
        if p.get('action'):
            qs = qs.filter(action=p['action'])
        if p.get('entity_type'):
            qs = qs.filter(entity_type=p['entity_type'])
        if p.get('date_from'):
            qs = qs.filter(created_at__date__gte=p['date_from'])
        if p.get('date_to'):
            qs = qs.filter(created_at__date__lte=p['date_to'])
        return paginate(request, qs, AuditLogSerializer)

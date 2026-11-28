from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.pagination import paginate
from apps.core.permissions import ADMIN, ALL_ROLES, TEACHER

from . import services
from .models import Notification
from .serializers import AnnouncementInSerializer, AnnouncementSerializer, NotificationSerializer


class NotificationListView(APIView):
    required_roles = ALL_ROLES

    def get(self, request):
        qs = Notification.objects.filter(recipient=request.user)
        if request.query_params.get('is_read') in ('true', 'false'):
            qs = qs.filter(is_read=request.query_params['is_read'] == 'true')
        return paginate(request, qs, NotificationSerializer)


class UnreadCountView(APIView):
    required_roles = ALL_ROLES

    def get(self, request):
        response = Response({'unread': services.unread_count(request.user)})
        response['Cache-Control'] = 'private, no-store'
        return response


class NotificationReadView(APIView):
    required_roles = ALL_ROLES

    def post(self, request, pk):
        services.mark_read(request.user, pk)
        return Response({'id': pk, 'is_read': True})


class NotificationReadAllView(APIView):
    required_roles = ALL_ROLES

    def post(self, request):
        return Response({'updated': services.mark_all_read(request.user)})


class AnnouncementListCreateView(APIView):
    required_roles = {'GET': ALL_ROLES, 'POST': {ADMIN, TEACHER}}

    def get(self, request):
        qs = services.visible_announcements(request.user)
        if request.query_params.get('course'):
            qs = qs.filter(course_id=request.query_params['course'])
        return paginate(request, qs, AnnouncementSerializer)

    def post(self, request):
        s = AnnouncementInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        created = services.create_announcements(request.user, d.get('course_ids', []), d['title'], d['body'])
        return Response(AnnouncementSerializer(created, many=True).data, status=201)

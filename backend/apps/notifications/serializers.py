from rest_framework import serializers

from .models import Announcement, Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'type', 'title', 'message', 'related_type', 'related_id', 'is_read', 'read_at', 'created_at']


class AnnouncementSerializer(serializers.ModelSerializer):
    course_code = serializers.SerializerMethodField()
    author_name = serializers.CharField(source='author.full_name')

    class Meta:
        model = Announcement
        fields = ['id', 'course', 'course_code', 'title', 'body', 'author_name', 'created_at']

    def get_course_code(self, obj):
        return obj.course.code if obj.course_id else None


class AnnouncementInSerializer(serializers.Serializer):
    course_ids = serializers.ListField(child=serializers.IntegerField(), required=False, allow_empty=True)
    title = serializers.CharField(max_length=150)
    body = serializers.CharField(max_length=5000)

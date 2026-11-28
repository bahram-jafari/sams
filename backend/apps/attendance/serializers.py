from rest_framework import serializers

from .models import Attendance


class EntrySerializer(serializers.Serializer):
    student_id = serializers.IntegerField()
    status = serializers.ChoiceField(choices=Attendance.Status.choices)
    updated_at = serializers.DateTimeField(required=False, allow_null=True)


class RecordInSerializer(serializers.Serializer):
    session_date = serializers.DateField()
    entries = EntrySerializer(many=True, allow_empty=False)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')


class CorrectInSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Attendance.Status.choices)
    updated_at = serializers.DateTimeField(required=False, allow_null=True)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')


class AttendanceOutSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attendance
        fields = ['id', 'enrollment', 'session_date', 'status', 'updated_at']

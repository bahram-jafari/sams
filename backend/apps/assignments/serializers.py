from rest_framework import serializers

from .models import Assignment, AssignmentSubmission


class PassThrough(serializers.BaseSerializer):
    def to_representation(self, instance):
        return instance


class AssignmentInSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=150)
    description = serializers.CharField(max_length=5000)
    deadline = serializers.DateTimeField()
    max_marks = serializers.DecimalField(max_digits=7, decimal_places=2, min_value=0.01, max_value=1000)
    allow_late = serializers.BooleanField(required=False)


class AssignmentOutSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source='course.code')
    has_attachment = serializers.SerializerMethodField()

    class Meta:
        model = Assignment
        fields = ['id', 'course', 'course_code', 'title', 'description', 'deadline', 'max_marks', 'allow_late',
                  'status', 'has_attachment', 'attachment_name', 'created_at', 'published_at', 'updated_at']

    def get_has_attachment(self, obj):
        return bool(obj.attachment_path)


class SubmissionReceiptSerializer(serializers.ModelSerializer):
    assignment_title = serializers.CharField(source='assignment.title')

    class Meta:
        model = AssignmentSubmission
        fields = ['id', 'assignment', 'assignment_title', 'original_filename', 'file_size', 'submitted_at',
                  'is_late', 'status', 'resubmission_count']


class MarkInSerializer(serializers.Serializer):
    marks = serializers.DecimalField(max_digits=7, decimal_places=2, min_value=0)
    feedback = serializers.CharField(max_length=2000, required=False, allow_blank=True, default='')
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')


class UploadSerializer(serializers.Serializer):
    file = serializers.FileField()

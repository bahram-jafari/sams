from rest_framework import serializers

from .models import Examination


class ExamInSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=150)
    exam_type = serializers.ChoiceField(choices=Examination.Type.choices)
    exam_date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    location = serializers.CharField(max_length=100)
    max_marks = serializers.DecimalField(max_digits=7, decimal_places=2, min_value=0.01)


class ExamOutSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source='course.code')

    class Meta:
        model = Examination
        fields = ['id', 'course', 'course_code', 'title', 'exam_type', 'exam_date', 'start_time', 'end_time',
                  'location', 'max_marks', 'status', 'published_at', 'updated_at']


class PublishInSerializer(serializers.Serializer):
    acknowledge_conflicts = serializers.BooleanField(required=False, default=False)

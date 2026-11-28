from rest_framework import serializers

from .models import Course, CourseScheduleSlot, Enrollment


class CourseInSerializer(serializers.Serializer):
    code = serializers.RegexField(r'^[A-Za-z0-9]{3,20}$', max_length=20,
                                  error_messages={'invalid': 'Use 3 to 20 letters and digits.'})
    title = serializers.CharField(max_length=150)
    description = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    credit_hours = serializers.IntegerField(min_value=1, max_value=10)
    term = serializers.CharField(max_length=30)
    capacity = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    low_attendance_threshold = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100,
                                                        required=False)


class SlotSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseScheduleSlot
        fields = ['id', 'weekday', 'start_time', 'end_time', 'room']
        read_only_fields = ['id']

    def validate_weekday(self, value):
        if not 1 <= value <= 7:
            raise serializers.ValidationError('Weekday must be 1 (Monday) to 7 (Sunday).')
        return value


class CourseOutSerializer(serializers.ModelSerializer):
    instructor_id = serializers.IntegerField(read_only=True)
    instructor_name = serializers.SerializerMethodField()
    enrolled_count = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = ['id', 'code', 'title', 'description', 'credit_hours', 'term', 'capacity',
                  'low_attendance_threshold', 'status', 'instructor_id', 'instructor_name', 'enrolled_count', 'created_at']

    def get_instructor_name(self, obj):
        return obj.instructor.user.full_name if obj.instructor_id else None

    def get_enrolled_count(self, obj):
        return obj.enrollments.filter(status=Enrollment.Status.ACTIVE).count()


class EnrollmentOutSerializer(serializers.ModelSerializer):
    student_number = serializers.CharField(source='student.student_number')
    student_name = serializers.CharField(source='student.user.full_name')
    email = serializers.CharField(source='student.user.email')
    student_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = Enrollment
        fields = ['id', 'student_id', 'student_number', 'student_name', 'email', 'status', 'enrolled_at']

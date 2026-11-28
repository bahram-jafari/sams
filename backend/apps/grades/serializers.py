from rest_framework import serializers


class RuleInSerializer(serializers.Serializer):
    assignment_weight = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100)
    midterm_weight = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100)
    final_weight = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100)
    other_weight = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100)
    pass_percentage = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100, required=False,
                                               default=50)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')


class ExamMarkRowSerializer(serializers.Serializer):
    student_id = serializers.IntegerField()
    marks = serializers.DecimalField(max_digits=7, decimal_places=2)
    updated_at = serializers.DateTimeField(required=False, allow_null=True)


class ExamMarksInSerializer(serializers.Serializer):
    rows = ExamMarkRowSerializer(many=True, allow_empty=False)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')


class GradeChangeSerializer(serializers.Serializer):
    marks = serializers.DecimalField(max_digits=7, decimal_places=2)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')
    updated_at = serializers.DateTimeField(required=False, allow_null=True)


class ReleaseInSerializer(serializers.Serializer):
    scope = serializers.ChoiceField(choices=['assignment', 'exam', 'final'])
    id = serializers.IntegerField(required=False)


class BandSerializer(serializers.Serializer):
    letter = serializers.CharField(max_length=3)
    min_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100)


class BandsInSerializer(serializers.Serializer):
    bands = BandSerializer(many=True, allow_empty=False)

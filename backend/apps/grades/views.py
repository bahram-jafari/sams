from django.http import StreamingHttpResponse
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import ValidationFailed
from apps.core.permissions import ADMIN, ALL_ROLES, STUDENT, TEACHER
from apps.courses.access import get_visible_course, require_manager

from . import services
from .models import GradeBand
from .serializers import (BandsInSerializer, ExamMarksInSerializer, GradeChangeSerializer, ReleaseInSerializer,
                          RuleInSerializer)


def _bands():
    return [{'letter': b.letter, 'min_percent': b.min_percent} for b in GradeBand.objects.all()]


class GradingRuleView(APIView):
    required_roles = {'GET': {TEACHER, ADMIN}, 'PUT': {TEACHER, ADMIN}}

    def get(self, request, pk):
        course = get_visible_course(request.user, pk)
        require_manager(request.user, course, admin_allowed=True)
        rule = services.get_rule(course)
        return Response(None if rule is None else {**rule.weights(), 'pass_percentage': rule.pass_percentage})

    def put(self, request, pk):
        s = RuleInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        weights = {'assignment': d['assignment_weight'], 'midterm': d['midterm_weight'],
                   'final': d['final_weight'], 'other': d['other_weight']}
        rule = services.set_grading_rule(pk, weights, d['pass_percentage'], d['reason'], request.user)
        return Response({**rule.weights(), 'pass_percentage': rule.pass_percentage})


class CourseGradesView(APIView):
    required_roles = {TEACHER, ADMIN}

    def get(self, request, pk):
        matrix = services.course_matrix(request.user, pk)
        if request.query_params.get('export') == 'csv':
            response = StreamingHttpResponse(services.matrix_csv_lines(matrix), content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="grades-{matrix["course"]}.csv"'
            return response
        return Response(matrix)


class ExamGradesView(APIView):
    required_roles = {TEACHER, ADMIN}

    def put(self, request, pk):
        s = ExamMarksInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        saved = services.enter_exam_marks(pk, [dict(r) for r in d['rows']], d['reason'], request.user)
        return Response({'saved': [{'id': g.id, 'student_id': g.enrollment.student_id, 'marks': g.marks,
                                    'updated_at': g.updated_at} for g in saved]})


class GradeChangeView(APIView):
    required_roles = {TEACHER, ADMIN}

    def patch(self, request, pk):
        s = GradeChangeSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        g = services.change_released_grade(pk, d['marks'], d['reason'], d.get('updated_at'), request.user)
        return Response({'id': g.id, 'marks': g.marks, 'is_released': g.is_released, 'updated_at': g.updated_at})


class GradeReleaseView(APIView):
    required_roles = {TEACHER, ADMIN}

    def post(self, request, pk):
        s = ReleaseInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        if d['scope'] == 'final':
            return Response({'released_students': services.release_final(pk, request.user)})
        if 'id' not in d:
            raise ValidationFailed(details={'id': ['This field is required.']})
        return Response({'released': services.release_component(pk, d['scope'], d['id'], request.user)})


class MyGradesView(APIView):
    required_roles = {STUDENT}

    def get(self, request):
        return Response({'courses': services.student_grades(request.user, request.query_params.get('course'))})


class GradeBandsView(APIView):
    required_roles = {'GET': ALL_ROLES, 'PUT': {ADMIN}}

    def get(self, request):
        return Response(_bands())

    def put(self, request):
        s = BandsInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.replace_grade_bands([dict(b) for b in s.validated_data['bands']], request.user)
        return Response(_bands())

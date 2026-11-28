from rest_framework.response import Response
from rest_framework.views import APIView

from apps.assignments.serializers import PassThrough
from apps.core.pagination import paginate
from apps.core.permissions import ADMIN, ALL_ROLES, STUDENT, TEACHER, is_student
from apps.courses.access import get_visible_course

from . import services
from .models import Examination
from .serializers import ExamInSerializer, ExamOutSerializer, PublishInSerializer


class CourseExamsView(APIView):
    required_roles = {'GET': ALL_ROLES, 'POST': {TEACHER, ADMIN}}

    def get(self, request, pk):
        course = get_visible_course(request.user, pk)
        qs = Examination.objects.filter(course=course).select_related('course')
        if is_student(request.user):
            qs = [e for e in qs if services.student_can_see(e)]
        elif request.query_params.get('status'):
            qs = qs.filter(status=request.query_params['status'])
        return paginate(request, qs, ExamOutSerializer)

    def post(self, request, pk):
        s = ExamInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return Response(ExamOutSerializer(services.create_exam(pk, s.validated_data, request.user)).data, status=201)


class ExamDetailView(APIView):
    required_roles = {'GET': ALL_ROLES, 'PATCH': {TEACHER, ADMIN}}

    def get(self, request, pk):
        return Response(ExamOutSerializer(services.get_exam_for_read(request.user, pk)).data)

    def patch(self, request, pk):
        s = ExamInSerializer(data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        return Response(ExamOutSerializer(services.update_exam(pk, s.validated_data, request.user)).data)


class ExamPublishView(APIView):
    required_roles = {TEACHER, ADMIN}

    def post(self, request, pk):
        s = PublishInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        exam = services.publish_exam(pk, request.user, s.validated_data['acknowledge_conflicts'])
        return Response(ExamOutSerializer(exam).data)


class ExamCancelView(APIView):
    required_roles = {TEACHER, ADMIN}

    def post(self, request, pk):
        return Response(ExamOutSerializer(services.cancel_exam(pk, request.user)).data)


class ExamConflictCheckView(APIView):
    """Preview of student conflicts for the editor (FR-EXAM-005)."""
    required_roles = {TEACHER, ADMIN}

    def get(self, request, pk):
        exam = services.get_exam_for_manage(request.user, pk)
        return Response({'students': services.student_conflicts(exam)})


class MyExamsView(APIView):
    required_roles = {STUDENT}

    def get(self, request):
        qs = services.exams_for_student(request.user, request.query_params.get('course'))
        return paginate(request, qs.order_by('exam_date', 'start_time'), ExamOutSerializer)


class ExamConflictsReportView(APIView):
    required_roles = {ADMIN}

    def get(self, request):
        term = request.query_params.get('term', '')
        return Response({'term': term, 'conflicts': services.conflict_report(term) if term else []})

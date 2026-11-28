from django.http import FileResponse
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import NotFound
from apps.core.pagination import paginate
from apps.core.permissions import ADMIN, ALL_ROLES, STUDENT, TEACHER, is_student, is_teacher
from apps.core.storage import open_private
from apps.courses.access import get_visible_course, is_instructor, require_manager

from . import services
from .models import Assignment, AssignmentSubmission
from .serializers import (AssignmentInSerializer, AssignmentOutSerializer, MarkInSerializer, PassThrough,
                          SubmissionReceiptSerializer, UploadSerializer)


def _file_response(path, filename):
    try:
        handle = open_private(path)
    except (FileNotFoundError, ValueError):
        raise NotFound()
    response = FileResponse(handle, as_attachment=True, filename=filename)
    response['X-Content-Type-Options'] = 'nosniff'
    return response


class CourseAssignmentsView(APIView):
    required_roles = {'GET': ALL_ROLES, 'POST': {TEACHER}}
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, pk):
        course = get_visible_course(request.user, pk)
        qs = Assignment.objects.filter(course=course).select_related('course')
        if is_student(request.user):
            qs = qs.exclude(status=Assignment.Status.DRAFT)
        if request.query_params.get('status'):
            qs = qs.filter(status=request.query_params['status'])
        return paginate(request, qs.order_by('deadline', 'id'), AssignmentOutSerializer)

    def post(self, request, pk):
        s = AssignmentInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        a = services.create_assignment(pk, s.validated_data, request.FILES.get('attachment'), request.user)
        return Response(AssignmentOutSerializer(a).data, status=201)


class AssignmentDetailView(APIView):
    required_roles = {'GET': ALL_ROLES, 'PATCH': {TEACHER}, 'DELETE': {TEACHER}}
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, pk):
        return Response(AssignmentOutSerializer(services.get_assignment_for_read(request.user, pk)).data)

    def patch(self, request, pk):
        s = AssignmentInSerializer(data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        a = services.update_assignment(pk, s.validated_data, request.FILES.get('attachment'), request.user)
        return Response(AssignmentOutSerializer(a).data)

    def delete(self, request, pk):
        services.delete_assignment(pk, request.user)
        return Response(status=204)


class AssignmentPublishView(APIView):
    required_roles = {TEACHER}

    def post(self, request, pk):
        return Response(AssignmentOutSerializer(services.publish_assignment(pk, request.user)).data)


class AssignmentCloseView(APIView):
    required_roles = {TEACHER}

    def post(self, request, pk):
        return Response(AssignmentOutSerializer(services.close_assignment(pk, request.user)).data)


class AssignmentAttachmentView(APIView):
    required_roles = {TEACHER, STUDENT, ADMIN}

    def get(self, request, pk):
        a = services.get_assignment_for_read(request.user, pk)
        if not a.attachment_path:
            raise NotFound()
        return _file_response(a.attachment_path, a.attachment_name or 'attachment')


class MyAssignmentsView(APIView):
    required_roles = {STUDENT}

    def get(self, request):
        return paginate(request, services.student_view_rows(request.user, request.query_params), PassThrough)


class SubmissionView(APIView):
    required_roles = {'GET': {STUDENT}, 'POST': {STUDENT}}
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        s = UploadSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        sub, created = services.submit_assignment(pk, request.user, s.validated_data['file'])
        return Response(SubmissionReceiptSerializer(sub).data, status=201 if created else 200)

    def get(self, request, pk):
        sub = AssignmentSubmission.objects.select_related('assignment').filter(assignment_id=pk, student_id=request.user.pk).first()
        if sub is None:
            raise NotFound()
        return Response(SubmissionReceiptSerializer(sub).data)


class AssignmentSubmissionsView(APIView):
    required_roles = {TEACHER, ADMIN}

    def get(self, request, pk):
        a = services.get_assignment_for_read(request.user, pk)
        require_manager(request.user, a.course, admin_allowed=True)
        rows = services.roster_with_submissions(a, request.query_params.get('status'))
        return paginate(request, rows, PassThrough)


class SubmissionFileView(APIView):
    required_roles = {TEACHER, ADMIN}

    def get(self, request, pk):
        sub = AssignmentSubmission.objects.select_related('assignment__course', 'student__user').filter(pk=pk).first()
        if sub is None:
            raise NotFound()
        get_visible_course(request.user, sub.assignment.course_id)
        require_manager(request.user, sub.assignment.course, admin_allowed=True)
        return _file_response(sub.file_path, sub.original_filename)


class SubmissionMarkView(APIView):
    required_roles = {TEACHER}

    def patch(self, request, pk):
        s = MarkInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        sub = services.mark_submission(pk, request.user, d['marks'], d['feedback'], d['reason'])
        return Response(SubmissionReceiptSerializer(sub).data | {'marks': sub.marks, 'feedback': sub.feedback})

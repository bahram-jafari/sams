from django.db.models import Q
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import PermissionDenied
from apps.core.pagination import paginate
from apps.core.permissions import ADMIN, ALL_ROLES, STUDENT, TEACHER

from . import services
from .access import courses_visible_to, get_visible_course, is_instructor
from .models import Enrollment
from .serializers import (CourseInSerializer, CourseOutSerializer, EnrollmentOutSerializer, SlotSerializer)


class CourseListCreateView(APIView):
    required_roles = {'GET': ALL_ROLES, 'POST': {ADMIN}}

    def get(self, request):
        qs = courses_visible_to(request.user, active_only=True).select_related('instructor__user')
        p = request.query_params
        if p.get('search'):
            qs = qs.filter(Q(code__icontains=p['search']) | Q(title__icontains=p['search']))
        if p.get('term'):
            qs = qs.filter(term=p['term'])
        if p.get('status'):
            qs = qs.filter(status=p['status'])
        return paginate(request, qs.order_by('code'), CourseOutSerializer)

    def post(self, request):
        s = CourseInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return Response(CourseOutSerializer(services.create_course(s.validated_data, request.user)).data, status=201)


class CourseDetailView(APIView):
    required_roles = {'GET': ALL_ROLES, 'PATCH': {ADMIN}}

    def get(self, request, pk):
        course = get_visible_course(request.user, pk)
        data = CourseOutSerializer(course).data
        data['slots'] = SlotSerializer(course.slots.all(), many=True).data
        if request.user.role == STUDENT:
            enr = Enrollment.objects.filter(course=course, student_id=request.user.pk).first()
            data['my_enrollment_status'] = enr.status if enr else None
        return Response(data)

    def patch(self, request, pk):
        s = CourseInSerializer(data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        return Response(CourseOutSerializer(services.update_course(pk, s.validated_data, request.user)).data)


class CourseArchiveView(APIView):
    required_roles = {ADMIN}

    def post(self, request, pk):
        return Response(CourseOutSerializer(services.archive_course(pk, request.user)).data)


class _InstructorIn(serializers.Serializer):
    teacher_id = serializers.IntegerField()


class CourseInstructorView(APIView):
    required_roles = {ADMIN}

    def put(self, request, pk):
        s = _InstructorIn(data=request.data)
        s.is_valid(raise_exception=True)
        return Response(CourseOutSerializer(services.assign_instructor(pk, s.validated_data['teacher_id'], request.user)).data)


class _SlotsIn(serializers.Serializer):
    slots = SlotSerializer(many=True)


class CourseSlotsView(APIView):
    required_roles = {'GET': ALL_ROLES, 'PUT': {ADMIN}}

    def get(self, request, pk):
        return Response(SlotSerializer(get_visible_course(request.user, pk).slots.all(), many=True).data)

    def put(self, request, pk):
        s = _SlotsIn(data=request.data)
        s.is_valid(raise_exception=True)
        slots = services.set_schedule(pk, [dict(x) for x in s.validated_data['slots']], request.user)
        return Response(SlotSerializer(slots, many=True).data)


class _EnrollIn(serializers.Serializer):
    student_ids = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=500)


class _EnrollBulkIn(serializers.Serializer):
    student_numbers = serializers.ListField(child=serializers.CharField(max_length=20), min_length=1, max_length=500)


class CourseEnrollmentsView(APIView):
    required_roles = {'GET': {ADMIN, TEACHER}, 'POST': {ADMIN}}

    def get(self, request, pk):
        course = get_visible_course(request.user, pk)
        if request.user.role == TEACHER and not is_instructor(request.user, course):
            raise PermissionDenied()
        qs = course.enrollments.select_related('student__user').order_by('student__user__last_name', 'id')
        status = request.query_params.get('status', Enrollment.Status.ACTIVE)
        if status != 'ALL':
            qs = qs.filter(status=status)
        return paginate(request, qs, EnrollmentOutSerializer)

    def post(self, request, pk):
        s = _EnrollIn(data=request.data)
        s.is_valid(raise_exception=True)
        results = services.enroll_students(pk, s.validated_data['student_ids'], request.user)
        return Response({'results': [{'student_id': sid, 'result': r} for sid, r in results]})


class CourseEnrollmentsBulkView(APIView):
    required_roles = {ADMIN}

    def post(self, request, pk):
        s = _EnrollBulkIn(data=request.data)
        s.is_valid(raise_exception=True)
        return Response({'results': services.enroll_by_numbers(pk, s.validated_data['student_numbers'], request.user)})


class EnrollmentDropView(APIView):
    required_roles = {ADMIN}

    def delete(self, request, pk):
        services.drop_enrollment(pk, request.user)
        return Response(status=204)


class MyCoursesView(APIView):
    required_roles = {STUDENT, TEACHER}

    def get(self, request):
        qs = courses_visible_to(request.user, active_only=True).select_related('instructor__user')
        if request.user.role == TEACHER:
            qs = qs.filter(status='ACTIVE')
        return paginate(request, qs.order_by('code'), CourseOutSerializer)

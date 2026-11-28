from django.http import StreamingHttpResponse
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.assignments.serializers import PassThrough
from apps.core.permissions import ADMIN, STUDENT, TEACHER

from . import services
from .models import Attendance
from .serializers import AttendanceOutSerializer, CorrectInSerializer, RecordInSerializer


class CourseAttendanceView(APIView):
    required_roles = {'GET': {TEACHER, ADMIN}, 'PUT': {TEACHER, ADMIN}}

    def get(self, request, pk):
        day = services.parse_date(request.query_params.get('date'))
        return Response({'date': day, 'rows': services.attendance_sheet(request.user, pk, day)})

    def put(self, request, pk):
        s = RecordInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        saved = services.record_attendance(pk, d['session_date'], [dict(e) for e in d['entries']], request.user, d['reason'])
        return Response({'saved': AttendanceOutSerializer(saved, many=True).data})


class AttendanceCorrectView(APIView):
    required_roles = {TEACHER, ADMIN}

    def patch(self, request, pk):
        s = CorrectInSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        record = services.correct_attendance(pk, d['status'], d.get('updated_at'), d['reason'], request.user)
        return Response(AttendanceOutSerializer(record).data)


class _Echo:
    def write(self, value):
        return value


class AttendanceSummaryView(APIView):
    required_roles = {TEACHER, ADMIN}

    def get(self, request, pk):
        course, rows = services.course_summary(request.user, pk, request.query_params.get('low_only') == 'true')
        if request.query_params.get('export') == 'csv':
            import csv
            writer = csv.writer(_Echo())
            head = ['Student number', 'Name', 'Present', 'Late', 'Absent', 'Excused', 'Percentage', 'Low attendance']
            lines = [writer.writerow(head)] + [writer.writerow([
                r['student_number'], r['student_name'], r['present'], r['late'], r['absent'], r['excused'],
                '' if r['percentage'] is None else r['percentage'], 'yes' if r['low'] else 'no']) for r in rows]
            response = StreamingHttpResponse(lines, content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="attendance-{course.code}.csv"'
            return response
        return Response({'course': course.code, 'threshold': course.low_attendance_threshold, 'rows': rows})


class MyAttendanceView(APIView):
    required_roles = {STUDENT}

    def get(self, request):
        return Response({'courses': services.my_attendance(request.user, request.query_params.get('course'))})

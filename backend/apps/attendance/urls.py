from django.urls import path

from . import views

urlpatterns = [
    path('courses/<int:pk>/attendance/', views.CourseAttendanceView.as_view(), name='course-attendance'),
    path('courses/<int:pk>/attendance/summary/', views.AttendanceSummaryView.as_view(), name='attendance-summary'),
    path('attendance/<int:pk>/', views.AttendanceCorrectView.as_view(), name='attendance-correct'),
    path('me/attendance/', views.MyAttendanceView.as_view(), name='my-attendance'),
]

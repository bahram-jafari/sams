from django.urls import path

from . import views

urlpatterns = [
    path('courses/', views.CourseListCreateView.as_view(), name='course-list'),
    path('courses/<int:pk>/', views.CourseDetailView.as_view(), name='course-detail'),
    path('courses/<int:pk>/archive/', views.CourseArchiveView.as_view(), name='course-archive'),
    path('courses/<int:pk>/instructor/', views.CourseInstructorView.as_view(), name='course-instructor'),
    path('courses/<int:pk>/slots/', views.CourseSlotsView.as_view(), name='course-slots'),
    path('courses/<int:pk>/enrollments/', views.CourseEnrollmentsView.as_view(), name='course-enrollments'),
    path('courses/<int:pk>/enrollments/bulk/', views.CourseEnrollmentsBulkView.as_view(), name='course-enrollments-bulk'),
    path('enrollments/<int:pk>/', views.EnrollmentDropView.as_view(), name='enrollment-drop'),
    path('me/courses/', views.MyCoursesView.as_view(), name='my-courses'),
]

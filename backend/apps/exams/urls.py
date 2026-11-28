from django.urls import path

from . import views

urlpatterns = [
    path('courses/<int:pk>/exams/', views.CourseExamsView.as_view(), name='course-exams'),
    path('exams/conflicts/', views.ExamConflictsReportView.as_view(), name='exam-conflicts'),
    path('exams/<int:pk>/', views.ExamDetailView.as_view(), name='exam-detail'),
    path('exams/<int:pk>/publish/', views.ExamPublishView.as_view(), name='exam-publish'),
    path('exams/<int:pk>/cancel/', views.ExamCancelView.as_view(), name='exam-cancel'),
    path('exams/<int:pk>/student-conflicts/', views.ExamConflictCheckView.as_view(), name='exam-student-conflicts'),
    path('me/exams/', views.MyExamsView.as_view(), name='my-exams'),
]

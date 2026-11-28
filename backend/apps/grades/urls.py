from django.urls import path

from . import views

urlpatterns = [
    path('courses/<int:pk>/grading-rule/', views.GradingRuleView.as_view(), name='grading-rule'),
    path('courses/<int:pk>/grades/', views.CourseGradesView.as_view(), name='course-grades'),
    path('courses/<int:pk>/grades/release/', views.GradeReleaseView.as_view(), name='grades-release'),
    path('exams/<int:pk>/grades/', views.ExamGradesView.as_view(), name='exam-grades'),
    path('grades/<int:pk>/', views.GradeChangeView.as_view(), name='grade-change'),
    path('me/grades/', views.MyGradesView.as_view(), name='my-grades'),
    path('grade-bands/', views.GradeBandsView.as_view(), name='grade-bands'),
]

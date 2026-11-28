from django.urls import path

from . import views

urlpatterns = [
    path('courses/<int:pk>/assignments/', views.CourseAssignmentsView.as_view(), name='course-assignments'),
    path('assignments/<int:pk>/', views.AssignmentDetailView.as_view(), name='assignment-detail'),
    path('assignments/<int:pk>/publish/', views.AssignmentPublishView.as_view(), name='assignment-publish'),
    path('assignments/<int:pk>/close/', views.AssignmentCloseView.as_view(), name='assignment-close'),
    path('assignments/<int:pk>/attachment/', views.AssignmentAttachmentView.as_view(), name='assignment-attachment'),
    path('assignments/<int:pk>/submission/', views.SubmissionView.as_view(), name='assignment-submission'),
    path('assignments/<int:pk>/submissions/', views.AssignmentSubmissionsView.as_view(), name='assignment-submissions'),
    path('submissions/<int:pk>/file/', views.SubmissionFileView.as_view(), name='submission-file'),
    path('submissions/<int:pk>/mark/', views.SubmissionMarkView.as_view(), name='submission-mark'),
    path('me/assignments/', views.MyAssignmentsView.as_view(), name='my-assignments'),
]

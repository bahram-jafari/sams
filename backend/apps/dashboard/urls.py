from django.urls import path

from .views import DashboardView

urlpatterns = [path('me/dashboard/', DashboardView.as_view(), name='my-dashboard')]

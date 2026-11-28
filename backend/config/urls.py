from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.core.views import AdminOnlyMixin, HealthView


class SchemaView(AdminOnlyMixin, SpectacularAPIView):
    pass


class DocsView(AdminOnlyMixin, SpectacularSwaggerView):
    url_name = 'schema'


urlpatterns = [
    path('api/v1/health/', HealthView.as_view(), name='health'),
    path('api/v1/schema/', SchemaView.as_view(), name='schema'),
    path('api/v1/docs/', DocsView.as_view(), name='docs'),
    path('api/v1/', include('apps.accounts.urls')),
    path('api/v1/', include('apps.audit.urls')),
    path('api/v1/', include('apps.courses.urls')),
    path('api/v1/', include('apps.assignments.urls')),
    path('api/v1/', include('apps.exams.urls')),
    path('api/v1/', include('apps.attendance.urls')),
    path('api/v1/', include('apps.grades.urls')),
    path('api/v1/', include('apps.notifications.urls')),
    path('api/v1/', include('apps.dashboard.urls')),
]

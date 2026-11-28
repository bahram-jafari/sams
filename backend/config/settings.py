"""SAMS settings. Every environment-specific value comes from an environment variable (NFR-PORT-003)."""
import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None):
    return os.environ.get(name, default)


def env_int(name, default):
    return int(env(name, str(default)))


DEBUG = env('DJANGO_DEBUG', '0') == '1'
SECRET_KEY = env('DJANGO_SECRET_KEY', 'dev-insecure-key-change-me' if DEBUG else None)
if not SECRET_KEY:
    raise ImproperlyConfigured('DJANGO_SECRET_KEY is required when DEBUG is off.')
ALLOWED_HOSTS = [h for h in env('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if h]
FRONTEND_ORIGIN = env('FRONTEND_ORIGIN', '')   # e.g. https://sams.example.edu ; empty disables the Origin check
FRONTEND_URL = env('FRONTEND_URL', FRONTEND_ORIGIN or 'http://localhost:5173')

INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'rest_framework',
    'rest_framework_simplejwt.token_blacklist',
    'drf_spectacular',
    'apps.core',
    'apps.accounts',
    'apps.audit',
    'apps.courses',
    'apps.assignments',
    'apps.exams',
    'apps.attendance',
    'apps.grades',
    'apps.notifications',
    'apps.dashboard',
]
AUTH_USER_MODEL = 'accounts.User'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.middleware.common.CommonMiddleware',
    'apps.core.middleware.RequestIdMiddleware',
]
ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'
TEMPLATES = [{'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [], 'APP_DIRS': True,
              'OPTIONS': {'context_processors': []}}]   # only used by the API documentation page

if env('POSTGRES_HOST'):
    DATABASES = {'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': env('POSTGRES_DB', 'sams'), 'USER': env('POSTGRES_USER', 'sams'),
        'PASSWORD': env('POSTGRES_PASSWORD', ''), 'HOST': env('POSTGRES_HOST'),
        'PORT': env('POSTGRES_PORT', '5432'), 'CONN_MAX_AGE': 60,
    }}
else:  # development convenience only; production uses PostgreSQL
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}

PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
]
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 10}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = env('INSTITUTION_TIME_ZONE', 'Asia/Kabul')
USE_TZ = True
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_PRIVATE_ROOT = env('MEDIA_PRIVATE_ROOT', str(BASE_DIR / 'media_private'))
MAX_UPLOAD_MB = env_int('MAX_UPLOAD_MB', 10)
DATA_UPLOAD_MAX_MEMORY_SIZE = (MAX_UPLOAD_MB + 1) * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024

# Policies from the SRS (values marked with a dagger there); all overridable by environment.
LOGIN_MAX_FAILURES = env_int('LOGIN_MAX_FAILURES', 5)
LOGIN_LOCK_MINUTES = env_int('LOGIN_LOCK_MINUTES', 15)
RESET_TOKEN_MINUTES = env_int('RESET_TOKEN_MINUTES', 60)
REFRESH_IDLE_MINUTES = env_int('REFRESH_IDLE_MINUTES', 30)
ATTENDANCE_EDIT_WINDOW_DAYS = env_int('ATTENDANCE_EDIT_WINDOW_DAYS', 7)
NOTIFICATION_RETENTION_DAYS = env_int('NOTIFICATION_RETENTION_DAYS', 180)
DASHBOARD_UPCOMING_DAYS = env_int('DASHBOARD_UPCOMING_DAYS', 14)
REMINDER_HOURS = env_int('REMINDER_HOURS', 24)
REFRESH_COOKIE_NAME = 'sams_refresh'
REFRESH_COOKIE_PATH = '/api/v1/auth/'
COOKIE_SECURE = env('COOKIE_SECURE', '0' if DEBUG else '1') == '1'

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=env_int('JWT_ACCESS_MINUTES', 15)),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=env_int('JWT_REFRESH_DAYS', 7)),
    'ROTATE_REFRESH_TOKENS': False,
    'BLACKLIST_AFTER_ROTATION': False,   # rotation is done explicitly in accounts.services.refresh
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['rest_framework_simplejwt.authentication.JWTAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['apps.core.permissions.IsAuthenticatedActive', 'apps.core.permissions.HasRole'],
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_PARSER_CLASSES': ['rest_framework.parsers.JSONParser', 'rest_framework.parsers.MultiPartParser'],
    'EXCEPTION_HANDLER': 'apps.core.errors.api_exception_handler',
    'DEFAULT_THROTTLE_CLASSES': ['rest_framework.throttling.UserRateThrottle', 'rest_framework.throttling.AnonRateThrottle'],
    'DEFAULT_THROTTLE_RATES': {'user': env('THROTTLE_USER', '120/min'), 'anon': env('THROTTLE_USER', '120/min'),
                               'auth': env('THROTTLE_AUTH', '10/min')},
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'COERCE_DECIMAL_TO_STRING': True,
}
SPECTACULAR_SETTINGS = {'TITLE': 'SAMS API', 'VERSION': '1.0.0', 'SERVE_INCLUDE_SCHEMA': False}

EMAIL_BACKEND = env('EMAIL_BACKEND', 'django.core.mail.backends.smtp.EmailBackend' if env('EMAIL_HOST')
                    else 'django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = env('EMAIL_HOST', 'localhost')
EMAIL_PORT = env_int('EMAIL_PORT', 587)
EMAIL_USE_TLS = env('EMAIL_USE_TLS', '1') == '1'
EMAIL_HOST_USER = env('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD', '')
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', 'SAMS <no-reply@localhost>')

if not DEBUG:
    SECURE_SSL_REDIRECT = env('SECURE_SSL_REDIRECT', '1') == '1'
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'

LOGGING = {
    'version': 1, 'disable_existing_loggers': False,
    'formatters': {'plain': {'format': '%(asctime)s %(levelname)s %(name)s %(message)s'}},
    'handlers': {'console': {'class': 'logging.StreamHandler', 'formatter': 'plain'}},
    'root': {'handlers': ['console'], 'level': env('LOG_LEVEL', 'INFO')},
}

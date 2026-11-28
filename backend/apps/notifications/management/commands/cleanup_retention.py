from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.accounts.models import PasswordResetToken
from apps.core.timeutils import now
from apps.notifications.models import Notification


class Command(BaseCommand):
    help = 'Delete old notifications and expired reset tokens (FR-NOTIF-012, DR-RET-002).'

    def handle(self, *args, **options):
        n, _ = Notification.objects.filter(created_at__lt=now() - timedelta(days=settings.NOTIFICATION_RETENTION_DAYS)).delete()
        t, _ = PasswordResetToken.objects.filter(expires_at__lt=now() - timedelta(days=7)).delete()
        self.stdout.write(f'cleanup notifications={n} reset_tokens={t}')

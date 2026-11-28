from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import F

from apps.core.timeutils import now
from apps.notifications.models import Notification


class Command(BaseCommand):
    help = 'Send queued e-mail copies of notifications; retry up to 3 times with back-off (FR-NOTIF-011).'

    def add_arguments(self, parser):
        parser.add_argument('--batch', type=int, default=100)

    def handle(self, *args, **options):
        sent = failed = 0
        with transaction.atomic():
            rows = list(Notification.objects.select_for_update(skip_locked=True)
                        .filter(email_status='PENDING', email_attempts__lt=3,
                                created_at__lte=now() - timedelta(minutes=5) * F('email_attempts'))
                        .select_related('recipient')[:options['batch']])
            for n in rows:
                try:
                    send_mail(n.title, n.message, settings.DEFAULT_FROM_EMAIL, [n.recipient.email])
                    n.email_status = 'SENT'
                    sent += 1
                except Exception:
                    n.email_attempts += 1
                    n.email_status = 'FAILED' if n.email_attempts >= 3 else 'PENDING'
                    failed += 1
                n.save(update_fields=['email_status', 'email_attempts'])
        self.stdout.write(f'emails sent={sent} failed={failed}')

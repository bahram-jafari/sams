import os

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User
from apps.accounts.services import check_new_password


class Command(BaseCommand):
    help = 'Create the first Administrator from SAMS_ADMIN_EMAIL and SAMS_ADMIN_PASSWORD (or --email/--password).'

    def add_arguments(self, parser):
        parser.add_argument('--email', default=os.environ.get('SAMS_ADMIN_EMAIL'))
        parser.add_argument('--password', default=os.environ.get('SAMS_ADMIN_PASSWORD'))

    def handle(self, *args, **opts):
        email, password = opts['email'], opts['password']
        if not email or not password:
            raise CommandError('Provide SAMS_ADMIN_EMAIL and SAMS_ADMIN_PASSWORD.')
        if User.objects.filter(email__iexact=email).exists():
            self.stdout.write('Administrator already exists; nothing to do.')
            return
        check_new_password(password, 'password')
        User.objects.create_user(email, password, first_name='System', last_name='Administrator',
                                 role=User.Role.ADMIN, must_change_password=True)
        self.stdout.write(self.style.SUCCESS(f'Administrator {email} created. Change the password at first login.'))

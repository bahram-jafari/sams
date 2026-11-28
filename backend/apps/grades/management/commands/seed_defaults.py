from django.core.management.base import BaseCommand

from apps.grades.models import GradeBand

DEFAULT_BANDS = [('A', 90), ('B', 80), ('C', 70), ('D', 60), ('E', 50), ('F', 0)]


class Command(BaseCommand):
    help = 'Insert the default grade bands when none exist (BR-GRADE-008). Safe to run repeatedly.'

    def handle(self, *args, **options):
        if GradeBand.objects.exists():
            self.stdout.write('Grade bands already exist.')
            return
        GradeBand.objects.bulk_create([GradeBand(letter=l, min_percent=m) for l, m in DEFAULT_BANDS])
        self.stdout.write(self.style.SUCCESS('Default grade bands created.'))

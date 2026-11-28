from django.utils import timezone


def now():
    return timezone.now()


def today_local():
    """Calendar date in the institution time zone (D-16)."""
    return timezone.localdate()

import json

from .models import AuditLog


def _dump(value):
    if value is None:
        return None
    return value if isinstance(value, str) else json.dumps(value, default=str)


def log(user, action, entity_type, entity_id=None, old=None, new=None, reason=''):
    """Write one audit row inside the caller's transaction."""
    return AuditLog.objects.create(user=user if getattr(user, 'pk', None) else None, action=action,
                                   entity_type=entity_type, entity_id=entity_id,
                                   old_value=_dump(old), new_value=_dump(new), reason=(reason or '')[:500])

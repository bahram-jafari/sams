import os
import uuid

from django.conf import settings
from django.core.files.storage import FileSystemStorage

from .errors import FileTooLarge, ValidationFailed

ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'zip', 'txt'}
SIGNATURES = {'pdf': (b'%PDF',), 'zip': (b'PK',), 'docx': (b'PK',), 'doc': (b'\xd0\xcf\x11\xe0',)}


def storage():
    return FileSystemStorage(location=settings.MEDIA_PRIVATE_ROOT)


def extension(name):
    return os.path.splitext(name or '')[1].lstrip('.').lower()


def validate_upload(upload):
    """FR-ASSIGN-007 / NFR-SEC-005: extension whitelist, size limit and content signature."""
    ext = extension(upload.name)
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationFailed('This file type is not allowed. Use PDF, DOC, DOCX, ZIP or TXT.',
                               details={'file': ['Unsupported file type.']})
    limit = settings.MAX_UPLOAD_MB * 1024 * 1024
    if upload.size > limit:
        raise FileTooLarge(f'The file is larger than {settings.MAX_UPLOAD_MB} MB.')
    upload.seek(0)
    head = upload.read(8)
    upload.seek(0)
    if ext == 'txt':
        try:
            upload.read().decode('utf-8')
        except UnicodeDecodeError:
            raise ValidationFailed('The text file is not valid UTF-8.', details={'file': ['Not a text file.']})
        finally:
            upload.seek(0)
    elif not any(head.startswith(sig) for sig in SIGNATURES[ext]):
        raise ValidationFailed('The file content does not match its extension.',
                               details={'file': ['Content does not match the file type.']})


def save_private(prefix, upload):
    name = f'{prefix}/{uuid.uuid4().hex}.{extension(upload.name)}'
    return storage().save(name, upload)


def delete_private(path):
    if path:
        try:
            storage().delete(path)
        except OSError:
            pass


def open_private(path):
    return storage().open(path, 'rb')

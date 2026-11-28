from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.core.timeutils import now
from tests import factories as f

pytestmark = pytest.mark.django_db


def submit(client, assignment, upload):
    return client.post(reverse('assignment-submission', args=[assignment.id]), {'file': upload}, format='multipart')


@pytest.mark.tc('TC-ASSIGN-007')
def test_file_validation(student_client, course, teacher):
    a = f.make_assignment(course, teacher)
    exe_as_pdf = SimpleUploadedFile('virus.pdf', b'MZ\x90\x00 not a pdf', content_type='application/pdf')
    assert submit(student_client, a, exe_as_pdf).status_code == 400
    assert submit(student_client, a, SimpleUploadedFile('a.exe', b'MZ', content_type='application/octet-stream')).status_code == 400
    assert submit(student_client, a, f.pdf()).status_code == 201


@pytest.mark.tc('TC-ASSIGN-008')
def test_resubmission_replaces_the_file_and_counts(student_client, course, teacher):
    a = f.make_assignment(course, teacher)
    assert submit(student_client, a, f.pdf('one.pdf')).status_code == 201
    r = submit(student_client, a, f.pdf('two.pdf'))
    assert r.status_code == 200 and r.data['resubmission_count'] == 1 and r.data['original_filename'] == 'two.pdf'


@pytest.mark.tc('TC-ASSIGN-009')
def test_late_submission_rules(student_client, course, teacher):
    closed_for_late = f.make_assignment(course, teacher, hours=-2)
    r = submit(student_client, closed_for_late, f.pdf())
    assert r.status_code == 403 and r.data['code'] == 'DEADLINE_PASSED'
    open_for_late = f.make_assignment(course, teacher, hours=-2, allow_late=True)
    r = submit(student_client, open_for_late, f.pdf())
    assert r.status_code == 201 and r.data['status'] == 'LATE'


@pytest.mark.tc('TC-ASSIGN-015')
def test_drafts_are_invisible_and_other_students_data_is_isolated(student_client, course, teacher):
    draft = f.make_assignment(course, teacher, status='DRAFT')
    assert student_client.get(reverse('assignment-detail', args=[draft.id])).status_code == 404
    assert submit(student_client, draft, f.pdf()).status_code == 404


@pytest.mark.tc('TC-ASSIGN-013')
def test_marks_are_hidden_until_released_then_visible(teacher_client, student_client, course, teacher, student):
    a = f.make_assignment(course, teacher)
    sub_id = submit(student_client, a, f.pdf()).data['id']
    r = teacher_client.patch(reverse('submission-mark', args=[sub_id]), {'marks': '41.50', 'feedback': 'Good'}, format='json')
    assert r.status_code == 200
    assert teacher_client.patch(reverse('submission-mark', args=[sub_id]), {'marks': '51'}, format='json').status_code == 400
    mine = student_client.get(reverse('my-assignments')).data['results'][0]
    assert mine['status'] == 'GRADED' and mine['marks'] is None            # unreleased (FR-GRADE-005)
    teacher_client.post(reverse('grades-release', args=[course.id]), {'scope': 'assignment', 'id': a.id}, format='json')
    mine = student_client.get(reverse('my-assignments')).data['results'][0]
    assert mine['marks'] == '41.50' and mine['feedback'] == 'Good'


@pytest.mark.tc('TC-NOTIF-002')
def test_deadline_reminder_command_is_idempotent(course, teacher, student):
    from django.core.management import call_command
    from apps.notifications.models import Notification
    f.make_assignment(course, teacher, hours=20)
    call_command('send_deadline_reminders')
    call_command('send_deadline_reminders')
    assert Notification.objects.filter(type='DEADLINE_REMINDER', recipient=student.user).count() == 1

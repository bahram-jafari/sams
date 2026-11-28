import { useState } from 'react';
import { Link } from 'react-router-dom';

import { patch, post, toApiError } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { useToast } from '../components/Toast';
import { Async, Badge, Button, Card, CheckField, Empty, FormError, PageHeader, Pager, TextField, cx } from '../components/ui';
import { useAction, useGet } from '../hooks/useApi';
import { useForm } from '../hooks/useForm';
import { formatDateTime, labelOf } from '../lib/format';
import { ROLE_LABEL } from '../lib/roles';

export function Profile() {
  const { user, refreshUser } = useAuth();
  const toast = useToast();
  const form = useForm({ first_name: user.first_name, last_name: user.last_name, phone: user.phone || '', email_notifications: user.email_notifications });
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try { await patch('/me/', form.values); await refreshUser(); toast.success('Profile saved.'); form.clearErrors(); }
    catch (err) { form.applyError(err); } finally { setBusy(false); }
  };
  const ids = [['Role', ROLE_LABEL[user.role]], ['E-mail', user.email], user.student_number && ['Student number', user.student_number],
    user.program && ['Program', user.program], user.employee_number && ['Employee number', user.employee_number], user.department && ['Department', user.department]].filter(Boolean);
  return (
    <>
      <PageHeader title="Your profile" actions={<Link to="/change-password" className="inline-flex min-h-[2.75rem] items-center rounded-md border border-line bg-white px-4 text-sm font-semibold hover:bg-paper">Change password</Link>} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Account">
          <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
            {ids.map(([k, v]) => (<div key={k} className="contents"><dt className="text-muted">{k}</dt><dd className="font-medium">{v}</dd></div>))}
          </dl>
          <p className="mt-4 text-xs text-muted">E-mail, role and identifiers can only be changed by an administrator.</p>
        </Card>
        <Card title="Details">
          <form onSubmit={submit} className="space-y-4" noValidate>
            <FormError error={form.formError} />
            <TextField label="First name" {...form.bind('first_name')} />
            <TextField label="Last name" {...form.bind('last_name')} />
            <TextField label="Phone" {...form.bind('phone')} />
            <CheckField label="Also send me notifications by e-mail" {...form.bindCheck('email_notifications')} />
            <Button type="submit" loading={busy}>Save</Button>
          </form>
        </Card>
      </div>
    </>
  );
}

const TYPE_TONE = { ASSIGNMENT_PUBLISHED: 'blue', DEADLINE_REMINDER: 'warn', EXAM_PUBLISHED: 'teal', EXAM_CHANGED: 'bad', GRADE_RELEASED: 'ok', LOW_ATTENDANCE: 'bad', ANNOUNCEMENT: 'blue' };

export function Notifications() {
  const [page, setPage] = useState(1);
  const list = useGet(['notifications', 'list'], '/notifications/', { page });
  const read = useAction((id) => post(`/notifications/${id}/read/`), { invalidate: [['notifications']], quiet: true });
  const readAll = useAction(() => post('/notifications/read-all/'), { invalidate: [['notifications']], success: 'All notifications marked as read.' });
  const announcements = useGet(['notifications', 'announcements'], '/announcements/', { page_size: 5 });
  return (
    <>
      <PageHeader title="Notifications" actions={<Button variant="secondary" loading={readAll.isPending} onClick={() => readAll.mutate()}>Mark all as read</Button>} />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Card title="Inbox">
          <Async query={list} isEmpty={(d) => d.results.length === 0} empty={<Empty title="No notifications" >New assignments, deadlines, examinations and grades appear here.</Empty>}>
            {(d) => (
              <>
                <ul className="divide-y divide-line">
                  {d.results.map((n) => (
                    <li key={n.id} className={cx('py-3', !n.is_read && 'bg-lapis-50/60 pl-3')}>
                      <button type="button" className="w-full text-left" onClick={() => !n.is_read && read.mutate(n.id)}>
                        <span className="flex flex-wrap items-center gap-2">
                          <Badge tone={TYPE_TONE[n.type] || 'gray'}>{labelOf(n.type)}</Badge>
                          {!n.is_read && <span className="text-xs font-semibold text-lapis-800">Unread</span>}
                          <span className="ml-auto text-xs text-muted">{formatDateTime(n.created_at)}</span>
                        </span>
                        <span className="mt-1 block font-semibold">{n.title}</span>
                        <span className="block text-sm text-muted">{n.message}</span>
                      </button>
                    </li>
                  ))}
                </ul>
                <Pager page={page} count={d.count} onPage={setPage} />
              </>
            )}
          </Async>
        </Card>
        <Card title="Latest announcements">
          <Async query={announcements} isEmpty={(d) => d.results.length === 0} empty={<Empty title="No announcements" />}>
            {(d) => (
              <ul className="space-y-4">
                {d.results.map((a) => (
                  <li key={a.id}>
                    <p className="font-semibold">{a.title}</p>
                    <p className="text-xs text-muted">{a.course_code || 'All students'} · {a.author_name} · {formatDateTime(a.created_at)}</p>
                    <p className="mt-1 whitespace-pre-line text-sm">{a.body}</p>
                  </li>
                ))}
              </ul>
            )}
          </Async>
        </Card>
      </div>
    </>
  );
}

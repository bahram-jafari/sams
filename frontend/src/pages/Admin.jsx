import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';

import { patch, post, put } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { Async, Badge, Button, Card, CheckField, ConfirmDialog, DataTable, Empty, FormError, Modal, PageHeader, Pager, SelectField, StatusBadge, TextArea, TextField } from '../components/ui';
import { useAction, useGet } from '../hooks/useApi';
import { useForm } from '../hooks/useForm';
import { formatDate, formatDateTime, formatPercent } from '../lib/format';
import { ROLE_LABEL } from '../lib/roles';
import { CourseForm } from './CourseDetail';

function UserForm({ user, onClose, onCreated }) {
  const editing = !!user;
  const form = useForm({
    email: user?.email || '', first_name: user?.first_name || '', last_name: user?.last_name || '', phone: user?.phone || '', role: user?.role || 'STUDENT',
    student_number: user?.student_number || '', program: user?.program || '', admission_year: user?.admission_year || new Date().getFullYear(),
    employee_number: user?.employee_number || '', department: user?.department || '',
  });
  const v = form.values;
  const save = useAction(() => {
    const common = { email: v.email, first_name: v.first_name, last_name: v.last_name, phone: v.phone };
    const extra = v.role === 'STUDENT' ? { student_number: v.student_number, program: v.program, admission_year: Number(v.admission_year) } : { employee_number: v.employee_number, department: v.department };
    return editing ? patch(`/users/${user.id}/`, { ...common, ...extra }) : post('/users/', { ...common, role: v.role, ...extra });
  }, { invalidate: [['users']], quiet: true, success: editing ? 'Account saved.' : undefined, onSuccess: (data) => { if (!editing) onCreated(data); onClose(); } });
  return (
    <Modal title={editing ? 'Edit account' : 'New account'} onClose={onClose} wide>
      <form className="space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); form.clearErrors(); save.mutate(undefined, { onError: (err) => form.applyError(err) }); }}>
        <FormError error={form.formError} />
        <div className="grid gap-4 sm:grid-cols-2">
          {!editing && <SelectField label="Role" options={[{ value: 'STUDENT', label: 'Student' }, { value: 'TEACHER', label: 'Teacher' }]} {...form.bind('role')} />}
          <TextField label="E-mail" type="email" {...form.bind('email')} />
          <TextField label="First name" {...form.bind('first_name')} /><TextField label="Last name" {...form.bind('last_name')} />
          <TextField label="Phone (optional)" {...form.bind('phone')} />
          {v.role === 'STUDENT' ? (<>
            <TextField label="Student number" maxLength={20} {...form.bind('student_number')} /><TextField label="Program" {...form.bind('program')} />
            <TextField label="Admission year" type="number" min="1950" max="2100" {...form.bind('admission_year')} />
          </>) : (<>
            <TextField label="Employee number" maxLength={20} {...form.bind('employee_number')} /><TextField label="Department" {...form.bind('department')} />
          </>)}
        </div>
        {!editing && <p className="text-sm text-muted">A temporary password is generated. The user must change it at first sign-in.</p>}
        <div className="flex justify-end gap-2"><Button variant="secondary" onClick={onClose}>Cancel</Button><Button type="submit" loading={save.isPending}>Save</Button></div>
      </form>
    </Modal>
  );
}

export function Users() {
  const { user: me } = useAuth();
  const [filters, setFilters] = useState({ search: '', role: '', is_active: '' });
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [form, setForm] = useState(null);
  const [created, setCreated] = useState(null);
  const [toggle, setToggle] = useState(null);
  useEffect(() => { const t = setTimeout(() => { setFilters((f) => ({ ...f, search })); setPage(1); }, 300); return () => clearTimeout(t); }, [search]);
  const query = useGet(['users', 'list'], '/users/', { search: filters.search || undefined, role: filters.role || undefined, is_active: filters.is_active || undefined, page });
  const change = useAction((u) => post(`/users/${u.id}/${u.is_active ? 'deactivate' : 'activate'}/`), { invalidate: [['users']], success: 'Account updated.', onSuccess: () => setToggle(null) });
  return (
    <>
      <PageHeader title="Users" subtitle="Create and manage student and teacher accounts." actions={<Button onClick={() => setForm({})}>New account</Button>} />
      <div className="mb-4 grid gap-4 sm:grid-cols-3">
        <TextField label="Search" placeholder="Name, e-mail or number" value={search} onChange={(e) => setSearch(e.target.value)} />
        <SelectField label="Role" value={filters.role} onChange={(e) => { setFilters({ ...filters, role: e.target.value }); setPage(1); }} placeholder="All roles" options={[{ value: 'STUDENT', label: 'Students' }, { value: 'TEACHER', label: 'Teachers' }, { value: 'ADMIN', label: 'Administrators' }]} />
        <SelectField label="Status" value={filters.is_active} onChange={(e) => { setFilters({ ...filters, is_active: e.target.value }); setPage(1); }} placeholder="Any status" options={[{ value: 'true', label: 'Active' }, { value: 'false', label: 'Deactivated' }]} />
      </div>
      <Async query={query} isEmpty={(d) => d.results.length === 0} empty={<Empty title="No accounts match" />}>
        {(d) => (
          <Card>
            <DataTable caption="User accounts" rows={d.results} columns={[
              { key: 'name', header: 'Name', render: (u) => `${u.first_name} ${u.last_name}` }, { key: 'email', header: 'E-mail' },
              { key: 'role', header: 'Role', render: (u) => ROLE_LABEL[u.role] }, { key: 'number', header: 'Number', render: (u) => u.student_number || u.employee_number || '–' },
              { key: 'is_active', header: 'Status', render: (u) => <StatusBadge status={u.is_active ? 'ACTIVE' : 'DROPPED'} label={u.is_active ? 'Active' : 'Deactivated'} /> },
              { key: 'act', header: '', render: (u) => u.role !== 'ADMIN' && (
                <span className="flex gap-1"><Button variant="ghost" onClick={() => setForm({ user: u })}>Edit</Button>
                  {u.id !== me.id && <Button variant="ghost" onClick={() => setToggle(u)}>{u.is_active ? 'Deactivate' : 'Reactivate'}</Button>}</span>) }]} />
            <Pager page={page} count={d.count} onPage={setPage} />
          </Card>
        )}
      </Async>
      {form && <UserForm user={form.user} onClose={() => setForm(null)} onCreated={setCreated} />}
      {created && (
        <Modal title="Account created" onClose={() => setCreated(null)}>
          <div className="space-y-3 text-sm">
            <p>Give these sign-in details to <strong>{created.first_name} {created.last_name}</strong>. The temporary password is shown only now.</p>
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 rounded-md bg-paper p-3"><dt className="text-muted">E-mail</dt><dd>{created.email}</dd><dt className="text-muted">Temporary password</dt><dd className="font-mono font-semibold">{created.temporary_password}</dd></dl>
            <div className="flex justify-end"><Button onClick={() => setCreated(null)}>Done</Button></div>
          </div>
        </Modal>
      )}
      {toggle && <ConfirmDialog title={toggle.is_active ? `Deactivate ${toggle.first_name} ${toggle.last_name}?` : `Reactivate ${toggle.first_name} ${toggle.last_name}?`} danger={toggle.is_active} confirmLabel={toggle.is_active ? 'Deactivate' : 'Reactivate'}
        busy={change.isPending} onCancel={() => setToggle(null)} onConfirm={() => change.mutate(toggle)}>
        {toggle.is_active ? 'They will be signed out and cannot sign in again until reactivated. Their data is kept.' : 'They will be able to sign in again.'}</ConfirmDialog>}
    </>
  );
}

export function AdminCourses() {
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const query = useGet(['courses', 'admin'], '/courses/', { search: search || undefined, status: status || undefined, page });
  return (
    <>
      <PageHeader title="Courses" subtitle="Create courses, assign instructors and enroll students." actions={<Button onClick={() => setCreating(true)}>New course</Button>} />
      <div className="mb-4 grid gap-4 sm:grid-cols-2">
        <TextField label="Search" placeholder="Code or title" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
        <SelectField label="Status" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} placeholder="Any status" options={['ACTIVE', 'ARCHIVED']} />
      </div>
      <Async query={query} isEmpty={(d) => d.results.length === 0} empty={<Empty title="No courses match" />}>
        {(d) => (
          <Card>
            <DataTable caption="Courses" rows={d.results} columns={[
              { key: 'code', header: 'Code', render: (c) => <Link className="font-semibold text-lapis-700 underline" to={`/courses/${c.id}`}>{c.code}</Link> },
              { key: 'title', header: 'Title' }, { key: 'term', header: 'Term' }, { key: 'instructor_name', header: 'Instructor', render: (c) => c.instructor_name || <Badge tone="warn">Not assigned</Badge> },
              { key: 'enrolled', header: 'Students', render: (c) => `${c.enrolled_count}${c.capacity ? ` / ${c.capacity}` : ''}` }, { key: 'status', header: 'Status', render: (c) => <StatusBadge status={c.status} /> }]} />
            <Pager page={page} count={d.count} onPage={setPage} />
          </Card>
        )}
      </Async>
      {creating && <CourseForm onClose={() => setCreating(false)} />}
    </>
  );
}

export function GradeBands() {
  const query = useGet(['grades', 'bands'], '/grade-bands/');
  const [rows, setRows] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => { if (query.data) setRows(query.data.map((b) => ({ letter: b.letter, min_percent: String(b.min_percent) }))); }, [query.data]);
  const save = useAction(() => put('/grade-bands/', { bands: rows }), { invalidate: [['grades']], success: 'Grade bands saved.', quiet: true, onSuccess: () => setError('') });
  const update = (i, k, v) => setRows((r) => r.map((x, j) => (j === i ? { ...x, [k]: v } : x)));
  return (
    <>
      <PageHeader title="Grade bands" subtitle="A letter applies from its minimum percentage up to the next higher band. One band must start at 0." />
      <Async query={query}>{() => rows && (
        <Card>
          <FormError error={error} />
          <div className="max-w-md space-y-3">
            {rows.map((r, i) => (
              <div key={i} className="grid items-end gap-2 grid-cols-[1fr_1fr_auto]">
                <TextField label={i === 0 ? 'Letter' : `Letter ${i + 1}`} maxLength={3} value={r.letter} onChange={(e) => update(i, 'letter', e.target.value)} />
                <TextField label="From %" type="number" min="0" max="100" step="0.01" value={r.min_percent} onChange={(e) => update(i, 'min_percent', e.target.value)} />
                <Button variant="ghost" aria-label={`Remove band ${r.letter}`} onClick={() => setRows((x) => x.filter((_, j) => j !== i))}>Remove</Button>
              </div>))}
          </div>
          <div className="mt-4 flex gap-2"><Button variant="secondary" onClick={() => setRows((r) => [...r, { letter: '', min_percent: '' }])}>Add band</Button>
            <Button loading={save.isPending} onClick={() => save.mutate(undefined, { onError: (e) => setError(e?.response?.data?.details?.bands?.join(' ') || e?.response?.data?.message || 'Could not save.') })}>Save bands</Button></div>
        </Card>)}
      </Async>
    </>
  );
}

export function ExamConflicts() {
  const [term, setTerm] = useState('');
  const [active, setActive] = useState('');
  const query = useGet(['exams', 'conflicts', active], '/exams/conflicts/', { term: active }, { enabled: !!active });
  return (
    <>
      <PageHeader title="Examination conflicts" subtitle="Room clashes and students with overlapping examinations in a term." />
      <form className="mb-4 flex max-w-md items-end gap-2" onSubmit={(e) => { e.preventDefault(); setActive(term.trim()); }}>
        <div className="flex-1"><TextField label="Term" placeholder="Fall 2026" value={term} onChange={(e) => setTerm(e.target.value)} /></div><Button type="submit" disabled={!term.trim()}>Check</Button>
      </form>
      {active && (
        <Async query={query} isEmpty={(d) => d.conflicts.length === 0} empty={<Empty title="No conflicts found" >Rooms and student timetables are clear for {active}.</Empty>}>
          {(d) => (
            <Card><DataTable caption="Conflicts" rows={d.conflicts} rowKey={(c) => `${c.type}-${c.exams.join('-')}`} columns={[
              { key: 'type', header: 'Type', render: (c) => <Badge tone="bad">{c.type === 'ROOM' ? 'Room' : 'Students'}</Badge> }, { key: 'date', header: 'Date', render: (c) => formatDate(c.date) },
              { key: 'courses', header: 'Courses', render: (c) => c.courses.join(' and ') },
              { key: 'detail', header: 'Detail', render: (c) => (c.type === 'ROOM' ? c.location : c.students.join(', ')) }]} /></Card>
          )}
        </Async>
      )}
    </>
  );
}

export function AuditLog() {
  const [page, setPage] = useState(1);
  const [action, setAction] = useState('');
  const query = useGet(['audit'], '/audit-log/', { page, action: action || undefined });
  return (
    <>
      <PageHeader title="Audit log" subtitle="Append-only record of sensitive changes." />
      <div className="mb-4 max-w-xs"><TextField label="Filter by action" placeholder="e.g. RELEASED_GRADE_CHANGED" value={action} onChange={(e) => { setAction(e.target.value.toUpperCase()); setPage(1); }} /></div>
      <Async query={query} isEmpty={(d) => d.results.length === 0} empty={<Empty title="No entries" />}>
        {(d) => (
          <Card><DataTable caption="Audit log" rows={d.results} columns={[
            { key: 'created_at', header: 'When', render: (e) => formatDateTime(e.created_at) }, { key: 'user_email', header: 'User' }, { key: 'action', header: 'Action' },
            { key: 'entity', header: 'Object', render: (e) => `${e.entity_type}${e.entity_id ? ` #${e.entity_id}` : ''}` },
            { key: 'change', header: 'Change', render: (e) => (e.old_value || e.new_value ? <span className="text-xs">{e.old_value ? `${e.old_value} → ` : ''}{e.new_value}</span> : '–') }, { key: 'reason', header: 'Reason' }]} />
            <Pager page={page} count={d.count} onPage={setPage} /></Card>
        )}
      </Async>
    </>
  );
}

export function Announcements() {
  const { user } = useAuth();
  const isAdmin = user.role === 'ADMIN';
  const courses = useGet(['courses', 'for-announcements'], isAdmin ? '/courses/' : '/me/courses/', { page_size: 100, status: 'ACTIVE' });
  const list = useGet(['announcements', 'all'], '/announcements/', { page_size: 20 });
  const form = useForm({ title: '', body: '' });
  const [selected, setSelected] = useState([]);
  const create = useAction(() => post('/announcements/', { course_ids: selected, ...form.values }), { invalidate: [['announcements'], ['notifications']], quiet: true, success: 'Announcement posted. Students are being notified.', onSuccess: () => { form.reset({ title: '', body: '' }); setSelected([]); } });
  const toggle = (id) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));
  return (
    <>
      <PageHeader title="Announcements" subtitle={isAdmin ? 'Post to chosen courses, or to all students when no course is chosen.' : 'Post to students of your courses.'} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="New announcement">
          <form className="space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); form.clearErrors(); create.mutate(undefined, { onError: (err) => form.applyError(err) }); }}>
            <FormError error={form.formError || form.errors.course_ids} />
            <TextField label="Title" maxLength={150} {...form.bind('title')} />
            <TextArea label="Message" maxLength={5000} {...form.bind('body')} />
            <fieldset><legend className="mb-1 text-sm font-medium">{isAdmin ? 'Courses (none = all students)' : 'Courses'}</legend>
              <div className="max-h-40 overflow-y-auto rounded-md border border-line px-3">
                {(courses.data?.results || []).map((c) => <CheckField key={c.id} label={`${c.code} · ${c.title}`} checked={selected.includes(c.id)} onChange={() => toggle(c.id)} />)}
              </div></fieldset>
            <Button type="submit" loading={create.isPending}>Post announcement</Button>
          </form>
        </Card>
        <Card title="Recent announcements">
          <Async query={list} isEmpty={(d) => d.results.length === 0} empty={<Empty title="Nothing posted yet" />}>
            {(d) => <ul className="space-y-4">{d.results.map((a) => <li key={a.id}><p className="font-semibold">{a.title}</p><p className="text-xs text-muted">{a.course_code || 'All students'} · {a.author_name} · {formatDateTime(a.created_at)}</p><p className="mt-1 whitespace-pre-line text-sm">{a.body}</p></li>)}</ul>}
          </Async>
        </Card>
      </div>
    </>
  );
}

import { useState } from 'react';
import { useParams } from 'react-router-dom';

import { del, patch, post, put } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { Async, Badge, Button, Card, ConfirmDialog, DataTable, Empty, FormError, Modal, PageHeader, Pager, SelectField, StatusBadge, Tabs, TextArea, TextField } from '../components/ui';
import { useAction, useGet } from '../hooks/useApi';
import { useForm } from '../hooks/useForm';
import { formatDateTime, formatPercent, formatTime, weekdayName } from '../lib/format';
import { AssignmentsTab } from './Assignments';
import { AttendanceSheet, AttendanceSummary } from './Attendance';
import { ExamsTab } from './Exams';
import { GradesManage } from './Grades';

/** Create or edit a course (administrator). */
export function CourseForm({ course, onClose }) {
  const form = useForm({
    code: course?.code || '', title: course?.title || '', description: course?.description || '', credit_hours: course?.credit_hours ?? 3,
    term: course?.term || '', capacity: course?.capacity ?? '', low_attendance_threshold: course?.low_attendance_threshold ?? '75',
  });
  const save = useAction(() => {
    const v = { ...form.values, capacity: form.values.capacity === '' ? null : Number(form.values.capacity) };
    return course ? patch(`/courses/${course.id}/`, v) : post('/courses/', v);
  }, { invalidate: [['courses'], ['course']], success: course ? 'Course saved.' : 'Course created.', quiet: true, onSuccess: onClose });
  return (
    <Modal title={course ? 'Edit course' : 'New course'} onClose={onClose} wide>
      <form className="space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); form.clearErrors(); save.mutate(undefined, { onError: (err) => form.applyError(err) }); }}>
        <FormError error={form.formError} />
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Code" hint="3 to 20 letters and digits" maxLength={20} {...form.bind('code')} />
          <TextField label="Term" placeholder="Fall 2026" maxLength={30} {...form.bind('term')} />
          <div className="sm:col-span-2"><TextField label="Title" maxLength={150} {...form.bind('title')} /></div>
          <div className="sm:col-span-2"><TextArea label="Description" maxLength={2000} {...form.bind('description')} /></div>
          <TextField label="Credit hours" type="number" min="1" max="10" {...form.bind('credit_hours')} />
          <TextField label="Capacity (optional)" type="number" min="1" {...form.bind('capacity')} />
          <TextField label="Low-attendance threshold %" type="number" min="0" max="100" step="0.01" {...form.bind('low_attendance_threshold')} />
        </div>
        <div className="flex justify-end gap-2"><Button variant="secondary" onClick={onClose}>Cancel</Button><Button type="submit" loading={save.isPending}>Save</Button></div>
      </form>
    </Modal>
  );
}

function ScheduleEditor({ course, onClose }) {
  const [rows, setRows] = useState(course.slots.length ? course.slots.map((s) => ({ ...s, start_time: formatTime(s.start_time), end_time: formatTime(s.end_time) })) : [{ weekday: 1, start_time: '09:00', end_time: '10:30', room: '' }]);
  const [error, setError] = useState('');
  const save = useAction(() => put(`/courses/${course.id}/slots/`, { slots: rows.map(({ weekday, start_time, end_time, room }) => ({ weekday: Number(weekday), start_time, end_time, room })) }),
    { invalidate: [['course'], ['courses']], success: 'Schedule saved.', quiet: true, onSuccess: onClose });
  const update = (i, k, v) => setRows((r) => r.map((x, j) => (j === i ? { ...x, [k]: v } : x)));
  return (
    <Modal title="Weekly schedule" onClose={onClose} wide>
      <FormError error={error} />
      <div className="space-y-3">
        {rows.map((r, i) => (
          <div key={i} className="grid items-end gap-2 sm:grid-cols-[1.4fr_1fr_1fr_1.4fr_auto]">
            <SelectField label="Day" value={r.weekday} onChange={(e) => update(i, 'weekday', e.target.value)} options={[1, 2, 3, 4, 5, 6, 7].map((n) => ({ value: n, label: weekdayName(n) }))} />
            <TextField label="Start" type="time" value={r.start_time} onChange={(e) => update(i, 'start_time', e.target.value)} />
            <TextField label="End" type="time" value={r.end_time} onChange={(e) => update(i, 'end_time', e.target.value)} />
            <TextField label="Room" value={r.room} onChange={(e) => update(i, 'room', e.target.value)} />
            <Button variant="ghost" aria-label={`Remove slot ${i + 1}`} onClick={() => setRows((x) => x.filter((_, j) => j !== i))}>Remove</Button>
          </div>
        ))}
      </div>
      <div className="mt-4 flex justify-between">
        <Button variant="secondary" onClick={() => setRows((r) => [...r, { weekday: 1, start_time: '09:00', end_time: '10:30', room: '' }])}>Add slot</Button>
        <span className="flex gap-2"><Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button loading={save.isPending} onClick={() => save.mutate(undefined, { onError: (e) => setError(e?.response?.data?.details?.slots?.join(' ') || e?.response?.data?.message || 'Could not save.') })}>Save schedule</Button></span>
      </div>
    </Modal>
  );
}

function Overview({ course, isAdmin }) {
  const [modal, setModal] = useState(null);
  const teachers = useGet(['users', 'teachers'], '/users/', { role: 'TEACHER', is_active: 'true', page_size: 100 }, { enabled: isAdmin });
  const [teacherId, setTeacherId] = useState('');
  const invalidate = [['course'], ['courses']];
  const assign = useAction(() => put(`/courses/${course.id}/instructor/`, { teacher_id: Number(teacherId) }), { invalidate, success: 'Instructor assigned.' });
  const archive = useAction(() => post(`/courses/${course.id}/archive/`), { invalidate, success: 'Course archived.', onSuccess: () => setModal(null) });
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card title="About this course" action={isAdmin && course.status === 'ACTIVE' && <Button variant="secondary" onClick={() => setModal('edit')}>Edit</Button>}>
        <p className="whitespace-pre-line text-sm">{course.description || 'No description yet.'}</p>
        <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-6 gap-y-1 text-sm">
          <dt className="text-muted">Term</dt><dd>{course.term}</dd><dt className="text-muted">Credits</dt><dd>{course.credit_hours}</dd>
          <dt className="text-muted">Instructor</dt><dd>{course.instructor_name || 'Not assigned'}</dd><dt className="text-muted">Students</dt><dd>{course.enrolled_count}{course.capacity ? ` of ${course.capacity}` : ''}</dd>
          <dt className="text-muted">Attendance minimum</dt><dd>{formatPercent(course.low_attendance_threshold)}</dd>
        </dl>
        {isAdmin && course.status === 'ACTIVE' && (
          <div className="mt-6 space-y-3 border-t border-line pt-4">
            <div className="grid items-end gap-2 sm:grid-cols-[1fr_auto]">
              <SelectField label="Instructor" value={teacherId} onChange={(e) => setTeacherId(e.target.value)} placeholder="Choose a teacher"
                options={(teachers.data?.results || []).map((t) => ({ value: t.id, label: `${t.first_name} ${t.last_name} (${t.employee_number})` }))} />
              <Button loading={assign.isPending} disabled={!teacherId} onClick={() => assign.mutate()}>Assign</Button>
            </div>
            <Button variant="danger" onClick={() => setModal('archive')}>Archive course</Button>
          </div>
        )}
      </Card>
      <Card title="Weekly schedule" action={isAdmin && course.status === 'ACTIVE' && <Button variant="secondary" onClick={() => setModal('schedule')}>Edit schedule</Button>}>
        {course.slots.length === 0 ? <Empty title="No schedule yet" /> : (
          <DataTable caption="Weekly schedule" rows={course.slots} columns={[
            { key: 'weekday', header: 'Day', render: (s) => weekdayName(s.weekday) }, { key: 'time', header: 'Time', render: (s) => `${formatTime(s.start_time)} – ${formatTime(s.end_time)}` }, { key: 'room', header: 'Room' }]} />
        )}
      </Card>
      {modal === 'edit' && <CourseForm course={course} onClose={() => setModal(null)} />}
      {modal === 'schedule' && <ScheduleEditor course={course} onClose={() => setModal(null)} />}
      {modal === 'archive' && <ConfirmDialog title="Archive this course?" danger confirmLabel="Archive course" busy={archive.isPending} onCancel={() => setModal(null)} onConfirm={() => archive.mutate()}>
        The course becomes read-only for everyone and all active enrollments are marked completed. This cannot be undone.</ConfirmDialog>}
    </div>
  );
}

function Roster({ course, isAdmin }) {
  const [page, setPage] = useState(1);
  const [numbers, setNumbers] = useState('');
  const [results, setResults] = useState(null);
  const [dropping, setDropping] = useState(null);
  const query = useGet(['course', 'roster', course.id], `/courses/${course.id}/enrollments/`, { page });
  const invalidate = [['course'], ['courses']];
  const enroll = useAction(() => post(`/courses/${course.id}/enrollments/bulk/`, { student_numbers: numbers.split(/[\s,;]+/).filter(Boolean) }),
    { invalidate, onSuccess: (d) => { setResults(d.results); setNumbers(''); } });
  const drop = useAction((id) => del(`/enrollments/${id}/`), { invalidate, success: 'Student dropped. Their history is kept.', onSuccess: () => setDropping(null) });
  return (
    <div className="space-y-6">
      {isAdmin && course.status === 'ACTIVE' && (
        <Card title="Enroll students">
          <TextArea label="Student numbers" hint="One per line, or separated by commas." rows={3} value={numbers} onChange={(e) => setNumbers(e.target.value)} />
          <Button className="mt-3" loading={enroll.isPending} disabled={!numbers.trim()} onClick={() => enroll.mutate()}>Enroll</Button>
          {results && (
            <ul className="mt-4 space-y-1 text-sm" aria-label="Enrollment results">
              {results.map((r) => <li key={r.student_number}>{r.student_number}: <Badge tone={r.result === 'ENROLLED' ? 'ok' : 'bad'}>{r.result.replace('_', ' ').toLowerCase()}</Badge></li>)}
            </ul>
          )}
        </Card>
      )}
      <Card title="Enrolled students">
        <Async query={query} isEmpty={(d) => d.results.length === 0} empty={<Empty title="No students enrolled" />}>
          {(d) => (
            <>
              <DataTable caption="Roster" rows={d.results} columns={[
                { key: 'student_number', header: 'Number' }, { key: 'student_name', header: 'Name' }, { key: 'email', header: 'E-mail' },
                { key: 'enrolled_at', header: 'Enrolled', render: (r) => formatDateTime(r.enrolled_at) },
                ...(isAdmin ? [{ key: 'act', header: '', render: (r) => <Button variant="ghost" onClick={() => setDropping(r)}>Drop</Button> }] : [])]} />
              <Pager page={page} count={d.count} onPage={setPage} />
            </>
          )}
        </Async>
      </Card>
      {dropping && <ConfirmDialog title={`Drop ${dropping.student_name}?`} danger confirmLabel="Drop student" busy={drop.isPending} onCancel={() => setDropping(null)} onConfirm={() => drop.mutate(dropping.id)}>
        The student loses access to new work in this course. Attendance and grades already recorded are kept.</ConfirmDialog>}
    </div>
  );
}

function CourseAnnouncements({ course }) {
  const form = useForm({ title: '', body: '' });
  const list = useGet(['announcements', course.id], '/announcements/', { course: course.id });
  const create = useAction(() => post('/announcements/', { course_ids: [course.id], ...form.values }), { invalidate: [['announcements'], ['notifications']], success: 'Announcement posted to the course.', quiet: true, onSuccess: () => form.reset({ title: '', body: '' }) });
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card title="New announcement">
        <form className="space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); form.clearErrors(); create.mutate(undefined, { onError: (err) => form.applyError(err) }); }}>
          <FormError error={form.formError} /><TextField label="Title" maxLength={150} {...form.bind('title')} /><TextArea label="Message" maxLength={5000} {...form.bind('body')} />
          <Button type="submit" loading={create.isPending}>Post and notify students</Button>
        </form>
      </Card>
      <Card title="Posted">
        <Async query={list} isEmpty={(d) => d.results.length === 0} empty={<Empty title="Nothing posted yet" />}>
          {(d) => <ul className="space-y-4">{d.results.map((a) => <li key={a.id}><p className="font-semibold">{a.title}</p><p className="text-xs text-muted">{formatDateTime(a.created_at)}</p><p className="mt-1 whitespace-pre-line text-sm">{a.body}</p></li>)}</ul>}
        </Async>
      </Card>
    </div>
  );
}

function StudentCoursePanel({ course }) {
  const att = useGet(['me', 'attendance', course.id], '/me/attendance/', { course: course.id });
  const grades = useGet(['me', 'grades', course.id], '/me/grades/', { course: course.id });
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card title="My attendance"><Async query={att} isEmpty={(d) => d.courses.length === 0}>{(d) => { const c = d.courses[0]; return (
        <div className="space-y-2 text-sm"><p className="text-2xl font-semibold">{formatPercent(c.percentage)} {c.low && <StatusBadge status="LOW" label="Low attendance" />}</p>
          <p className="text-muted">Present {c.present} · Late {c.late} · Absent {c.absent} · Excused {c.excused}</p></div>); }}</Async></Card>
      <Card title="My grade"><Async query={grades} isEmpty={(d) => d.courses.length === 0}>{(d) => { const c = d.courses[0]; return (
        <div className="space-y-2 text-sm"><p className="text-2xl font-semibold">{formatPercent(c.course_percentage)} {c.letter} {c.course_percentage !== null && c.provisional && <StatusBadge status="PROVISIONAL" />}</p>
          <p className="text-muted">{c.components.length} released component(s).</p></div>); }}</Async></Card>
    </div>
  );
}

export default function CourseDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const [tab, setTab] = useState('overview');
  const query = useGet(['course', 'detail', id], `/courses/${id}/`);
  const isAdmin = user.role === 'ADMIN';
  const isTeacher = user.role === 'TEACHER';
  const manage = isAdmin || isTeacher;
  return (
    <Async query={query}>
      {(course) => {
        const canWrite = course.status === 'ACTIVE';
        const tabs = [{ id: 'overview', label: 'Overview' }, ...(manage ? [{ id: 'roster', label: 'Students' }] : []), { id: 'assignments', label: 'Assignments' }, { id: 'exams', label: 'Examinations' },
          ...(manage ? [{ id: 'attendance', label: 'Attendance' }, { id: 'grades', label: 'Grades' }] : [{ id: 'mine', label: 'My attendance and grade' }]), ...(isTeacher ? [{ id: 'announcements', label: 'Announcements' }] : [])];
        return (
          <>
            <PageHeader title={`${course.code} · ${course.title}`} subtitle={`${course.term} · ${course.instructor_name || 'No instructor yet'}`}
              actions={<StatusBadge status={user.role === 'STUDENT' && course.my_enrollment_status ? course.my_enrollment_status : course.status} />} />
            {!canWrite && <p className="mb-4 rounded-md bg-saffron-50 p-3 text-sm text-saffron-800" role="status">This course is archived and read-only.</p>}
            <Tabs tabs={tabs} value={tab} onChange={setTab} />
            {tab === 'overview' && <Overview course={course} isAdmin={isAdmin} />}
            {tab === 'roster' && <Roster course={course} isAdmin={isAdmin} />}
            {tab === 'assignments' && <AssignmentsTab courseId={course.id} canManage={isTeacher && canWrite} />}
            {tab === 'exams' && <ExamsTab courseId={course.id} canManage={manage && canWrite} />}
            {tab === 'attendance' && <div className="space-y-6">{canWrite && <AttendanceSheet courseId={course.id} />}<AttendanceSummary courseId={course.id} courseCode={course.code} /></div>}
            {tab === 'grades' && <GradesManage courseId={course.id} courseCode={course.code} />}
            {tab === 'mine' && <StudentCoursePanel course={course} />}
            {tab === 'announcements' && <CourseAnnouncements course={course} />}
          </>
        );
      }}
    </Async>
  );
}

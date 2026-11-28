import { lazy, Suspense } from 'react';
import { Link } from 'react-router-dom';

import { useAuth } from '../auth/AuthContext';
import { Async, Badge, Card, DataTable, Empty, Loading, PageHeader, Stat, StatusBadge } from '../components/ui';
import { useGet } from '../hooks/useApi';
import { formatDate, formatDateTime, formatPercent, formatTime } from '../lib/format';

const Charts = {
  Percent: lazy(() => import('../components/charts').then((m) => ({ default: m.CoursePercentChart }))),
  Attendance: lazy(() => import('../components/charts').then((m) => ({ default: m.AttendanceChart }))),
  Completion: lazy(() => import('../components/charts').then((m) => ({ default: m.CompletionChart }))),
};

/** "Coming up": examinations and open deadlines in date order, so the next thing to do is always on top. */
function ComingUp({ exams, assignments }) {
  const items = [
    ...exams.map((e) => ({ key: `e${e.exam_id}`, when: new Date(`${e.date}T${e.start}:00`), label: `${e.course_code} · ${e.title}`, detail: `${formatDate(e.date)} ${e.start} – ${e.end}, ${e.location}`, kind: 'Exam', to: '/exams' })),
    ...assignments.map((a) => ({ key: `a${a.id}`, when: new Date(a.deadline), label: `${a.course_code} · ${a.title}`, detail: `Due ${formatDateTime(a.deadline)}`, kind: 'Due', to: `/assignments/${a.id}` })),
  ].sort((a, b) => a.when - b.when).slice(0, 8);
  if (!items.length) return <Empty title="Nothing due soon">Open deadlines and examinations will appear here.</Empty>;
  return (
    <ol className="divide-y divide-line">
      {items.map((i) => (
        <li key={i.key}>
          <Link to={i.to} className="flex items-center gap-3 py-3 hover:bg-lapis-50">
            <Badge tone={i.kind === 'Exam' ? 'teal' : 'blue'}>{i.kind}</Badge>
            <span className="min-w-0 flex-1"><span className="block truncate font-semibold">{i.label}</span><span className="block text-sm text-muted">{i.detail}</span></span>
          </Link>
        </li>
      ))}
    </ol>
  );
}

function StudentDashboard({ data }) {
  const open = useGet(['me', 'assignments', 'open'], '/me/assignments/', { status: 'NOT_SUBMITTED', page_size: 50 });
  const upcoming = (open.data?.results || []).filter((a) => !a.overdue || a.allow_late);
  return (
    <>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Enrolled courses" value={data.cards.enrolled_courses} />
        <Stat label="Open assignments" value={data.cards.open_assignments} />
        <Stat label="Examinations soon" value={data.cards.upcoming_exams} hint={`next ${data.upcoming_days} days`} />
        <Stat label="Average" value={formatPercent(data.cards.average_percentage)} hint="of courses with results" />
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <Card title="Coming up"><ComingUp exams={data.upcoming_exams} assignments={upcoming} /></Card>
        <Card title="My courses">
          <DataTable caption="My courses" rows={data.courses} rowKey={(c) => c.course_id} columns={[
            { key: 'code', header: 'Course', render: (c) => <Link className="font-semibold text-lapis-700 underline" to={`/courses/${c.course_id}`}>{c.code}</Link> },
            { key: 'title', header: 'Title' },
            { key: 'att', header: 'Attendance', render: (c) => <span className="flex items-center gap-2">{formatPercent(c.attendance_percentage)}{c.attendance_low && <StatusBadge status="LOW" label="Low attendance" />}</span> },
            { key: 'pct', header: 'Total', render: (c) => <span className="flex items-center gap-2">{formatPercent(c.course_percentage)} {c.letter && <strong>{c.letter}</strong>}{c.course_percentage !== null && c.provisional && <StatusBadge status="PROVISIONAL" />}</span> },
            { key: 'asg', header: 'Assignments', render: (c) => `${c.assignments_submitted}/${c.assignments_total}${c.assignments_overdue ? ` · ${c.assignments_overdue} overdue` : ''}` },
          ]} />
        </Card>
      </div>
      {data.courses.length > 0 && (
        <Suspense fallback={<Loading label="Loading charts" />}>
          <div className="mt-6 grid gap-6 xl:grid-cols-3">
            <Charts.Percent courses={data.courses} /><Charts.Attendance courses={data.courses} /><Charts.Completion courses={data.courses} />
          </div>
        </Suspense>
      )}
    </>
  );
}

function TeacherDashboard({ data }) {
  return (
    <>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        <Stat label="Active courses" value={data.courses.length} />
        <Stat label="Submissions to mark" value={data.awaiting_marking} />
        <Stat label="Courses with low attendance" value={data.low_attendance.length} />
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="My courses">
          {data.courses.length === 0 ? <Empty title="No courses assigned yet" /> : (
            <ul className="divide-y divide-line">{data.courses.map((c) => <li key={c.course_id}><Link to={`/courses/${c.course_id}`} className="flex justify-between py-3 hover:bg-lapis-50"><span className="font-semibold">{c.code} · {c.title}</span><span className="text-sm text-muted">{c.term}</span></Link></li>)}</ul>
          )}
        </Card>
        <Card title="Needs attention">
          {data.low_attendance.length === 0 ? <Empty title="No low-attendance students" /> : data.low_attendance.map((c) => (
            <div key={c.course_id} className="mb-3"><p className="font-semibold">{c.code}</p><p className="text-sm text-muted">{c.students.join(', ')}</p></div>
          ))}
        </Card>
        <Card title="Upcoming examinations" className="lg:col-span-2">
          {data.upcoming_exams.length === 0 ? <Empty title="No examinations in the next days" /> : (
            <DataTable caption="Upcoming examinations" rows={data.upcoming_exams} rowKey={(x) => x.exam_id} columns={[
              { key: 'course_code', header: 'Course' }, { key: 'title', header: 'Examination' },
              { key: 'date', header: 'Date', render: (x) => formatDate(x.date) }, { key: 'start', header: 'Start', render: (x) => formatTime(x.start) },
              { key: 'location', header: 'Location' }, { key: 'status', header: 'Status', render: (x) => <StatusBadge status={x.status} /> }]} />
          )}
        </Card>
      </div>
    </>
  );
}

function AdminDashboard({ data }) {
  return (
    <>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <Stat label="Students" value={data.active_users.STUDENT} /><Stat label="Teachers" value={data.active_users.TEACHER} />
        <Stat label="Administrators" value={data.active_users.ADMIN} /><Stat label="Active courses" value={data.active_courses} /><Stat label="Active enrollments" value={data.active_enrollments} />
      </div>
      <Card title="Recent activity" className="mt-6">
        {data.recent_events.length === 0 ? <Empty title="No activity yet" /> : (
          <DataTable caption="Recent audit events" rows={data.recent_events} columns={[
            { key: 'created_at', header: 'When', render: (e) => formatDateTime(e.created_at) }, { key: 'action', header: 'Action' },
            { key: 'entity', header: 'Object', render: (e) => `${e.entity_type}${e.entity_id ? ` #${e.entity_id}` : ''}` }, { key: 'user_email', header: 'User' }]} />
        )}
      </Card>
    </>
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const query = useGet(['me', 'dashboard'], '/me/dashboard/');
  return (
    <>
      <PageHeader title={`Hello, ${user.first_name}`} subtitle="Here is where things stand." />
      <Async query={query}>
        {(data) => (data.role === 'STUDENT' ? <StudentDashboard data={data} /> : data.role === 'TEACHER' ? <TeacherDashboard data={data} /> : <AdminDashboard data={data} />)}
      </Async>
    </>
  );
}

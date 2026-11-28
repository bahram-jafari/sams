import { useState } from 'react';

import { download, put, toApiError } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { Async, Button, Card, DataTable, Empty, FormError, PageHeader, StatusBadge, TextField, cx } from '../components/ui';
import { useAction, useGet } from '../hooks/useApi';
import { formatDate, formatPercent } from '../lib/format';

const STATUSES = [['PRESENT', 'Present'], ['LATE', 'Late'], ['ABSENT', 'Absent'], ['EXCUSED', 'Excused']];
const todayString = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };

export function StudentAttendance() {
  const query = useGet(['me', 'attendance'], '/me/attendance/');
  return (
    <>
      <PageHeader title="Attendance" subtitle="Excused sessions do not count against you. Late counts as attended." />
      <Async query={query} isEmpty={(d) => d.courses.length === 0} empty={<Empty title="No attendance yet">Your courses and sessions appear here once attendance is recorded.</Empty>}>
        {(d) => (
          <div className="space-y-6">
            {d.courses.map((c) => (
              <Card key={c.course_id} title={`${c.course_code} · ${c.course_title}`}
                action={<span className="flex items-center gap-2 text-lg font-semibold">{formatPercent(c.percentage)}{c.low && <StatusBadge status="LOW" label="Low attendance" />}</span>}>
                <p className="mb-3 text-sm text-muted">Present {c.present} · Late {c.late} · Absent {c.absent} · Excused {c.excused} · Required minimum {formatPercent(c.threshold)}</p>
                {c.history.length === 0 ? <Empty title="No sessions recorded" /> : (
                  <DataTable caption={`${c.course_code} attendance history`} rows={c.history} rowKey={(h) => h.session_date} columns={[
                    { key: 'session_date', header: 'Date', render: (h) => formatDate(h.session_date) }, { key: 'status', header: 'Status', render: (h) => <StatusBadge status={h.status} /> }]} />
                )}
              </Card>
            ))}
          </div>
        )}
      </Async>
    </>
  );
}

export function AttendanceSheet({ courseId }) {
  const { user } = useAuth();
  const [date, setDate] = useState(todayString());
  const [local, setLocal] = useState({});
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const sheet = useGet(['attendance', 'sheet', courseId, date], `/courses/${courseId}/attendance/`, { date });
  const save = useAction((rows) => put(`/courses/${courseId}/attendance/`, {
    session_date: date, reason,
    entries: rows.map((r) => ({ student_id: r.student_id, status: local[r.student_id] || r.status, updated_at: r.updated_at })),
  }), { invalidate: [['attendance']], success: 'Attendance saved.', quiet: true, onSuccess: () => { setLocal({}); setError(''); } });
  return (
    <Card title="Record attendance">
      <div className="mb-4 flex flex-wrap items-end gap-4">
        <div className="w-48"><TextField label="Session date" type="date" max={todayString()} value={date} onChange={(e) => { setDate(e.target.value); setLocal({}); setError(''); }} /></div>
      </div>
      <FormError error={error} />
      <Async query={sheet} isEmpty={(d) => d.rows.length === 0} empty={<Empty title="No students on this date">Only students enrolled on the session date are listed.</Empty>}>
        {(d) => {
          const chosen = (r) => local[r.student_id] || r.status || '';
          const complete = d.rows.every((r) => chosen(r));
          return (
            <>
              <div className="mb-3 flex flex-wrap gap-2">
                <Button variant="secondary" onClick={() => setLocal(Object.fromEntries(d.rows.map((r) => [r.student_id, 'PRESENT'])))}>Mark all present</Button>
              </div>
              <div className="overflow-x-auto">
                <table>
                  <caption className="sr-only">Attendance for {date}</caption>
                  <thead><tr><th scope="col">Student</th>{STATUSES.map(([, label]) => <th key={label} scope="col">{label}</th>)}</tr></thead>
                  <tbody>
                    {d.rows.map((r) => (
                      <tr key={r.student_id}>
                        <th scope="row" className="whitespace-nowrap bg-white font-medium text-ink">{r.student_name}<span className="block text-xs font-normal text-muted">{r.student_number}</span></th>
                        {STATUSES.map(([value, label]) => (
                          <td key={value}>
                            <label className="flex min-h-[2.75rem] cursor-pointer items-center"><input type="radio" className="h-5 w-5" name={`att-${r.student_id}`} value={value} checked={chosen(r) === value}
                              onChange={() => setLocal((l) => ({ ...l, [r.student_id]: value }))} aria-label={`${label}: ${r.student_name}`} /></label>
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="mt-4 grid items-end gap-4 sm:grid-cols-[1fr_auto]">
                <TextField label={user.role === 'ADMIN' ? 'Reason (required for sessions older than 7 days)' : 'Reason for change (optional)'} value={reason} onChange={(e) => setReason(e.target.value)} />
                <Button loading={save.isPending} disabled={!complete} onClick={() => save.mutate(d.rows, { onError: (err) => setError(toApiError(err).message) })}>Save attendance</Button>
              </div>
              {!complete && <p className="mt-2 text-sm text-muted">Choose a status for every student, or use "Mark all present".</p>}
            </>
          );
        }}
      </Async>
    </Card>
  );
}

export function AttendanceSummary({ courseId, courseCode }) {
  const [lowOnly, setLowOnly] = useState(false);
  const query = useGet(['attendance', 'summary', courseId, lowOnly], `/courses/${courseId}/attendance/summary/`, { low_only: lowOnly ? 'true' : undefined });
  return (
    <Card title="Course summary" action={<span className="flex gap-2"><Button variant="secondary" onClick={() => setLowOnly((v) => !v)} aria-pressed={lowOnly}>{lowOnly ? 'Show everyone' : 'Only low attendance'}</Button>
      <Button variant="secondary" onClick={() => download(`/courses/${courseId}/attendance/summary/`, { export: 'csv' }, `attendance-${courseCode}.csv`)}>Export CSV</Button></span>}>
      <Async query={query} isEmpty={(d) => d.rows.length === 0} empty={<Empty title={lowOnly ? 'No student is below the threshold' : 'No students'} />}>
        {(d) => (
          <DataTable caption="Attendance summary" rows={d.rows} rowKey={(r) => r.student_id} columns={[
            { key: 'student_number', header: 'Number' }, { key: 'student_name', header: 'Student' },
            { key: 'present', header: 'Present' }, { key: 'late', header: 'Late' }, { key: 'absent', header: 'Absent' }, { key: 'excused', header: 'Excused' },
            { key: 'percentage', header: 'Attendance', render: (r) => <span className={cx('flex items-center gap-2', r.low && 'font-semibold')}>{formatPercent(r.percentage)}{r.low && <StatusBadge status="LOW" label="Low" />}</span> }]} />
        )}
      </Async>
    </Card>
  );
}

import { useState } from 'react';
import { Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

import { Button } from './ui';

/** Every chart has a table with the same values (FR-DASH-011, NFR-ACC-004). */
export function ChartCard({ title, description, children, table }) {
  const [asTable, setAsTable] = useState(false);
  return (
    <section className="rounded-lg border border-line bg-white" aria-label={title}>
      <header className="flex items-center justify-between gap-2 border-b border-line px-4 py-3">
        <div><h3 className="text-base font-semibold">{title}</h3>{description && <p className="text-xs text-muted">{description}</p>}</div>
        <Button variant="ghost" className="!min-h-[2.75rem]" aria-pressed={asTable} onClick={() => setAsTable((v) => !v)}>{asTable ? 'View as chart' : 'View as table'}</Button>
      </header>
      <div className="p-4">{asTable ? table : <div role="img" aria-label={`${title} chart. Use the table view for exact values.`} className="h-64">{children}</div>}</div>
    </section>
  );
}

const num = (v) => (v === null || v === undefined ? null : Number(v));

export function CoursePercentChart({ courses }) {
  const data = courses.map((c) => ({ name: c.code, value: num(c.course_percentage) }));
  return (
    <ChartCard title="Course percentages" description="Released results; PROVISIONAL until final results are released"
      table={<table><thead><tr><th>Course</th><th>Percentage</th><th>Letter</th><th>Status</th></tr></thead><tbody>
        {courses.map((c) => <tr key={c.course_id}><td>{c.code}</td><td>{c.course_percentage ?? 'N/A'}</td><td>{c.letter || '–'}</td><td>{c.course_percentage === null ? 'No grades' : c.provisional ? 'Provisional' : 'Final'}</td></tr>)}</tbody></table>}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="name" /><YAxis domain={[0, 100]} /><Tooltip />
          <Bar dataKey="value" name="Percentage" fill="#1d4c8f" radius={[3, 3, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

export function AttendanceChart({ courses }) {
  const data = courses.map((c) => ({ name: c.code, value: num(c.attendance_percentage), low: c.attendance_low, threshold: num(c.attendance_threshold) }));
  const threshold = data[0]?.threshold ?? 75;
  return (
    <ChartCard title="Attendance" description={`Dashed line: required minimum (${threshold}%)`}
      table={<table><thead><tr><th>Course</th><th>Attendance</th><th>Required</th><th>Status</th></tr></thead><tbody>
        {courses.map((c) => <tr key={c.course_id}><td>{c.code}</td><td>{c.attendance_percentage ?? 'N/A'}</td><td>{c.attendance_threshold}</td><td>{c.attendance_low ? 'Low attendance' : 'OK'}</td></tr>)}</tbody></table>}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="name" /><YAxis domain={[0, 100]} /><Tooltip />
          <ReferenceLine y={threshold} stroke="#a3200f" strokeDasharray="5 4" />
          <Bar dataKey="value" name="Attendance %" radius={[3, 3, 0, 0]}>{data.map((d) => <Cell key={d.name} fill={d.low ? '#a3200f' : '#0b6b66'} />)}</Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

export function CompletionChart({ courses }) {
  const total = courses.reduce((s, c) => s + c.assignments_total, 0);
  const submitted = courses.reduce((s, c) => s + c.assignments_submitted, 0);
  const overdue = courses.reduce((s, c) => s + c.assignments_overdue, 0);
  const waiting = Math.max(total - submitted - overdue, 0);
  const slices = [{ name: 'Submitted', value: submitted, color: '#126338' }, { name: 'Open', value: waiting, color: '#2a5db0' }, { name: 'Overdue', value: overdue, color: '#a3200f' }];
  return (
    <ChartCard title="Assignment completion" description={`${submitted} of ${total} submitted`}
      table={<table><thead><tr><th>Course</th><th>Submitted</th><th>Total</th><th>Overdue</th></tr></thead><tbody>
        {courses.map((c) => <tr key={c.course_id}><td>{c.code}</td><td>{c.assignments_submitted}</td><td>{c.assignments_total}</td><td>{c.assignments_overdue}</td></tr>)}</tbody></table>}>
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie data={slices} dataKey="value" nameKey="name" innerRadius="55%" outerRadius="80%" paddingAngle={2}>{slices.map((s) => <Cell key={s.name} fill={s.color} />)}</Pie>
          <Tooltip /><Legend />
        </PieChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

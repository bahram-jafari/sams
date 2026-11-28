import { useState } from 'react';

import { download, post, put, toApiError } from '../api/client';
import { Async, Badge, Button, Card, ConfirmDialog, DataTable, Empty, FormError, Modal, PageHeader, StatusBadge, TextField } from '../components/ui';
import { useAction, useGet } from '../hooks/useApi';
import { useForm } from '../hooks/useForm';
import { formatMarks, formatPercent } from '../lib/format';

export function StudentGrades() {
  const query = useGet(['me', 'grades'], '/me/grades/');
  return (
    <>
      <PageHeader title="Grades" subtitle="Only grades your teachers have released are shown. A total marked provisional can still change." />
      <Async query={query} isEmpty={(d) => d.courses.length === 0} empty={<Empty title="No grades yet" />}>
        {(d) => (
          <div className="space-y-6">
            {d.courses.map((c) => (
              <Card key={c.course_id} title={`${c.course_code} · ${c.course_title}`}
                action={<span className="flex items-center gap-2 text-lg font-semibold">{formatPercent(c.course_percentage)}{c.letter && <span className="rounded-md bg-lapis-50 px-2 text-lapis-800">{c.letter}</span>}{c.course_percentage !== null && c.provisional && <StatusBadge status="PROVISIONAL" />}
                  {c.passed === true && <Badge tone="ok">Passed</Badge>}{c.passed === false && <Badge tone="bad">Not passed</Badge>}</span>}>
                {c.components.length === 0 ? <Empty title="Nothing released yet" /> : (
                  <DataTable caption={`${c.course_code} released grades`} rows={c.components} rowKey={(x) => `${x.type}-${x.title}`} columns={[
                    { key: 'type', header: 'Type', render: (x) => (x.type === 'EXAM' ? 'Examination' : 'Assignment') }, { key: 'title', header: 'Component' },
                    { key: 'marks', header: 'Marks', render: (x) => `${formatMarks(x.marks)} / ${formatMarks(x.max_marks)}` }, { key: 'percentage', header: 'Percentage', render: (x) => formatPercent(x.percentage) }]} />
                )}
              </Card>
            ))}
          </div>
        )}
      </Async>
    </>
  );
}

const WEIGHTS = [['assignment_weight', 'Assignments'], ['midterm_weight', 'Midterm'], ['final_weight', 'Final'], ['other_weight', 'Quizzes and other']];

function RuleForm({ courseId, rule }) {
  const form = useForm({
    assignment_weight: rule?.assignment ?? '30', midterm_weight: rule?.midterm ?? '20', final_weight: rule?.final ?? '50', other_weight: rule?.other ?? '0',
    pass_percentage: rule?.pass_percentage ?? '50', reason: '',
  });
  const total = WEIGHTS.reduce((s, [k]) => s + (parseFloat(form.values[k]) || 0), 0);
  const save = useAction(() => put(`/courses/${courseId}/grading-rule/`, form.values), { invalidate: [['grades']], success: 'Grading rule saved.', quiet: true });
  return (
    <Card title="Grading rule" action={<span className={Math.abs(total - 100) < 0.005 ? 'text-sm font-semibold text-ok-700' : 'text-sm font-semibold text-danger-700'}>Total {total}%</span>}>
      <form className="space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); form.clearErrors(); save.mutate(undefined, { onError: (err) => form.applyError(err) }); }}>
        <FormError error={form.formError || form.errors.weights} />
        <div className="grid gap-4 sm:grid-cols-5">
          {WEIGHTS.map(([k, label]) => <TextField key={k} label={`${label} %`} type="number" min="0" max="100" step="0.01" {...form.bind(k)} />)}
          <TextField label="Pass mark %" type="number" min="0" max="100" step="0.01" {...form.bind('pass_percentage')} />
        </div>
        <TextField label="Reason (administrators, after grades were released)" {...form.bind('reason')} />
        <Button type="submit" loading={save.isPending} disabled={Math.abs(total - 100) >= 0.005}>Save rule</Button>
      </form>
    </Card>
  );
}

function MarksModal({ matrix, component, onClose }) {
  const [values, setValues] = useState(() => Object.fromEntries(matrix.rows.map((r) => [r.student_id, r.grades[component.key] ? String(r.grades[component.key].marks) : ''])));
  const [reason, setReason] = useState('');
  const [errors, setErrors] = useState('');
  const save = useAction(() => put(`/exams/${component.id}/grades/`, {
    reason,
    rows: matrix.rows.filter((r) => values[r.student_id] !== '' && values[r.student_id] !== (r.grades[component.key] ? String(r.grades[component.key].marks) : undefined))
      .map((r) => ({ student_id: r.student_id, marks: values[r.student_id], updated_at: r.grades[component.key]?.updated_at })),
  }), { invalidate: [['grades']], success: 'Marks saved. Release them when you are ready.', quiet: true, onSuccess: onClose });
  return (
    <Modal title={`Marks · ${component.title}`} onClose={onClose} wide>
      <FormError error={errors} />
      <div className="max-h-[50vh] overflow-y-auto">
        <table><thead><tr><th scope="col">Student</th><th scope="col">Marks (max {formatMarks(component.max_marks)})</th></tr></thead>
          <tbody>{matrix.rows.map((r) => (
            <tr key={r.student_id}><th scope="row" className="bg-white font-medium text-ink">{r.student_name}</th>
              <td><input aria-label={`Marks for ${r.student_name}`} type="number" step="0.01" min="0" max={component.max_marks} value={values[r.student_id]}
                onChange={(e) => setValues((v) => ({ ...v, [r.student_id]: e.target.value }))} className="min-h-[2.75rem] w-32 rounded-md border border-line px-2" /></td></tr>))}</tbody></table>
      </div>
      <div className="mt-4 grid items-end gap-4 sm:grid-cols-[1fr_auto]">
        <TextField label="Reason for change" hint="Required only when you change marks that students can already see." value={reason} onChange={(e) => setReason(e.target.value)} />
        <Button loading={save.isPending} onClick={() => save.mutate(undefined, { onError: (err) => setErrors(toApiError(err).message) })}>Save marks</Button>
      </div>
    </Modal>
  );
}

export function GradesManage({ courseId, courseCode }) {
  const rule = useGet(['grades', 'rule', courseId], `/courses/${courseId}/grading-rule/`);
  const matrix = useGet(['grades', 'matrix', courseId], `/courses/${courseId}/grades/`);
  const [entering, setEntering] = useState(null);
  const [confirmFinal, setConfirmFinal] = useState(false);
  const [missing, setMissing] = useState(null);
  const release = useAction((c) => post(`/courses/${courseId}/grades/release/`, { scope: c.type === 'EXAM' ? 'exam' : 'assignment', id: c.id }),
    { invalidate: [['grades'], ['me']], success: (d) => `Released ${d.released} grade(s) to students.` });
  const final = useAction(() => post(`/courses/${courseId}/grades/release/`, { scope: 'final' }),
    { invalidate: [['grades'], ['me']], quiet: true, success: (d) => `Final results released for ${d.released_students} student(s).`, onSuccess: () => setConfirmFinal(false) });
  return (
    <div className="space-y-6">
      <Async query={rule}>{(r) => <RuleForm key={JSON.stringify(r)} courseId={courseId} rule={r} />}</Async>
      <Card title="Grade matrix" action={<span className="flex flex-wrap gap-2">
        <Button variant="secondary" onClick={() => download(`/courses/${courseId}/grades/`, { export: 'csv' }, `grades-${courseCode}.csv`)}>Export CSV</Button>
        <Button onClick={() => setConfirmFinal(true)}>Release final results</Button></span>}>
        <p className="mb-3 text-sm text-muted">Marks stay hidden from students until you release them. Assignment marks are entered on each assignment page.</p>
        <Async query={matrix} isEmpty={(d) => d.rows.length === 0} empty={<Empty title="No students enrolled" />}>
          {(m) => (
            <div className="overflow-x-auto">
              <table>
                <caption className="sr-only">Grades for {courseCode}</caption>
                <thead>
                  <tr><th scope="col">Student</th>
                    {m.components.map((c) => (
                      <th key={c.key} scope="col" className="min-w-[9rem]">
                        <span className="block">{c.title}</span><span className="block text-xs font-normal">max {formatMarks(c.max_marks)}</span>
                        <span className="mt-1 flex gap-1">{c.type === 'EXAM' && <Button variant="ghost" className="!min-h-[2.75rem] !px-2" onClick={() => setEntering(c)}>Enter marks</Button>}
                          <Button variant="ghost" className="!min-h-[2.75rem] !px-2" onClick={() => release.mutate(c)}>Release</Button></span>
                      </th>))}
                    <th scope="col">Total</th></tr>
                </thead>
                <tbody>
                  {m.rows.map((r) => (
                    <tr key={r.student_id}>
                      <th scope="row" className="whitespace-nowrap bg-white font-medium text-ink">{r.student_name}<span className="block text-xs font-normal text-muted">{r.student_number}</span></th>
                      {m.components.map((c) => { const g = r.grades[c.key]; return <td key={c.key}>{g ? <span>{formatMarks(g.marks)} {g.is_released ? <Badge tone="ok">Released</Badge> : <Badge>Hidden</Badge>}</span> : '–'}</td>; })}
                      <td className="whitespace-nowrap font-semibold">{formatPercent(r.percentage)} {r.letter} {r.results_released ? <Badge tone="ok">Final</Badge> : <StatusBadge status="PROVISIONAL" />}</td>
                    </tr>))}
                </tbody>
              </table>
              {entering && <MarksModal matrix={m} component={entering} onClose={() => setEntering(null)} />}
            </div>
          )}
        </Async>
      </Card>
      {confirmFinal && (
        <ConfirmDialog title="Release final results?" confirmLabel="Release final results" busy={final.isPending} onCancel={() => setConfirmFinal(false)}
          onConfirm={() => final.mutate(undefined, { onError: (err) => { const e = toApiError(err); setConfirmFinal(false); if (e.code === 'FINAL_INCOMPLETE') setMissing(e.details.missing); else setMissing([{ student_name: e.message, component: '' }]); } })}>
          Every student will see their course total and letter, and all marks become visible. Every due assignment and every published examination needs a mark for each student first (enter 0 for missing work).
        </ConfirmDialog>
      )}
      {missing && (
        <Modal title="Final results cannot be released yet" onClose={() => setMissing(null)}>
          <p className="mb-3 text-sm">These marks are missing:</p>
          <ul className="max-h-60 list-disc overflow-y-auto pl-5 text-sm">{missing.map((m, i) => <li key={i}>{m.student_name}{m.component ? ` — ${m.component.replace(':', ' #')}` : ''}</li>)}</ul>
        </Modal>
      )}
    </div>
  );
}

import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';

import { del, download, patch, post, toApiError } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { Async, Button, Card, CheckField, ConfirmDialog, DataTable, Empty, FileField, FormError, Modal, PageHeader, Pager, SelectField, StatusBadge, TextArea, TextField } from '../components/ui';
import { useAction, useGet } from '../hooks/useApi';
import { useForm } from '../hooks/useForm';
import { checkUpload, formatDateTime, formatMarks, humanSize, fromInputValue, toInputValue } from '../lib/format';

export function AssignmentStatus({ row }) {
  return (
    <span className="flex flex-wrap gap-1">
      <StatusBadge status={row.status} />
      {row.overdue && <StatusBadge status="OVERDUE" />}
    </span>
  );
}

export function StudentAssignments() {
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const query = useGet(['me', 'assignments', 'list'], '/me/assignments/', { status: status || undefined, page });
  return (
    <>
      <PageHeader title="Assignments" subtitle="Everything published in your courses, with your submission status." />
      <div className="mb-4 max-w-xs">
        <SelectField label="Show" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} placeholder="All assignments"
          options={[{ value: 'NOT_SUBMITTED', label: 'Not submitted' }, { value: 'OVERDUE', label: 'Overdue' }, { value: 'SUBMITTED', label: 'Submitted' }, { value: 'LATE', label: 'Submitted late' }, { value: 'GRADED', label: 'Marked' }]} />
      </div>
      <Async query={query} isEmpty={(d) => d.results.length === 0} empty={<Empty title="No assignments match">Published assignments of your courses appear here.</Empty>}>
        {(d) => (
          <Card>
            <DataTable caption="Assignments" rows={d.results} columns={[
              { key: 'course_code', header: 'Course' },
              { key: 'title', header: 'Assignment', render: (r) => <Link className="font-semibold text-lapis-700 underline" to={`/assignments/${r.id}`}>{r.title}</Link> },
              { key: 'deadline', header: 'Deadline', render: (r) => formatDateTime(r.deadline) },
              { key: 'status', header: 'Status', render: (r) => <AssignmentStatus row={r} /> },
              { key: 'marks', header: 'Marks', render: (r) => (r.marks === null ? '–' : `${formatMarks(r.marks)} / ${formatMarks(r.max_marks)}`) },
            ]} />
            <Pager page={page} count={d.count} onPage={setPage} />
          </Card>
        )}
      </Async>
    </>
  );
}

/** Create or edit an assignment (teacher). Sent as multipart so an attachment can be included. */
export function AssignmentForm({ courseId, assignment, onClose }) {
  const editing = !!assignment;
  const published = editing && assignment.status !== 'DRAFT';
  const form = useForm({
    title: assignment?.title || '', description: assignment?.description || '', deadline: toInputValue(assignment?.deadline),
    max_marks: assignment?.max_marks ? String(assignment.max_marks) : '100', allow_late: assignment?.allow_late || false,
  });
  const [file, setFile] = useState(null);
  const save = useAction(async () => {
    const v = form.values;
    const body = new FormData();
    body.append('title', v.title); body.append('description', v.description); body.append('deadline', fromInputValue(v.deadline) || '');
    if (!published) { body.append('max_marks', v.max_marks); body.append('allow_late', v.allow_late ? 'true' : 'false'); }
    if (file) body.append('attachment', file);
    return editing ? patch(`/assignments/${assignment.id}/`, body) : post(`/courses/${courseId}/assignments/`, body);
  }, { invalidate: [['assignments'], ['course']], success: editing ? 'Assignment saved.' : 'Draft created. Publish it when it is ready.', quiet: true, onSuccess: onClose });
  const submit = (e) => {
    e.preventDefault();
    form.clearErrors();
    const missing = {};
    if (!form.values.title.trim()) missing.title = 'Enter a title.';
    if (!form.values.description.trim()) missing.description = 'Enter a description.';
    if (!form.values.deadline) missing.deadline = 'Choose a deadline.';
    if (file) { const msg = checkUpload(file); if (msg) missing.attachment = msg; }
    if (Object.keys(missing).length) return form.setFieldErrors(missing);
    save.mutate(undefined, { onError: (err) => form.applyError(err) });
  };
  return (
    <Modal title={editing ? 'Edit assignment' : 'New assignment'} onClose={onClose} wide>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <FormError error={form.formError} />
        <TextField label="Title" maxLength={150} {...form.bind('title')} />
        <TextArea label="Description" maxLength={5000} {...form.bind('description')} />
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Deadline" type="datetime-local" hint={published ? 'A published deadline can only be extended.' : undefined} {...form.bind('deadline')} />
          <TextField label="Maximum marks" type="number" step="0.01" min="0.01" max="1000" disabled={published} {...form.bind('max_marks')} />
        </div>
        {!published && <CheckField label="Accept late submissions (marked as late)" {...form.bindCheck('allow_late')} />}
        <FileField label={assignment?.has_attachment ? 'Replace attachment (optional)' : 'Attachment (optional)'} onFile={setFile} error={form.errors.attachment} />
        <div className="flex justify-end gap-2"><Button variant="secondary" onClick={onClose}>Cancel</Button><Button type="submit" loading={save.isPending}>Save</Button></div>
      </form>
    </Modal>
  );
}

function SubmitBox({ assignment, myRow }) {
  const [file, setFile] = useState(null);
  const [error, setError] = useState('');
  const receipt = useGet(['assignments', 'receipt', assignment.id], `/assignments/${assignment.id}/submission/`, undefined, { retry: false });
  const upload = useAction(async () => {
    const body = new FormData(); body.append('file', file);
    return post(`/assignments/${assignment.id}/submission/`, body);
  }, { invalidate: [['assignments'], ['me']], success: 'Submission received.', quiet: true });
  const past = new Date(assignment.deadline) < new Date();
  const blocked = assignment.status === 'CLOSED' || (past && !assignment.allow_late);
  const sub = receipt.data;
  const graded = sub?.status === 'GRADED';
  const submit = () => {
    const msg = checkUpload(file);
    if (msg) return setError(msg);
    setError('');
    upload.mutate(undefined, { onSuccess: () => { setFile(null); receipt.refetch(); }, onError: (err) => setError(toApiError(err).message) });
  };
  return (
    <Card title="Your submission">
      {sub ? (
        <dl className="mb-4 grid grid-cols-[auto_1fr] gap-x-6 gap-y-1 text-sm" aria-label="Submission receipt">
          <dt className="text-muted">File</dt><dd className="font-medium">{sub.original_filename} ({humanSize(sub.file_size)})</dd>
          <dt className="text-muted">Received</dt><dd>{formatDateTime(sub.submitted_at)}</dd>
          <dt className="text-muted">Status</dt><dd><StatusBadge status={sub.status} /></dd>
          {sub.resubmission_count > 0 && (<><dt className="text-muted">Resubmitted</dt><dd>{sub.resubmission_count} time(s)</dd></>)}
        </dl>
      ) : <p className="mb-4 text-sm text-muted">You have not submitted anything yet.</p>}
      {myRow?.marks != null && <p className="mb-4 rounded-md bg-ok-50 p-3 text-sm text-ok-700">Marks: <strong>{formatMarks(myRow.marks)} / {formatMarks(assignment.max_marks)}</strong>{myRow.feedback ? <> — {myRow.feedback}</> : null}</p>}
      {graded ? <p className="text-sm text-muted">This submission has been marked and can no longer be replaced.</p>
        : blocked ? <p className="rounded-md bg-saffron-50 p-3 text-sm text-saffron-800" role="status">{assignment.status === 'CLOSED' ? 'This assignment is closed.' : 'The deadline has passed and late submissions are not accepted.'}</p>
          : (
            <div className="space-y-3">
              {past && <p className="rounded-md bg-saffron-50 p-3 text-sm text-saffron-800" role="status">The deadline has passed. Your submission will be marked as late.</p>}
              <FileField label={sub ? 'Replace your file' : 'Choose your file'} hint="PDF, DOC, DOCX, ZIP or TXT, up to 10 MB." error={error} onFile={(f) => { setFile(f); setError(''); }} />
              <Button loading={upload.isPending} disabled={!file} onClick={submit}>{sub ? 'Replace submission' : 'Submit'}</Button>
            </div>
          )}
    </Card>
  );
}

function Marking({ assignment, canMark }) {
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [marking, setMarking] = useState(null);
  const query = useGet(['assignments', 'submissions', assignment.id], `/assignments/${assignment.id}/submissions/`, { status: status || undefined, page });
  const release = useAction(() => post(`/courses/${assignment.course}/grades/release/`, { scope: 'assignment', id: assignment.id }),
    { invalidate: [['assignments']], success: (d) => `Released ${d.released} mark(s) to students.` });
  return (
    <Card title="Submissions" action={canMark && <Button variant="secondary" loading={release.isPending} onClick={() => release.mutate()}>Release marks to students</Button>}>
      <div className="mb-3 max-w-xs">
        <SelectField label="Show" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} placeholder="All students"
          options={[{ value: 'NOT_SUBMITTED', label: 'Not submitted' }, { value: 'SUBMITTED', label: 'Submitted' }, { value: 'LATE', label: 'Submitted late' }, { value: 'GRADED', label: 'Marked' }]} />
      </div>
      <Async query={query} isEmpty={(d) => d.results.length === 0} empty={<Empty title="No students match" />}>
        {(d) => (
          <>
            <DataTable caption="Submissions" rows={d.results} rowKey={(r) => r.student_id} columns={[
              { key: 'student_number', header: 'Number' }, { key: 'student_name', header: 'Student' },
              { key: 'status', header: 'Status', render: (r) => <AssignmentStatus row={r} /> },
              { key: 'submitted_at', header: 'Submitted', render: (r) => (r.submitted_at ? formatDateTime(r.submitted_at) : '–') },
              { key: 'marks', header: 'Marks', render: (r) => formatMarks(r.marks) },
              { key: 'act', header: '', render: (r) => r.submission_id && (
                <span className="flex gap-2">
                  <Button variant="ghost" onClick={() => download(`/submissions/${r.submission_id}/file/`, undefined, r.original_filename)}>Download</Button>
                  {canMark && <Button variant="ghost" onClick={() => setMarking(r)}>Mark</Button>}
                </span>) },
            ]} />
            <Pager page={page} count={d.count} onPage={setPage} />
          </>
        )}
      </Async>
      {marking && <MarkModal assignment={assignment} row={marking} onClose={() => setMarking(null)} />}
    </Card>
  );
}

function MarkModal({ assignment, row, onClose }) {
  const form = useForm({ marks: row.marks ? String(row.marks) : '', feedback: row.feedback || '', reason: '' });
  const save = useAction(() => patch(`/submissions/${row.submission_id}/mark/`, form.values),
    { invalidate: [['assignments'], ['me']], success: 'Marks saved. They stay hidden from the student until you release them.', quiet: true, onSuccess: onClose });
  return (
    <Modal title={`Mark ${row.student_name}`} onClose={onClose}>
      <form className="space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); form.clearErrors(); save.mutate(undefined, { onError: (err) => form.applyError(err) }); }}>
        <FormError error={form.formError} />
        <TextField label={`Marks (0 – ${formatMarks(assignment.max_marks)})`} type="number" step="0.01" min="0" max={assignment.max_marks} {...form.bind('marks')} />
        <TextArea label="Feedback (optional)" maxLength={2000} {...form.bind('feedback')} />
        <TextField label="Reason for change" hint="Required only when you change a mark that students can already see." {...form.bind('reason')} />
        <div className="flex justify-end gap-2"><Button variant="secondary" onClick={onClose}>Cancel</Button><Button type="submit" loading={save.isPending}>Save marks</Button></div>
      </form>
    </Modal>
  );
}

export function AssignmentPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const query = useGet(['assignments', 'detail', id], `/assignments/${id}/`);
  const mine = useGet(['me', 'assignments', 'row', id], '/me/assignments/', { page_size: 100 }, { enabled: user.role === 'STUDENT' });
  const [editing, setEditing] = useState(false);
  const [confirm, setConfirm] = useState(null);
  const invalidate = [['assignments'], ['course']];
  const publish = useAction(() => post(`/assignments/${id}/publish/`), { invalidate, success: 'Published. Students have been notified.' });
  const close = useAction(() => post(`/assignments/${id}/close/`), { invalidate, success: 'Assignment closed.', onSuccess: () => setConfirm(null) });
  const remove = useAction(() => del(`/assignments/${id}/`), { invalidate, success: 'Draft deleted.', onSuccess: () => navigate(-1) });
  return (
    <Async query={query}>
      {(a) => {
        const canManage = user.role === 'TEACHER';
        const myRow = (mine.data?.results || []).find((r) => String(r.id) === String(id));
        return (
          <>
            <PageHeader title={a.title} subtitle={`${a.course_code} · due ${formatDateTime(a.deadline)}`}
              actions={canManage && (
                <>
                  {a.status !== 'CLOSED' && <Button variant="secondary" onClick={() => setEditing(true)}>Edit</Button>}
                  {a.status === 'DRAFT' && <Button loading={publish.isPending} onClick={() => publish.mutate()}>Publish</Button>}
                  {a.status === 'DRAFT' && <Button variant="danger" onClick={() => setConfirm('delete')}>Delete draft</Button>}
                  {a.status === 'PUBLISHED' && <Button variant="secondary" onClick={() => setConfirm('close')}>Close</Button>}
                </>)} />
            <div className="grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
              <Card title="Details">
                <div className="mb-3 flex flex-wrap gap-2"><StatusBadge status={a.status} />{a.allow_late && <StatusBadge status="LATE" label="Late submissions accepted" />}</div>
                <p className="whitespace-pre-line text-sm">{a.description}</p>
                <p className="mt-4 text-sm text-muted">Maximum marks: <strong className="text-ink">{formatMarks(a.max_marks)}</strong></p>
                {a.has_attachment && <Button variant="secondary" className="mt-4" onClick={() => download(`/assignments/${id}/attachment/`, undefined, a.attachment_name)}>Download attachment{a.attachment_name ? ` (${a.attachment_name})` : ''}</Button>}
              </Card>
              {user.role === 'STUDENT' && <SubmitBox assignment={a} myRow={myRow} />}
            </div>
            {user.role !== 'STUDENT' && a.status !== 'DRAFT' && <div className="mt-6"><Marking assignment={a} canMark={canManage} /></div>}
            {editing && <AssignmentForm assignment={a} onClose={() => setEditing(false)} />}
            {confirm === 'close' && <ConfirmDialog title="Close this assignment?" confirmLabel="Close assignment" busy={close.isPending} onCancel={() => setConfirm(null)} onConfirm={() => close.mutate()}>Students will no longer be able to submit, even if late submissions were allowed. This cannot be undone.</ConfirmDialog>}
            {confirm === 'delete' && <ConfirmDialog title="Delete this draft?" danger confirmLabel="Delete draft" busy={remove.isPending} onCancel={() => setConfirm(null)} onConfirm={() => remove.mutate()}>The draft and its attachment will be removed permanently.</ConfirmDialog>}
          </>
        );
      }}
    </Async>
  );
}

/** Assignments tab inside a course. */
export function AssignmentsTab({ courseId, canManage }) {
  const [creating, setCreating] = useState(false);
  const query = useGet(['assignments', 'course', courseId], `/courses/${courseId}/assignments/`, { page_size: 100 });
  return (
    <>
      {canManage && <div className="mb-4"><Button onClick={() => setCreating(true)}>New assignment</Button></div>}
      <Async query={query} isEmpty={(d) => d.results.length === 0} empty={<Empty title="No assignments yet">{canManage ? 'Create a draft, then publish it to notify students.' : 'Published assignments appear here.'}</Empty>}>
        {(d) => (
          <DataTable caption="Course assignments" rows={d.results} columns={[
            { key: 'title', header: 'Assignment', render: (r) => <Link className="font-semibold text-lapis-700 underline" to={`/assignments/${r.id}`}>{r.title}</Link> },
            { key: 'deadline', header: 'Deadline', render: (r) => formatDateTime(r.deadline) },
            { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.status} /> },
            { key: 'max_marks', header: 'Max marks', render: (r) => formatMarks(r.max_marks) }]} />
        )}
      </Async>
      {creating && <AssignmentForm courseId={courseId} onClose={() => setCreating(false)} />}
    </>
  );
}

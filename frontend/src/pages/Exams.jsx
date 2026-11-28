import { useState } from 'react';

import { get, patch, post, toApiError } from '../api/client';
import { useToast } from '../components/Toast';
import { Async, Badge, Button, Card, CheckField, ConfirmDialog, DataTable, Empty, FormError, Modal, PageHeader, SelectField, StatusBadge, TextField } from '../components/ui';
import { useAction, useGet } from '../hooks/useApi';
import { useForm } from '../hooks/useForm';
import { formatDate, formatMarks, formatTime } from '../lib/format';

export function StudentExams() {
  const query = useGet(['me', 'exams'], '/me/exams/', { page_size: 100 });
  return (
    <>
      <PageHeader title="Examinations" subtitle="Your published examination schedule, earliest first." />
      <Async query={query} isEmpty={(d) => d.results.length === 0} empty={<Empty title="No examinations scheduled">Published examinations of your courses appear here.</Empty>}>
        {(d) => (
          <Card>
            <DataTable caption="Examination schedule" rows={d.results} columns={[
              { key: 'exam_date', header: 'Date', render: (x) => formatDate(x.exam_date) },
              { key: 'time', header: 'Time', render: (x) => `${formatTime(x.start_time)} – ${formatTime(x.end_time)}` },
              { key: 'course_code', header: 'Course' }, { key: 'title', header: 'Examination' }, { key: 'location', header: 'Location' },
              { key: 'status', header: 'Status', render: (x) => (x.status === 'CANCELLED' ? <StatusBadge status="CANCELLED" /> : <Badge tone="teal">{x.exam_type[0] + x.exam_type.slice(1).toLowerCase()}</Badge>) }]} />
          </Card>
        )}
      </Async>
    </>
  );
}

const TYPES = ['MIDTERM', 'FINAL', 'QUIZ', 'OTHER'];

function ExamForm({ courseId, exam, onClose }) {
  const editing = !!exam;
  const form = useForm({
    title: exam?.title || '', exam_type: exam?.exam_type || 'MIDTERM', exam_date: exam?.exam_date || '', start_time: exam ? formatTime(exam.start_time) : '09:00',
    end_time: exam ? formatTime(exam.end_time) : '11:00', location: exam?.location || '', max_marks: exam?.max_marks ? String(exam.max_marks) : '100',
  });
  const [conflicts, setConflicts] = useState(null);
  const save = useAction(() => (editing ? patch(`/exams/${exam.id}/`, form.values) : post(`/courses/${courseId}/exams/`, form.values)),
    { invalidate: [['exams']], success: editing ? 'Examination saved.' : 'Draft created. Publish it when the schedule is final.', quiet: true, onSuccess: onClose });
  const check = async () => {
    try { setConflicts((await get(`/exams/${exam.id}/student-conflicts/`)).students); }
    catch (err) { form.applyError(err); }
  };
  const v = form.values;
  const locked = editing && exam.status === 'PUBLISHED';
  return (
    <Modal title={editing ? 'Edit examination' : 'New examination'} onClose={onClose} wide>
      <form className="space-y-4" noValidate onSubmit={(e) => {
        e.preventDefault(); form.clearErrors();
        const missing = {};
        if (!v.title.trim()) missing.title = 'Enter a title.';
        if (!v.exam_date) missing.exam_date = 'Choose a date.';
        if (!v.location.trim()) missing.location = 'Enter a location.';
        if (v.start_time && v.end_time && v.end_time <= v.start_time) missing.end_time = 'The end time must be later than the start time.';
        if (Object.keys(missing).length) return form.setFieldErrors(missing);
        save.mutate(undefined, { onError: (err) => form.applyError(err) });
      }}>
        <FormError error={form.formError} />
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Title" maxLength={150} {...form.bind('title')} />
          <SelectField label="Type" options={TYPES} {...form.bind('exam_type')} />
          <TextField label="Date" type="date" {...form.bind('exam_date')} />
          <TextField label="Location" maxLength={100} {...form.bind('location')} />
          <TextField label="Start" type="time" {...form.bind('start_time')} />
          <TextField label="End" type="time" {...form.bind('end_time')} />
          <TextField label="Maximum marks" type="number" step="0.01" min="0.01" disabled={locked} {...form.bind('max_marks')} />
        </div>
        {editing && (
          <div className="rounded-md border border-line p-3 text-sm">
            <Button variant="secondary" onClick={check}>Check student conflicts</Button>
            {conflicts && (conflicts.length === 0 ? <p className="mt-2 text-ok-700">No student has an overlapping examination.</p>
              : <p className="mt-2 text-danger-700">{conflicts.length} student(s) have an overlapping examination: {conflicts.map((c) => c.name).join(', ')}.</p>)}
          </div>
        )}
        <div className="flex justify-end gap-2"><Button variant="secondary" onClick={onClose}>Cancel</Button><Button type="submit" loading={save.isPending}>Save</Button></div>
      </form>
    </Modal>
  );
}

export function ExamsTab({ courseId, canManage }) {
  const toast = useToast();
  const query = useGet(['exams', 'course', courseId], `/courses/${courseId}/exams/`, { page_size: 100 });
  const [form, setForm] = useState(null);                 // {exam?}
  const [conflict, setConflict] = useState(null);         // {exam, students}
  const [ack, setAck] = useState(false);
  const [cancelling, setCancelling] = useState(null);
  const invalidate = [['exams'], ['me']];
  const publish = useAction(({ id, acknowledge }) => post(`/exams/${id}/publish/`, { acknowledge_conflicts: acknowledge }),
    { invalidate, success: 'Published. Students have been notified.', quiet: true, onSuccess: () => setConflict(null) });
  const doPublish = (exam, acknowledge = false) => publish.mutate({ id: exam.id, acknowledge }, {
    onError: (err) => {
      const e = toApiError(err);
      if (e.code === 'STUDENT_CONFLICTS') { setAck(false); setConflict({ exam, students: e.details.students }); } else toast.error(e.message);
    },
  });
  const cancel = useAction((id) => post(`/exams/${id}/cancel/`), { invalidate, success: 'Examination cancelled.', onSuccess: () => setCancelling(null) });
  return (
    <>
      {canManage && <div className="mb-4"><Button onClick={() => setForm({})}>New examination</Button></div>}
      <Async query={query} isEmpty={(d) => d.results.length === 0} empty={<Empty title="No examinations yet">{canManage ? 'Create a draft, check conflicts, then publish.' : 'Published examinations appear here.'}</Empty>}>
        {(d) => (
          <DataTable caption="Course examinations" rows={d.results} columns={[
            { key: 'title', header: 'Examination' }, { key: 'exam_type', header: 'Type', render: (x) => x.exam_type[0] + x.exam_type.slice(1).toLowerCase() },
            { key: 'exam_date', header: 'Date', render: (x) => formatDate(x.exam_date) }, { key: 'time', header: 'Time', render: (x) => `${formatTime(x.start_time)} – ${formatTime(x.end_time)}` },
            { key: 'location', header: 'Location' }, { key: 'max_marks', header: 'Max', render: (x) => formatMarks(x.max_marks) },
            { key: 'status', header: 'Status', render: (x) => <StatusBadge status={x.status} /> },
            ...(canManage ? [{ key: 'act', header: '', render: (x) => x.status !== 'CANCELLED' && (
              <span className="flex flex-wrap gap-1">
                <Button variant="ghost" onClick={() => setForm({ exam: x })}>Edit</Button>
                {x.status === 'DRAFT' && <Button variant="ghost" loading={publish.isPending} onClick={() => doPublish(x)}>Publish</Button>}
                <Button variant="ghost" onClick={() => setCancelling(x)}>Cancel exam</Button>
              </span>) }] : [])]} />
        )}
      </Async>
      {form && <ExamForm courseId={courseId} exam={form.exam} onClose={() => setForm(null)} />}
      {conflict && (
        <Modal title="Students with overlapping examinations" onClose={() => setConflict(null)}>
          <div className="space-y-4 text-sm">
            <p>{conflict.students.length} student(s) of this course have another examination at an overlapping time:</p>
            <ul className="max-h-48 list-disc overflow-y-auto pl-5">{conflict.students.map((s) => <li key={s.id}>{s.name} — {s.other_exam.course} {s.other_exam.start}–{s.other_exam.end}</li>)}</ul>
            <CheckField label="I understand and want to publish anyway" checked={ack} onChange={(e) => setAck(e.target.checked)} />
            <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setConflict(null)}>Back</Button><Button disabled={!ack} loading={publish.isPending} onClick={() => doPublish(conflict.exam, true)}>Publish</Button></div>
          </div>
        </Modal>
      )}
      {cancelling && <ConfirmDialog title="Cancel this examination?" danger confirmLabel="Cancel examination" busy={cancel.isPending} onCancel={() => setCancelling(null)} onConfirm={() => cancel.mutate(cancelling.id)}>{cancelling.published_at ? 'Students will be notified that it was cancelled. ' : ''}A cancelled examination cannot be restored.</ConfirmDialog>}
    </>
  );
}

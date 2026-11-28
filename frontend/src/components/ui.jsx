import { useEffect, useId, useRef } from 'react';

import { labelOf } from '../lib/format';

export const cx = (...parts) => parts.filter(Boolean).join(' ');

const BUTTONS = {
  primary: 'bg-lapis-700 text-white hover:bg-lapis-800 disabled:bg-lapis-700/50',
  secondary: 'border border-line bg-white text-ink hover:bg-paper disabled:text-muted',
  danger: 'bg-danger-700 text-white hover:bg-danger-700/90 disabled:opacity-50',
  ghost: 'text-lapis-700 hover:bg-lapis-50',
};

export function Button({ variant = 'primary', loading, className, children, type = 'button', ...rest }) {
  return (
    <button type={type} disabled={loading || rest.disabled} {...rest}
      className={cx('inline-flex min-h-[2.75rem] items-center justify-center gap-2 rounded-md px-4 py-2 text-sm font-semibold transition-colors disabled:cursor-not-allowed', BUTTONS[variant], className)}>
      {loading && <span aria-hidden className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />}
      {children}
    </button>
  );
}

function FieldShell({ id, label, error, hint, children }) {
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-sm font-medium text-ink">{label}</label>
      {children}
      {hint && !error && <p id={`${id}-hint`} className="text-xs text-muted">{hint}</p>}
      {error && <p id={`${id}-err`} className="text-sm text-danger-700" role="alert">{error}</p>}
    </div>
  );
}

const inputClass = (error) => cx('block min-h-[2.75rem] w-full rounded-md border bg-white px-3 py-2 text-sm', error ? 'border-danger-700' : 'border-line');
const describe = (id, error, hint) => (error ? `${id}-err` : hint ? `${id}-hint` : undefined);

export function TextField({ label, error, hint, className, ...input }) {
  const id = useId();
  return (
    <FieldShell id={id} label={label} error={error} hint={hint}>
      <input id={id} aria-invalid={!!error} aria-describedby={describe(id, error, hint)} className={cx(inputClass(error), className)} {...input} />
    </FieldShell>
  );
}

export function TextArea({ label, error, hint, rows = 4, ...input }) {
  const id = useId();
  return (
    <FieldShell id={id} label={label} error={error} hint={hint}>
      <textarea id={id} rows={rows} aria-invalid={!!error} aria-describedby={describe(id, error, hint)} className={inputClass(error)} {...input} />
    </FieldShell>
  );
}

export function SelectField({ label, error, hint, options, placeholder, ...input }) {
  const id = useId();
  return (
    <FieldShell id={id} label={label} error={error} hint={hint}>
      <select id={id} aria-invalid={!!error} aria-describedby={describe(id, error, hint)} className={inputClass(error)} {...input}>
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((o) => (typeof o === 'object' ? <option key={o.value} value={o.value}>{o.label}</option> : <option key={o} value={o}>{labelOf(o)}</option>))}
      </select>
    </FieldShell>
  );
}

export function CheckField({ label, ...input }) {
  const id = useId();
  return (
    <div className="flex min-h-[2.75rem] items-center gap-2">
      <input id={id} type="checkbox" className="h-5 w-5 rounded border-line" {...input} />
      <label htmlFor={id} className="text-sm">{label}</label>
    </div>
  );
}

export function FileField({ label, error, hint, onFile, accept = '.pdf,.doc,.docx,.zip,.txt' }) {
  const id = useId();
  return (
    <FieldShell id={id} label={label} error={error} hint={hint}>
      <input id={id} type="file" accept={accept} onChange={(e) => onFile(e.target.files?.[0] || null)}
        aria-invalid={!!error} aria-describedby={describe(id, error, hint)}
        className="block w-full text-sm file:mr-3 file:min-h-[2.75rem] file:cursor-pointer file:rounded-md file:border file:border-line file:bg-white file:px-4 file:text-sm file:font-semibold" />
    </FieldShell>
  );
}

const TONES = {
  gray: 'bg-paper text-muted ring-line', blue: 'bg-lapis-50 text-lapis-800 ring-lapis-100', ok: 'bg-ok-50 text-ok-700 ring-ok-700/30',
  warn: 'bg-saffron-50 text-saffron-800 ring-saffron-800/30', bad: 'bg-danger-50 text-danger-700 ring-danger-700/30', teal: 'bg-teal-50 text-teal-700 ring-teal-700/30',
};

export const Badge = ({ tone = 'gray', children }) => (
  <span className={cx('inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset', TONES[tone])}>{children}</span>
);

const STATUS_TONE = {
  SUBMITTED: 'blue', LATE: 'warn', GRADED: 'ok', NOT_SUBMITTED: 'gray', OVERDUE: 'bad', DRAFT: 'gray', PUBLISHED: 'ok', CLOSED: 'gray',
  CANCELLED: 'bad', ACTIVE: 'ok', DROPPED: 'gray', ARCHIVED: 'gray', COMPLETED: 'blue', PROVISIONAL: 'warn', LOW: 'bad',
  PRESENT: 'ok', ABSENT: 'bad', EXCUSED: 'blue', MIDTERM: 'teal', FINAL: 'teal',
};
export const StatusBadge = ({ status, label }) => <Badge tone={STATUS_TONE[status] || 'gray'}>{label || labelOf(status)}</Badge>;

export const Card = ({ title, action, children, className }) => (
  <section className={cx('rounded-lg border border-line bg-white', className)}>
    {(title || action) && (
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
        {title && <h2 className="text-lg font-semibold">{title}</h2>}
        {action}
      </header>
    )}
    <div className="p-4">{children}</div>
  </section>
);

export const PageHeader = ({ title, subtitle, actions }) => (
  <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
    <div>
      <h1 className="text-3xl font-semibold leading-tight">{title}</h1>
      {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
    </div>
    {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
  </div>
);

export const Loading = ({ label = 'Loading' }) => (
  <div className="flex items-center gap-3 py-10 text-sm text-muted" role="status">
    <span aria-hidden className="h-5 w-5 animate-spin rounded-full border-2 border-lapis-700 border-t-transparent" />{label}…
  </div>
);

export const ErrorState = ({ error, onRetry }) => (
  <div className="rounded-md border border-danger-700/40 bg-danger-50 p-4 text-sm text-danger-700" role="alert">
    <p className="font-semibold">{error?.response?.data?.message || 'Something went wrong while loading this page.'}</p>
    {onRetry && <Button variant="secondary" className="mt-3" onClick={onRetry}>Try again</Button>}
  </div>
);

export const Empty = ({ title, children }) => (
  <div className="rounded-md border border-dashed border-line px-4 py-8 text-center">
    <p className="font-semibold">{title}</p>
    {children && <p className="mt-1 text-sm text-muted">{children}</p>}
  </div>
);

/** Shows loading, error and empty states uniformly (FR-DASH-007). */
export function Async({ query, empty, isEmpty, children }) {
  if (query.isLoading) return <Loading />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  if (isEmpty?.(query.data)) return empty || <Empty title="Nothing here yet" />;
  return children(query.data);
}

export function DataTable({ columns, rows, rowKey = (r) => r.id, caption, onRowClick }) {
  return (
    <div className="overflow-x-auto">
      <table>
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead><tr>{columns.map((c) => <th key={c.key} scope="col" className={c.className}>{c.header}</th>)}</tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={rowKey(r)} className={onRowClick ? 'cursor-pointer hover:bg-lapis-50' : undefined} onClick={onRowClick ? () => onRowClick(r) : undefined}>
              {columns.map((c) => <td key={c.key} className={c.className}>{c.render ? c.render(r) : r[c.key] ?? '–'}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Pager({ page, count, pageSize = 25, onPage }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (pages <= 1) return null;
  return (
    <nav className="mt-3 flex items-center justify-between text-sm" aria-label="Pagination">
      <span className="text-muted">Page {page} of {pages} ({count} items)</span>
      <div className="flex gap-2">
        <Button variant="secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>Previous</Button>
        <Button variant="secondary" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next</Button>
      </div>
    </nav>
  );
}

export function Modal({ title, onClose, children, wide }) {
  const ref = useRef(null);
  useEffect(() => {
    const previous = document.activeElement;
    const focusable = () => ref.current?.querySelectorAll('a[href],button:not([disabled]),input:not([disabled]),select,textarea,[tabindex]:not([tabindex="-1"])') || [];
    (focusable()[0] || ref.current)?.focus();
    const onKey = (e) => {
      if (e.key === 'Escape') { e.stopPropagation(); onClose(); }
      if (e.key === 'Tab') {                                       // focus trap
        const els = [...focusable()];
        if (!els.length) return;
        const first = els[0]; const last = els[els.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('keydown', onKey); previous?.focus?.(); };
  }, [onClose]);
  const titleId = useId();
  return (
    <div className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-ink/50 p-4 sm:items-center" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div ref={ref} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1}
        className={cx('w-full rounded-lg bg-white shadow-xl', wide ? 'max-w-3xl' : 'max-w-lg')}>
        <div className="flex items-center justify-between border-b border-line px-5 py-3">
          <h2 id={titleId} className="text-lg font-semibold">{title}</h2>
          <button type="button" onClick={onClose} aria-label="Close dialog" className="min-h-[2.75rem] min-w-[2.75rem] rounded-md text-xl text-muted hover:bg-paper">×</button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}

/** Destructive or irreversible actions always state the consequence first (UI-005). */
export function ConfirmDialog({ title, children, confirmLabel = 'Confirm', danger, busy, onConfirm, onCancel }) {
  return (
    <Modal title={title} onClose={onCancel}>
      <div className="space-y-4 text-sm">
        <div>{children}</div>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onCancel}>Cancel</Button>
          <Button variant={danger ? 'danger' : 'primary'} loading={busy} onClick={onConfirm}>{confirmLabel}</Button>
        </div>
      </div>
    </Modal>
  );
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div role="tablist" aria-label="Sections" className="mb-4 flex gap-1 overflow-x-auto border-b border-line">
      {tabs.map((t) => (
        <button key={t.id} type="button" role="tab" aria-selected={value === t.id} onClick={() => onChange(t.id)}
          className={cx('min-h-[2.75rem] whitespace-nowrap border-b-2 px-4 text-sm font-semibold', value === t.id ? 'border-lapis-700 text-lapis-800' : 'border-transparent text-muted hover:text-ink')}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

export const Stat = ({ label, value, hint }) => (
  <div className="rounded-lg border border-line bg-white p-4">
    <p className="text-sm text-muted">{label}</p>
    <p className="mt-1 font-display text-3xl font-semibold">{value}</p>
    {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
  </div>
);

/** Shows server-side field errors that do not belong to a visible field. */
export const FormError = ({ error }) => (error ? <p className="rounded-md bg-danger-50 px-3 py-2 text-sm text-danger-700" role="alert">{error}</p> : null);

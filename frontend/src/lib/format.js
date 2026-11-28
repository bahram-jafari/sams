// Pure helpers (tested with `npm test`). Times are shown in the institution time zone (UI-007).
export const TIME_ZONE = (typeof import.meta !== 'undefined' && import.meta.env && import.meta.env.VITE_TIME_ZONE) || 'Asia/Kabul';

const dateTime = (tz) => new Intl.DateTimeFormat('en-GB', { timeZone: tz, day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false });
const dateOnly = (tz) => new Intl.DateTimeFormat('en-GB', { timeZone: tz, day: '2-digit', month: 'short', year: 'numeric' });
const PLAIN_DATE = /^\d{4}-\d{2}-\d{2}$/;

export function formatDateTime(value, tz = TIME_ZONE) {
  if (!value) return '–';
  return dateTime(tz).format(new Date(value)).replace(',', '');
}

export function formatDate(value, tz = TIME_ZONE) {
  if (!value) return '–';
  // plain dates (YYYY-MM-DD) are calendar dates and must not be shifted by the time zone
  if (PLAIN_DATE.test(value)) return dateOnly('UTC').format(new Date(`${value}T12:00:00Z`));
  return dateOnly(tz).format(new Date(value));
}

export const formatTime = (value) => (value ? String(value).slice(0, 5) : '–');

/** Percentages from the API are decimal strings; show at most two decimals without trailing zeros. */
export function formatPercent(value) {
  if (value === null || value === undefined || value === '') return 'N/A';
  return `${parseFloat(Number(value).toFixed(2))}%`;
}

export const formatMarks = (value) => (value === null || value === undefined ? '–' : String(value).replace(/\.00$/, ''));

export const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
export const weekdayName = (n) => WEEKDAYS[(Number(n) || 1) - 1];

export function humanSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export const ALLOWED_EXTENSIONS = ['pdf', 'doc', 'docx', 'zip', 'txt'];
export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;

/** Client-side file check (FR-ASSIGN-007); the server remains authoritative. Returns an error message or ''. */
export function checkUpload(file) {
  if (!file) return 'Choose a file.';
  const ext = (file.name.split('.').pop() || '').toLowerCase();
  if (!ALLOWED_EXTENSIONS.includes(ext)) return 'Use a PDF, DOC, DOCX, ZIP or TXT file.';
  if (file.size > MAX_UPLOAD_BYTES) return 'The file is larger than 10 MB.';
  return '';
}

export const labelOf = (code) => String(code || '').replace(/_/g, ' ').toLowerCase().replace(/^./, (c) => c.toUpperCase());

/** ISO string <-> value of an <input type="datetime-local"> (shown in the browser's local time). */
export function toInputValue(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
export const fromInputValue = (v) => (v ? new Date(v).toISOString() : null);

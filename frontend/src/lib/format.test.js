import assert from 'node:assert/strict';
import test from 'node:test';

import { checkUpload, formatDate, formatDateTime, formatMarks, formatPercent, humanSize, labelOf, weekdayName } from './format.js';

test('calendar dates are not shifted by the time zone', () => {
  assert.equal(formatDate('2027-01-20', 'Asia/Kabul'), '20 Jan 2027');
  assert.equal(formatDate('2027-01-20', 'America/Los_Angeles'), '20 Jan 2027');
});

test('timestamps are shown in the institution zone', () => {
  assert.equal(formatDateTime('2027-01-20T04:30:00Z', 'Asia/Kabul'), '20 Jan 2027 09:00');   // UTC+4:30
});

test('upload check mirrors the server rules', () => {
  assert.equal(checkUpload({ name: 'work.PDF', size: 1000 }), '');
  assert.match(checkUpload({ name: 'run.exe', size: 10 }), /PDF, DOC/);
  assert.match(checkUpload({ name: 'big.zip', size: 10 * 1024 * 1024 + 1 }), /10 MB/);
  assert.ok(checkUpload(null));
});

test('marks and percentages keep exact decimals', () => {
  assert.equal(formatMarks('41.50'), '41.50');
  assert.equal(formatMarks('45.00'), '45');
  assert.equal(formatMarks(null), '–');
  assert.equal(formatPercent('79.90'), '79.9%');
  assert.equal(formatPercent('89.5'), '89.5%');
  assert.equal(formatPercent(null), 'N/A');
});

test('misc helpers', () => {
  assert.equal(humanSize(1536), '1.5 KB');
  assert.equal(labelOf('NOT_SUBMITTED'), 'Not submitted');
  assert.equal(weekdayName(1), 'Monday');
});

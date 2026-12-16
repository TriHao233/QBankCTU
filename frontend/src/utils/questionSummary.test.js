import test from 'node:test';
import assert from 'node:assert/strict';
import { coverageMatrix, formatRate, summaryExportRows } from './questionSummary.js';

test('formats ratios as percentages and missing values as a dash', () => {
  assert.equal(formatRate(0.5), '50%');
  assert.equal(formatRate(0.1234), '12.3%');
  assert.equal(formatRate(null), '—');
});

test('coverage matrix flags empty allowed cells and keeps disallowed cells apart', () => {
  const rows = coverageMatrix([
    { clo_id: 'b', clo_code: 'CLO2', bloom_level: 1, approved: 0, allowed: true },
    { clo_id: 'a', clo_code: 'CLO1', bloom_level: 1, approved: 3, allowed: true },
    { clo_id: 'a', clo_code: 'CLO1', bloom_level: 4, approved: 0, allowed: false },
  ]);
  assert.deepEqual(rows.map((row) => row.cloCode), ['CLO1', 'CLO2']);
  assert.equal(rows[0].levels[4].missing, false);
  assert.equal(rows[1].levels[1].missing, true);
});

test('export rows carry every status column', () => {
  const [row] = summaryExportRows({
    by_clo: [{ clo_code: 'CLO1', statuses: { APPROVED: 2 }, total: 2, target_weight: 0.5, target_progress: 1 }],
  });
  assert.equal(row.APPROVED, 2);
  assert.equal(row.DRAFT, 0);
  assert.equal(row.progress, '100%');
});

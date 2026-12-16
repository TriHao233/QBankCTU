import assert from 'node:assert/strict';
import test from 'node:test';

import {
  activeUnits,
  departmentsUnder,
  formatPloLines,
  parsePloLines,
  schoolsOf,
  togglePloMapping,
  unitName,
} from './orgUnits.js';

const units = [
  { id: 's1', name: 'Trường CNTT&TT', unit_type: 'SCHOOL', parent_id: null },
  { id: 's2', name: 'Trường Kinh tế', unit_type: 'SCHOOL', parent_id: null },
  { id: 'k1', name: 'Khoa KHMT', unit_type: 'DEPARTMENT', parent_id: 's1' },
  { id: 'b1', name: 'Bộ môn Mạng', unit_type: 'DEPARTMENT', parent_id: 'k1' },
  { id: 'k2', name: 'Khoa Kế toán', unit_type: 'DEPARTMENT', parent_id: 's2', is_active: false },
];

test('departmentsUnder lists nested departments of the selected school only', () => {
  assert.deepEqual(
    departmentsUnder(units, 's1').map((unit) => [unit.id, unit.depth]),
    [['k1', 0], ['b1', 1]],
  );
  assert.deepEqual(departmentsUnder(units, ''), []);
});

test('schools, active filter and names', () => {
  assert.deepEqual(schoolsOf(units).map((unit) => unit.id), ['s1', 's2']);
  assert.equal(activeUnits(units).some((unit) => unit.id === 'k2'), false);
  assert.equal(unitName(units, 'k1'), 'Khoa KHMT');
  assert.equal(unitName(units, 'missing'), '');
});

test('PLO lines round trip and keep pipes inside descriptions', () => {
  const plos = parsePloLines(' plo1 | Áp dụng kiến thức | nền tảng \n\nPLO2\n');
  assert.deepEqual(plos, [
    { plo_code: 'PLO1', description: 'Áp dụng kiến thức | nền tảng' },
    { plo_code: 'PLO2', description: '' },
  ]);
  assert.equal(formatPloLines(plos), 'PLO1 | Áp dụng kiến thức | nền tảng\nPLO2');
});

test('togglePloMapping adds and removes one program/PLO pair', () => {
  const added = togglePloMapping([], 'p1', 'PLO1');
  assert.deepEqual(added, [{ program_id: 'p1', plo_code: 'PLO1' }]);
  assert.deepEqual(togglePloMapping(added, 'p1', 'PLO1'), []);
});

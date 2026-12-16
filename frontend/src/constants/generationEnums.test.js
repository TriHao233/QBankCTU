import assert from 'node:assert/strict';
import test from 'node:test';

import {
  allowedBloomLevels,
  isBloomAllowedForQuestionType,
  normalizeBloomForQuestionType,
  selectableClos,
} from './generationEnums.js';

test('Bloom matrix matches backend BLOOM_RANGE_BY_TYPE', () => {
  assert.deepEqual(
    allowedBloomLevels('mcq').map((item) => item.id),
    ['remember', 'understand', 'apply', 'analyze', 'evaluate'],
  );
  assert.deepEqual(
    allowedBloomLevels('multi').map((item) => item.id),
    ['remember', 'understand', 'apply', 'analyze', 'evaluate'],
  );
  assert.deepEqual(
    allowedBloomLevels('tf').map((item) => item.id),
    ['remember', 'understand', 'apply'],
  );
  assert.deepEqual(
    allowedBloomLevels('fill').map((item) => item.id),
    ['remember', 'understand', 'apply'],
  );
  assert.deepEqual(
    allowedBloomLevels('match').map((item) => item.id),
    ['remember', 'understand'],
  );
  assert.deepEqual(
    allowedBloomLevels('order').map((item) => item.id),
    ['remember', 'understand', 'apply'],
  );
  assert.deepEqual(
    allowedBloomLevels('scenario').map((item) => item.id),
    ['apply', 'analyze', 'evaluate', 'create'],
  );
});

test('CLO bloom_target caps allowed Bloom levels', () => {
  assert.deepEqual(
    allowedBloomLevels('mcq', 2).map((item) => item.id),
    ['remember', 'understand'],
  );
  assert.equal(isBloomAllowedForQuestionType('mcq', 'analyze', 2), false);
  assert.equal(normalizeBloomForQuestionType('mcq', 'analyze', 2), 'remember');
});

test('locked Bloom values are rejected and normalized after changing question type', () => {
  assert.equal(isBloomAllowedForQuestionType('mcq', 'create'), false);
  assert.equal(isBloomAllowedForQuestionType('scenario', 'create'), true);
  assert.equal(normalizeBloomForQuestionType('scenario', 'remember'), 'apply');
  assert.equal(normalizeBloomForQuestionType('mcq', 'analyze'), 'analyze');
});

test('selectableClos keeps only active knowledge/skill outcomes', () => {
  const clos = selectableClos({
    learning_outcomes: [
      { id: '1', clo_code: 'CLO1', clo_type: 'KIEN_THUC', status: 'HIEU_LUC', bloom_target: 3 },
      { id: '2', clo_code: 'CLO2', clo_type: 'TU_CHU_TRACH_NHIEM', status: 'HIEU_LUC' },
      { id: '3', clo_code: 'CLO3', clo_type: 'KY_NANG', status: 'NGUNG' },
      { _id: '4', clo_code: 'CLO4', clo_type: 'KY_NANG', is_active: true },
    ],
  });
  assert.deepEqual(clos.map((item) => item.id), ['1', '4']);
  assert.equal(clos[0].bloom_target, 3);
});

import test from 'node:test';
import assert from 'node:assert/strict';

import {
  benchmarkSummary,
  canActivateEvaluator,
  evaluatorVersionPayload,
  parseBenchmarkReport,
} from './evaluatorVersions.js';

test('benchmark report keeps only API fields and rejects incomplete files', () => {
  const report = parseBenchmarkReport(JSON.stringify({
    dataset: { ready: true }, metrics: { kappa: 0.7 }, acceptance_preview: { accepted: true }, comparison: null,
  }));
  assert.deepEqual(report, { dataset: { ready: true }, metrics: { kappa: 0.7 }, comparison: null });
  assert.throws(() => parseBenchmarkReport('{'), /JSON hợp lệ/);
  assert.throws(() => parseBenchmarkReport('{"metrics": {}}'), /thiếu dataset/);
});

test('summary lists failed checks and activation needs an accepted draft', () => {
  assert.equal(benchmarkSummary({}).label, 'Chưa có benchmark');
  const failing = { status: 'DRAFT', benchmark: { accepted: false, checks: [
    { label: 'Recall', passed: false }, { label: 'κ', passed: true },
  ] } };
  assert.deepEqual(benchmarkSummary(failing).failed, ['Recall']);
  assert.equal(canActivateEvaluator(failing), false);
  assert.equal(canActivateEvaluator({ status: 'DRAFT', benchmark: { accepted: true } }), true);
  assert.equal(canActivateEvaluator({ status: 'ACTIVE', benchmark: { accepted: true } }), false);
});

test('version payload trims text and keeps positive policy versions', () => {
  assert.deepEqual(evaluatorVersionPayload({
    code: ' eval-v2 ', model_code: 'qwen3-8b', prompt_version: 'evaluation-v3',
    policy_A: '2', policy_B: '', change_reason: ' Đổi prompt đánh giá ', notes: undefined,
  }), {
    code: 'eval-v2', model_code: 'qwen3-8b', prompt_version: 'evaluation-v3',
    policy_versions: { A: 2 }, change_reason: 'Đổi prompt đánh giá', notes: '',
  });
});

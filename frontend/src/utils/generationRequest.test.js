import assert from 'node:assert/strict';
import test from 'node:test';

import { buildGenerationRequest } from './generationRequest.js';

test('buildGenerationRequest uses backend defaults and keeps instruction separate from heading', () => {
  const questionPlan = [{
    bloom_level: '2_hieu',
    difficulty: 'kho',
    question_type: 'dung_sai',
    num_questions: 3,
    primary_clo_id: 'clo-1',
  }];
  const payload = buildGenerationRequest({
    documentId: 'document-1',
    questionPlan,
    teacherInstruction: '  Tập trung vào định nghĩa  ',
    targetHeading: '  Chương 3 - Hàng đợi  ',
    sourceMode: 'existing',
    modelProvider: 'qwen-fast',
    timings: { documentMs: 'reused', uploadMs: 10, ocrMs: 20, chunkMs: 30 },
    pipelineStartedAt: 100,
    now: () => 225.4,
  });

  assert.equal(payload.instruction, 'Tập trung vào định nghĩa');
  assert.equal(payload.model_provider, 'qwen-fast');
  assert.equal(payload.code_model_provider, 'qwen-fast');
  assert.equal(payload.difficulty, 'kho');
  assert.equal(payload.collection_name, undefined);
  assert.equal(payload.target_heading, 'Chương 3 - Hàng đợi');
  assert.equal(payload.client_telemetry.document_reused, true);
  assert.equal(payload.client_telemetry.elapsed_before_generate_ms, 125);
  assert.deepEqual(payload.question_plan, questionPlan);
  assert.equal(payload.primary_clo_id, 'clo-1');
  assert.equal(payload.run_mode, 'NOW');
  assert.equal(payload.needed_by, undefined);
});

test('buildGenerationRequest sends needed_by only for overnight jobs', () => {
  const base = {
    documentId: 'document-1',
    questionPlan: [{ bloom_level: '1_nho', difficulty: 'de', question_type: 'mcq', num_questions: 30 }],
    teacherInstruction: '',
    sourceMode: 'existing',
    timings: {},
    pipelineStartedAt: 0,
    now: () => 0,
    neededBy: '2026-10-20',
  };

  const overnight = buildGenerationRequest({ ...base, runMode: 'OVERNIGHT' });
  assert.equal(overnight.run_mode, 'OVERNIGHT');
  assert.equal(overnight.needed_by, '2026-10-20');

  const immediate = buildGenerationRequest({ ...base, runMode: 'NOW' });
  assert.equal(immediate.run_mode, 'NOW');
  assert.equal(immediate.needed_by, undefined);
});

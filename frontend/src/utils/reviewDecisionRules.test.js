import test from 'node:test';
import assert from 'node:assert/strict';
import {
  canCancelRevision,
  canWithdraw,
  hasAiResult,
  hasApprovedVersion,
  isAiRunning,
  isSelfReview,
  manualApprovalReasonRequired,
  missingChecklistItems,
  overrideRequired,
  requiredChecklistKeys,
} from './reviewDecisionRules.js';

for (const status of ['FAILED', 'PASSED', 'ERROR', 'NOT_STARTED', 'STALE', undefined]) {
  test(`override only on FAILED approval: ${status}`, () => {
    assert.equal(overrideRequired({ evaluation_status: status }, 'APPROVED'), status === 'FAILED');
    assert.equal(overrideRequired({ evaluation_status: status }, 'NEEDS_REVISION'), false);
    assert.equal(overrideRequired({ evaluation_status: status }, 'REJECTED'), false);
  });
}

test('running AI and valid AI result', () => {
  for (const status of ['QUEUED', 'PROCESSING', 'RUNNING']) assert.equal(isAiRunning({ evaluation_status: status }), true);
  assert.equal(isAiRunning({ evaluation_status: 'FAILED' }), false);
  assert.equal(isAiRunning(null), false);
  assert.equal(hasAiResult({ evaluation_status: 'PASSED' }), true);
  assert.equal(hasAiResult({ evaluation_status: 'ERROR' }), false);
});

test('author review is a self review regardless of role', () => {
  const question = { author_user_ids: ['1'] };
  assert.equal(isSelfReview(question, { role: 'Teacher', id: 1 }), true);
  assert.equal(isSelfReview(question, { role: 'Teacher', id: '2' }), false);
  assert.equal(isSelfReview(null, { role: 'Teacher', id: '1' }), false);
  assert.equal(isSelfReview(question, null), false);
});

test('manual approval reason only for NO_AI_RESULT without a result', () => {
  assert.equal(manualApprovalReasonRequired({ ai_check_label: 'NO_AI_RESULT', evaluation_status: 'ERROR' }), true);
  assert.equal(manualApprovalReasonRequired({ ai_check_label: 'NO_AI_RESULT', evaluation_status: 'PASSED' }), false);
  assert.equal(manualApprovalReasonRequired({ ai_check_label: 'NO_AI_RESULT' }, 'NEEDS_REVISION'), false);
  assert.equal(manualApprovalReasonRequired({ ai_check_label: null }), false);
});

test('checklist requirements follow question type and origin', () => {
  const manualEssay = { classification: { assessment_type: 'TU_LUAN' }, origin: 'MANUAL' };
  const aiChoice = { classification: { assessment_type: 'TRAC_NGHIEM' }, origin: 'AI' };
  assert.equal(requiredChecklistKeys(manualEssay).includes('source_relevance'), false);
  assert.equal(requiredChecklistKeys(manualEssay).includes('distractors'), false);
  assert.equal(requiredChecklistKeys(aiChoice).includes('source_relevance'), true);
  assert.equal(requiredChecklistKeys(aiChoice).includes('distractors'), true);
  assert.equal(requiredChecklistKeys(aiChoice).includes('difficulty'), false);
  const allPassed = requiredChecklistKeys(aiChoice).map((key) => ({ key, passed: true }));
  assert.deepEqual(missingChecklistItems(aiChoice, allPassed), []);
  assert.equal(missingChecklistItems(aiChoice, allPassed.slice(1)).length, 1);
});

test('only the author withdraws a question waiting for AI or review', () => {
  const user = { id: '1' };
  assert.equal(canWithdraw({ review_status: 'AI_CHECKING', author_user_ids: ['1'] }, user), true);
  assert.equal(canWithdraw({ review_status: 'PENDING', author_user_ids: ['1'] }, user), true);
  assert.equal(canWithdraw({ review_status: 'APPROVED', author_user_ids: ['1'] }, user), false);
  assert.equal(canWithdraw({ review_status: 'PENDING', author_user_ids: ['2'] }, user), false);
});

test('the author cancels a revision only before it is sent for review', () => {
  const user = { id: '1' };
  assert.equal(canCancelRevision({ revision_status: 'DRAFT', author_user_ids: ['1'] }, user), true);
  assert.equal(canCancelRevision({ revision_status: 'NEEDS_REVISION', author_user_ids: ['1'] }, user), true);
  assert.equal(canCancelRevision({ revision_status: 'PENDING', author_user_ids: ['1'] }, user), false);
  assert.equal(canCancelRevision({ revision_status: null, review_status: 'DRAFT', author_user_ids: ['1'] }, user), false);
  assert.equal(canCancelRevision({ revision_status: 'DRAFT', author_user_ids: ['2'] }, user), false);
});

test('a pending revision keeps the approved version usable', () => {
  assert.equal(hasApprovedVersion({ review_status: 'PENDING', approved_version_id: 'v1' }), true);
  assert.equal(hasApprovedVersion({ review_status: 'DRAFT', approved_version_id: null }), false);
});

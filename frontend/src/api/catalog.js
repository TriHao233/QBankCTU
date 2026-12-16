import { apiRequest } from '../services/apiClient';

export function getCatalogOverview() {
  return apiRequest('/catalog/overview');
}

export function getRuntimeConfig() {
  return apiRequest('/catalog/runtime-config');
}

export function listSubjects() {
  return apiRequest('/catalog/subjects');
}

export function listPublicOrgUnits() {
  return apiRequest('/catalog/org-units/public', { authRequired: false });
}

export function listOrgUnits() {
  return apiRequest('/catalog/org-units');
}

export function createOrgUnit(payload) {
  return apiRequest('/catalog/org-units', { method: 'POST', body: payload });
}

export function updateOrgUnit(unitId, payload) {
  return apiRequest(`/catalog/org-units/${unitId}`, { method: 'PATCH', body: payload });
}

export function listPrograms() {
  return apiRequest('/catalog/programs');
}

export function createProgram(payload) {
  return apiRequest('/catalog/programs', { method: 'POST', body: payload });
}

export function updateProgram(programId, payload) {
  return apiRequest(`/catalog/programs/${programId}`, { method: 'PATCH', body: payload });
}

export function saveSubject(payload) {
  return apiRequest('/catalog/subjects', { method: 'POST', body: payload });
}

export function updateSubject(subjectId, payload) {
  return apiRequest(`/catalog/subjects/${subjectId}`, { method: 'PATCH', body: payload });
}

export function deactivateSubject(subjectId) {
  return apiRequest(`/catalog/subjects/${subjectId}`, { method: 'DELETE' });
}

export function proposeSubject(payload) {
  return apiRequest('/catalog/subjects/proposals', { method: 'POST', body: payload });
}

export function setSubjectStatus(subjectId, status, reason = '') {
  return apiRequest(`/catalog/subjects/${subjectId}/status`, { method: 'POST', body: { status, reason } });
}

export function listSubjectMembers(subjectId) {
  return apiRequest(`/catalog/subjects/${subjectId}/members`);
}

export function setSubjectMember(subjectId, userId, memberRole) {
  return apiRequest(`/catalog/subjects/${subjectId}/members`, {
    method: 'PUT',
    body: { user_id: userId, member_role: memberRole },
  });
}

export function removeSubjectMember(subjectId, userId) {
  return apiRequest(`/catalog/subjects/${subjectId}/members/${userId}`, { method: 'DELETE' });
}

export function setLearningOutcomeStatus(subjectId, cloId, status, reason = '') {
  return apiRequest(`/catalog/subjects/${subjectId}/learning-outcomes/${cloId}/status`, {
    method: 'POST',
    body: { status, reason },
  });
}

export function addSubjectChapter(subjectId, payload) {
  return apiRequest(`/catalog/subjects/${subjectId}/chapters`, { method: 'POST', body: payload });
}

export function updateSubjectChapter(subjectId, chapterId, payload) {
  return apiRequest(`/catalog/subjects/${subjectId}/chapters/${chapterId}`, { method: 'PATCH', body: payload });
}

export function addSubjectLearningOutcome(subjectId, payload) {
  return apiRequest(`/catalog/subjects/${subjectId}/learning-outcomes`, { method: 'POST', body: payload });
}

export function updateSubjectLearningOutcome(subjectId, cloId, payload) {
  return apiRequest(`/catalog/subjects/${subjectId}/learning-outcomes/${cloId}`, { method: 'PATCH', body: payload });
}

export function previewSubjectSyllabusImport(subjectId, file) {
  const body = new FormData();
  body.append('file', file);
  return apiRequest(`/catalog/subjects/${subjectId}/syllabus-import/preview`, { method: 'POST', body });
}

export function applySubjectSyllabusImport(subjectId, payload) {
  return apiRequest(`/catalog/subjects/${subjectId}/syllabus-import/apply`, { method: 'POST', body: payload });
}

export function listAiModels() {
  return apiRequest('/catalog/ai-models');
}

export function listAvailableAiModels(capability = 'QUESTION_GENERATION') {
  return apiRequest(`/catalog/ai-models/available?capability=${encodeURIComponent(capability)}`);
}

export function saveAiModel(payload) {
  return apiRequest('/catalog/ai-models', { method: 'POST', body: payload });
}

export function setAiModelActive(payload) {
  return apiRequest('/catalog/ai-models/active', { method: 'POST', body: payload });
}

export function checkAiModelHealth(payload) {
  return apiRequest('/catalog/ai-models/health-check', { method: 'POST', body: payload });
}

export function listPromptTemplates() {
  return apiRequest('/catalog/prompt-templates');
}

export function savePromptTemplate(payload) {
  return apiRequest('/catalog/prompt-templates', { method: 'POST', body: payload });
}

export function activatePromptTemplate(payload) {
  return apiRequest('/catalog/prompt-templates/active', { method: 'POST', body: payload });
}

export function testPromptTemplate(payload) {
  return apiRequest('/catalog/prompt-templates/test-build', { method: 'POST', body: payload });
}

export function listEvaluationPolicies() {
  return apiRequest('/catalog/evaluation-policies');
}

export function saveEvaluationPolicy(payload) {
  return apiRequest('/catalog/evaluation-policies', { method: 'POST', body: payload });
}

export function listEvaluatorVersions() {
  return apiRequest('/catalog/evaluator-versions');
}

export function createEvaluatorVersion(payload) {
  return apiRequest('/catalog/evaluator-versions', { method: 'POST', body: payload });
}

export function attachEvaluatorBenchmark(code, report) {
  return apiRequest(`/catalog/evaluator-versions/${encodeURIComponent(code)}/benchmark`, { method: 'PUT', body: report });
}

export function activateEvaluatorVersion(code, approvalNote) {
  return apiRequest(`/catalog/evaluator-versions/${encodeURIComponent(code)}/activate`, {
    method: 'POST',
    body: { approval_note: approvalNote },
  });
}

export function activateEvaluationPolicy(payload) {
  return apiRequest('/catalog/evaluation-policies/active', { method: 'POST', body: payload });
}

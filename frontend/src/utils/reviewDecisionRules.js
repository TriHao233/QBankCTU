export const AI_BUSY_STATUSES = Object.freeze(['QUEUED', 'PROCESSING', 'RUNNING']);
const AI_RESULT_STATUSES = Object.freeze(['PASSED', 'FAILED']);
const CHOICE_QUESTION_TYPES = Object.freeze(['TRAC_NGHIEM', 'NHIEU_LUA_CHON']);

// Keep in sync with backend/modules/questions/review_rules.py (mục 10.3–10.4).
// rule: ALWAYS | AI_GENERATED | CHOICE | OPTIONAL.
export const REVIEW_CHECKLIST = Object.freeze([
  { key: 'content_accuracy', label: 'Nội dung đúng chuyên môn, bám tài liệu nguồn / ghi chú nguồn', rule: 'ALWAYS' },
  { key: 'source_relevance', label: 'Đoạn nguồn trích dẫn phù hợp chủ đề câu hỏi', rule: 'AI_GENERATED' },
  { key: 'answer_correct', label: 'Đáp án đúng và duy nhất (hoặc đúng tập đáp án)', rule: 'ALWAYS' },
  { key: 'answer_focus', label: 'Đáp án trả lời đúng trọng tâm câu hỏi', rule: 'ALWAYS' },
  { key: 'bloom_match', label: 'Đúng mức Bloom đã gắn', rule: 'ALWAYS' },
  { key: 'clo_match', label: 'Đúng CLO chính đã gắn', rule: 'ALWAYS' },
  { key: 'distractors', label: 'Phương án nhiễu hợp lý, không lộ đáp án', rule: 'CHOICE' },
  { key: 'language', label: 'Diễn đạt rõ ràng, đúng chính tả tiếng Việt', rule: 'ALWAYS' },
  { key: 'difficulty', label: 'Độ khó phù hợp', rule: 'OPTIONAL' },
]);

export const REJECTION_TYPES = Object.freeze({
  SAI_CHUYEN_MON: 'Sai chuyên môn',
  SAI_DAP_AN: 'Sai đáp án',
  KHONG_BAM_NGUON: 'Không bám nguồn',
  SAI_CLO_BLOOM: 'Sai CLO/Bloom',
  TRUNG_LAP: 'Trùng lặp',
  KHAC: 'Khác',
});

export const AI_CHECK_LABELS = Object.freeze({
  AI_ERROR: 'AI kiểm định lỗi',
  NO_AI_RESULT: 'Chưa có kết quả AI',
});

export function overrideRequired(question, decision) {
  return decision === 'APPROVED' && question?.evaluation_status === 'FAILED';
}

export function isAiRunning(question) {
  return AI_BUSY_STATUSES.includes(question?.evaluation_status);
}

export function hasAiResult(question) {
  return AI_RESULT_STATUSES.includes(question?.evaluation_status);
}

// Tác giả tự duyệt câu của mình (nhãn TU_DUYET); Admin không bao giờ duyệt.
export function isSelfReview(question, user) {
  return Boolean(user?.id)
    && (question?.author_user_ids || []).map(String).includes(String(user.id));
}

export function manualApprovalReasonRequired(question, decision = 'APPROVED') {
  return decision === 'APPROVED'
    && question?.ai_check_label === 'NO_AI_RESULT'
    && !hasAiResult(question);
}

export function requiredChecklistKeys(question) {
  const questionType = String(question?.classification?.assessment_type || '').toUpperCase();
  const aiGenerated = question?.origin === 'AI';
  return REVIEW_CHECKLIST.filter((item) => (
    item.rule === 'ALWAYS'
    || (item.rule === 'AI_GENERATED' && aiGenerated)
    || (item.rule === 'CHOICE' && CHOICE_QUESTION_TYPES.includes(questionType))
  )).map((item) => item.key);
}

export function missingChecklistItems(question, checklist) {
  const passed = new Set((checklist || []).filter((item) => item.passed === true).map((item) => item.key));
  return REVIEW_CHECKLIST
    .filter((item) => requiredChecklistKeys(question).includes(item.key) && !passed.has(item.key))
    .map((item) => item.label);
}

// Backend từ chối thu hồi khi đang có người giữ khóa duyệt.
export function canWithdraw(question, user) {
  return ['AI_CHECKING', 'PENDING'].includes(question?.review_status) && isSelfReview(question, user);
}

// Bản sửa đổi đang AI kiểm định/chờ duyệt phải thu hồi trước khi hủy.
export function canCancelRevision(question, user) {
  return ['DRAFT', 'NEEDS_REVISION'].includes(question?.revision_status) && isSelfReview(question, user);
}

// Câu có phiên bản đã duyệt (kể cả khi đang có bản sửa đổi) dùng được cho đề thi và Moodle.
export function hasApprovedVersion(question) {
  return Boolean(question?.approved_version_id);
}

const REASONS = {
  NO_REVIEWERS: 'Chưa có giảng viên phụ trách nào đang hoạt động',
  NO_SUBJECT_SPECIALIST: 'Học phần này chưa có giảng viên phụ trách',
  NO_ELIGIBLE_REVIEWER: 'Không ai đủ điều kiện (là tác giả, đang duyệt lần đầu, hoặc đã đủ tải)',
};
const FLAGS = {
  HIGH_OVERRIDE: 'Hay duyệt khác AI', HIGH_BULK: 'Duyệt hàng loạt nhiều',
  SLA_BREACHED: 'Có câu quá hạn', NO_SUBJECTS: 'Không còn phụ trách học phần nào',
};
export function assignmentReasonLabel(reason) { return REASONS[reason] || reason; }
export function reviewerFlagLabel(flag) { return FLAGS[flag] || flag; }

// Định dạng bảng tổng kết ngân hàng câu hỏi (nghiệp vụ V2 mục 12.1).
export const SUMMARY_STATUSES = Object.freeze([
  ['DRAFT', 'Nháp'],
  ['AI_CHECKING', 'AI kiểm định'],
  ['PENDING', 'Chờ duyệt'],
  ['APPROVED', 'Đã duyệt'],
  ['NEEDS_REVISION', 'Cần sửa'],
  ['REJECTED', 'Từ chối'],
]);

export const ORIGIN_LABELS = Object.freeze({ AI: 'AI sinh', MANUAL: 'Soạn tay', IMPORT: 'Import' });

export function formatRate(value) {
  if (value === null || value === undefined) return '—';
  return `${Math.round(Number(value) * 1000) / 10}%`;
}

// Ma trận CLO × Bloom: mỗi CLO một hàng, ô vượt bloom_target bị làm mờ, ô trống được cảnh báo.
export function coverageMatrix(cells = []) {
  const rows = new Map();
  cells.forEach((cell) => {
    const key = cell.clo_id || '';
    if (!rows.has(key)) rows.set(key, { cloId: cell.clo_id, cloCode: cell.clo_code, levels: {} });
    rows.get(key).levels[cell.bloom_level] = {
      approved: cell.approved,
      allowed: cell.allowed,
      missing: cell.allowed && cell.approved === 0,
    };
  });
  return [...rows.values()].sort((a, b) => String(a.cloCode).localeCompare(String(b.cloCode)));
}

export function summaryExportRows(summary) {
  return (summary?.by_clo || []).map((row) => ({
    clo: row.clo_code,
    ...Object.fromEntries(SUMMARY_STATUSES.map(([status]) => [status, row.statuses?.[status] || 0])),
    total: row.total,
    target: row.target_weight,
    progress: formatRate(row.target_progress),
  }));
}

export const SUMMARY_EXPORT_COLUMNS = Object.freeze([
  { header: 'CLO', value: (row) => row.clo },
  ...SUMMARY_STATUSES.map(([status, label]) => ({ header: label, value: (row) => row[status] })),
  { header: 'Tổng', value: (row) => row.total },
  { header: 'Chỉ tiêu', value: (row) => row.target },
  { header: 'Đạt chỉ tiêu', value: (row) => row.progress },
]);

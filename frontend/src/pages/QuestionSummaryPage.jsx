import React, { useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faFileExcel, faRotateRight } from '@fortawesome/free-solid-svg-icons';
import { getQuestionSummary } from '../api/questions';
import { listSubjects } from '../api/catalog';
import { AuthContext } from '../context/AuthContext';
import { questionTypeLabel } from '../constants/generationEnums';
import { downloadXlsx, timestampedXlsxFilename } from '../utils/csvExport';
import {
  ORIGIN_LABELS,
  SUMMARY_EXPORT_COLUMNS,
  SUMMARY_STATUSES,
  coverageMatrix,
  formatRate,
  summaryExportRows,
} from '../utils/questionSummary';
import '../css/AdminJobsPage.css';
import '../css/QuestionSummaryPage.css';

const BLOOM_LEVELS = [1, 2, 3, 4, 5, 6];

function SummaryTable({ title, note, headers, children }) {
  return (
    <section className="jobs-table-panel summary-panel">
      <div className="jobs-table-header">
        <div>
          <h2>{title}</h2>
          {note && <span>{note}</span>}
        </div>
      </div>
      <div className="jobs-table-wrap">
        <table className="jobs-table summary-table">
          <thead>
            <tr>{headers.map((label) => <th key={label}>{label}</th>)}</tr>
          </thead>
          <tbody>{children}</tbody>
        </table>
      </div>
    </section>
  );
}

function QuestionSummaryPage() {
  const { user } = useContext(AuthContext);
  const [subjects, setSubjects] = useState([]);
  const [subjectId, setSubjectId] = useState('');
  const [createdFrom, setCreatedFrom] = useState('');
  const [createdTo, setCreatedTo] = useState('');
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    listSubjects().then((items) => setSubjects(Array.isArray(items) ? items : [])).catch(() => setSubjects([]));
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      setSummary(await getQuestionSummary({
        subjectId,
        createdFrom: createdFrom ? new Date(createdFrom).toISOString() : '',
        createdTo: createdTo ? new Date(`${createdTo}T23:59:59`).toISOString() : '',
      }));
    } catch (err) {
      setError(err.message || 'Không tải được bảng tổng kết');
    } finally {
      setLoading(false);
    }
  }, [subjectId, createdFrom, createdTo]);

  useEffect(() => { load(); }, [load]);

  const subjectName = useMemo(() => Object.fromEntries(
    subjects.map((item) => [item.id, item.subject_code || item.subject_name]),
  ), [subjects]);
  const coverage = useMemo(() => coverageMatrix(summary?.clo_bloom), [summary]);
  const isAdmin = user?.role === 'Admin';

  const exportXlsx = () => {
    downloadXlsx(
      timestampedXlsxFilename('bang-tong-ket'),
      SUMMARY_EXPORT_COLUMNS,
      summaryExportRows(summary),
      'Tong ket CLO',
    );
  };

  return (
    <main className="admin-jobs-page">
      <section className="jobs-header">
        <div>
          <span>{isAdmin ? 'Toàn hệ thống' : 'Học phần của tôi'}</span>
          <h1>Bảng tổng kết câu hỏi</h1>
          <p>Số lượng câu theo CLO, Bloom, dạng câu, người tạo, nguồn gốc và hoạt động duyệt.</p>
        </div>
        <div className="jobs-header-actions">
          <button
            type="button"
            className="jobs-secondary-button"
            onClick={exportXlsx}
            disabled={loading || !summary?.by_clo?.length}
          >
            <FontAwesomeIcon icon={faFileExcel} />
            <span>Xuất XLSX</span>
          </button>
          <button type="button" className="jobs-primary-button" onClick={load} disabled={loading}>
            <FontAwesomeIcon icon={faRotateRight} />
            <span>{loading ? 'Đang tải' : 'Làm mới'}</span>
          </button>
        </div>
      </section>

      <section className="jobs-toolbar" aria-label="Bộ lọc bảng tổng kết">
        <div className="toolbar-field">
          <label htmlFor="summary-subject">Học phần</label>
          <select id="summary-subject" value={subjectId} onChange={(event) => setSubjectId(event.target.value)}>
            <option value="">{isAdmin ? 'Tất cả học phần' : 'Các học phần của tôi'}</option>
            {subjects.map((item) => (
              <option key={item.id} value={item.id}>{item.subject_code} — {item.subject_name}</option>
            ))}
          </select>
        </div>
        <div className="toolbar-field">
          <label htmlFor="summary-from">Tạo từ ngày</label>
          <input id="summary-from" type="date" value={createdFrom} onChange={(event) => setCreatedFrom(event.target.value)} />
        </div>
        <div className="toolbar-field">
          <label htmlFor="summary-to">Đến ngày</label>
          <input id="summary-to" type="date" value={createdTo} onChange={(event) => setCreatedTo(event.target.value)} />
        </div>
      </section>

      {error && <p className="jobs-error">{error}</p>}

      {summary && (
        <div className="summary-stack">
          <SummaryTable
            title="Tổng hợp theo CLO"
            note={`${summary.total} câu hỏi · % đạt chỉ tiêu so với trọng số CLO`}
            headers={['CLO', ...SUMMARY_STATUSES.map(([, label]) => label), 'Tổng', 'Đạt chỉ tiêu']}
          >
            {summary.by_clo.map((row) => (
              <tr key={row.clo_id || 'none'}>
                <td>{row.clo_code}</td>
                {SUMMARY_STATUSES.map(([status]) => <td key={status}>{row.statuses[status]}</td>)}
                <td>{row.total}</td>
                <td>{formatRate(row.target_progress)}</td>
              </tr>
            ))}
          </SummaryTable>

          <SummaryTable
            title="Độ phủ CLO × Bloom"
            note="Số câu đã duyệt; ô cần bổ sung được tô cảnh báo, ô vượt Bloom mục tiêu bị làm mờ"
            headers={['CLO', ...BLOOM_LEVELS.map((level) => `Bloom ${level}`)]}
          >
            {coverage.map((row) => (
              <tr key={row.cloId}>
                <td>{row.cloCode}</td>
                {BLOOM_LEVELS.map((level) => {
                  const cell = row.levels[level] || { approved: 0, allowed: true, missing: true };
                  const className = !cell.allowed ? 'summary-cell--disabled' : cell.missing ? 'summary-cell--missing' : '';
                  return <td key={level} className={className}>{cell.allowed ? cell.approved : '—'}</td>;
                })}
              </tr>
            ))}
          </SummaryTable>

          <SummaryTable title="Theo dạng câu" headers={['Học phần', 'Dạng câu', 'Số câu', 'Tỷ lệ']}>
            {summary.by_type.map((row) => (
              <tr key={`${row.subject_id}-${row.assessment_type}`}>
                <td>{row.subject_code || subjectName[row.subject_id] || '—'}</td>
                <td>{questionTypeLabel(row.assessment_type)}</td>
                <td>{row.count}</td>
                <td>{formatRate(row.share)}</td>
              </tr>
            ))}
          </SummaryTable>

          <SummaryTable
            title="Theo người tạo"
            headers={['Giảng viên', 'Đã tạo', 'Gửi duyệt', 'Được duyệt', 'Cần sửa', 'Bị loại', 'Duyệt lần đầu', 'Tự duyệt']}
          >
            {summary.by_creator.map((row) => (
              <tr key={row.user_id || 'unknown'}>
                <td>{row.display_name || '—'}</td>
                <td>{row.created}</td>
                <td>{row.submitted}</td>
                <td>{row.approved}</td>
                <td>{row.needs_revision}</td>
                <td>{row.rejected}</td>
                <td>{formatRate(row.first_pass_rate)}</td>
                <td>{formatRate(row.self_review_rate)}</td>
              </tr>
            ))}
          </SummaryTable>

          <SummaryTable
            title="Theo nguồn gốc"
            headers={['Nguồn gốc', ...SUMMARY_STATUSES.map(([, label]) => label), 'AI đạt', 'Duyệt ghi đè AI']}
          >
            {summary.by_origin.map((row) => (
              <tr key={row.origin}>
                <td>{ORIGIN_LABELS[row.origin] || row.origin}</td>
                {SUMMARY_STATUSES.map(([status]) => <td key={status}>{row.statuses[status]}</td>)}
                <td>{formatRate(row.ai_passed_rate)}</td>
                <td>{formatRate(row.override_rate)}</td>
              </tr>
            ))}
          </SummaryTable>

          <SummaryTable
            title="Hoạt động duyệt"
            headers={['Người duyệt', 'Tháng', 'Quyết định', 'Tự duyệt', 'Tự duyệt ghi đè AI', 'Duyệt khi chưa có kết quả AI']}
          >
            {summary.review_activity.map((row) => (
              <tr key={`${row.reviewer_user_id}-${row.month}`}>
                <td>{row.display_name || '—'}</td>
                <td>{row.month || '—'}</td>
                <td>{row.decisions}</td>
                <td>{row.self_reviews}</td>
                <td>{row.self_review_overrides}</td>
                <td>{row.no_ai_result}</td>
              </tr>
            ))}
          </SummaryTable>
        </div>
      )}
    </main>
  );
}

export default QuestionSummaryPage;

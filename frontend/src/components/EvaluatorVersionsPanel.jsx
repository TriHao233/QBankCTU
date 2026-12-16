import React, { useCallback, useEffect, useState } from 'react';
import {
  activateEvaluatorVersion,
  attachEvaluatorBenchmark,
  createEvaluatorVersion,
  listEvaluatorVersions,
} from '../api/catalog';
import {
  EVALUATOR_STATUS_LABELS,
  benchmarkSummary,
  canActivateEvaluator,
  evaluatorVersionPayload,
  parseBenchmarkReport,
} from '../utils/evaluatorVersions';

const EMPTY_FORM = {
  code: '', model_code: 'qwen3-8b', prompt_version: '', policy_A: '', policy_B: '', change_reason: '', notes: '',
};

function EvaluatorVersionsPanel() {
  const [versions, setVersions] = useState([]);
  const [form, setForm] = useState(EMPTY_FORM);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      const result = await listEvaluatorVersions();
      setVersions(result.items || []);
    } catch (err) {
      setError(err.message || 'Không tải được phiên bản đánh giá');
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const run = async (action) => {
    setBusy(true);
    setError('');
    try {
      await action();
      await load();
    } catch (err) {
      setError(err.message || 'Thao tác thất bại');
    } finally {
      setBusy(false);
    }
  };

  const handleCreate = (event) => {
    event.preventDefault();
    run(async () => {
      await createEvaluatorVersion(evaluatorVersionPayload(form));
      setForm(EMPTY_FORM);
    });
  };

  const handleReport = (version, file) => {
    if (!file) return;
    run(async () => attachEvaluatorBenchmark(version.code, parseBenchmarkReport(await file.text())));
  };

  const handleActivate = (version) => {
    const note = window.prompt(`Ghi chú phê duyệt kích hoạt ${version.code} (lý do, kết quả so sánh):`);
    if (!note) return;
    run(async () => activateEvaluatorVersion(version.code, note.trim()));
  };

  return (
    <div className="catalog-card catalog-card--wide catalog-card--split">
      <h2>Phiên bản đánh giá AI</h2>
      <p className="catalog-card-note">
        Phiên bản = mô hình + prompt đánh giá + chính sách A/B. Chỉ kích hoạt được khi báo cáo benchmark trên tập dữ liệu
        vàng (scripts/run_evaluator_benchmark.py) đạt mọi tiêu chí chấp nhận; kết quả đánh giá cũ vẫn giữ nguyên.
      </p>
      {error && <p className="catalog-error">{error}</p>}
      <form className="catalog-form" onSubmit={handleCreate}>
        <label className="catalog-model-field">
          <span>Mã phiên bản</span>
          <input placeholder="eval-2026-10-v2" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
        </label>
        <label className="catalog-model-field">
          <span>Mô hình</span>
          <input value={form.model_code} onChange={(e) => setForm({ ...form, model_code: e.target.value })} />
        </label>
        <label className="catalog-model-field">
          <span>Phiên bản prompt đánh giá</span>
          <input value={form.prompt_version} onChange={(e) => setForm({ ...form, prompt_version: e.target.value })} />
        </label>
        <label className="catalog-model-field">
          <span>Phiên bản chính sách A / B</span>
          <span className="catalog-inline-inputs">
            <input type="number" min="1" placeholder="A" value={form.policy_A} onChange={(e) => setForm({ ...form, policy_A: e.target.value })} />
            <input type="number" min="1" placeholder="B" value={form.policy_B} onChange={(e) => setForm({ ...form, policy_B: e.target.value })} />
          </span>
        </label>
        <label className="catalog-model-field">
          <span>Lý do chuyển phiên bản</span>
          <textarea rows={3} value={form.change_reason} onChange={(e) => setForm({ ...form, change_reason: e.target.value })} />
        </label>
        <button type="submit" disabled={busy}>Tạo phiên bản nháp</button>
      </form>
      <div className="catalog-list">
        {versions.length === 0 && <p className="catalog-list-empty">Chưa có phiên bản đánh giá nào.</p>}
        {versions.map((version) => {
          const summary = benchmarkSummary(version);
          return (
            <article className={`catalog-list-item ${version.status === 'RETIRED' ? 'inactive' : ''}`} key={version.code}>
              <div>
                <b>{version.code}</b>
                <span>
                  {EVALUATOR_STATUS_LABELS[version.status] || version.status} · {version.model_code} · prompt {version.prompt_version}
                </span>
                <span className={`catalog-status ${summary.tone}`} title={summary.failed.join('\n')}>{summary.label}</span>
              </div>
              {version.status === 'DRAFT' && (
                <div className="catalog-item-actions">
                  <label className="catalog-ghost-button">
                    Nạp báo cáo
                    <input
                      type="file"
                      accept="application/json,.json"
                      hidden
                      disabled={busy}
                      onChange={(e) => {
                        handleReport(version, e.target.files?.[0]);
                        e.target.value = '';
                      }}
                    />
                  </label>
                  <button type="button" onClick={() => handleActivate(version)} disabled={busy || !canActivateEvaluator(version)}>
                    Kích hoạt
                  </button>
                </div>
              )}
            </article>
          );
        })}
      </div>
    </div>
  );
}

export default EvaluatorVersionsPanel;

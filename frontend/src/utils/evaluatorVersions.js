export const EVALUATOR_STATUS_LABELS = {
  DRAFT: 'Nháp',
  ACTIVE: 'Đang dùng',
  RETIRED: 'Đã thay thế',
};

const REPORT_FIELDS = ['dataset', 'metrics', 'baseline_version', 'baseline_metrics', 'comparison'];

// Keeps only the fields the API accepts from a run_evaluator_benchmark.py report.
export function parseBenchmarkReport(text) {
  let report;
  try {
    report = JSON.parse(text);
  } catch {
    throw new Error('Tệp báo cáo không phải JSON hợp lệ');
  }
  if (!report || typeof report !== 'object' || !report.dataset || !report.metrics) {
    throw new Error('Báo cáo thiếu dataset hoặc metrics');
  }
  return Object.fromEntries(REPORT_FIELDS.filter((field) => field in report).map((field) => [field, report[field]]));
}

export function benchmarkSummary(version) {
  const benchmark = version?.benchmark;
  if (!benchmark) return { tone: 'muted', label: 'Chưa có benchmark', failed: [] };
  const failed = (benchmark.checks || []).filter((check) => !check.passed).map((check) => check.label);
  return benchmark.accepted
    ? { tone: 'ok', label: 'Đạt tiêu chí chấp nhận', failed }
    : { tone: 'warn', label: `Chưa đạt ${failed.length} tiêu chí`, failed };
}

export function canActivateEvaluator(version) {
  return version?.status === 'DRAFT' && Boolean(version?.benchmark?.accepted);
}

export function evaluatorVersionPayload(form) {
  const policyVersions = {};
  ['A', 'B'].forEach((policy) => {
    const value = Number.parseInt(form[`policy_${policy}`], 10);
    if (Number.isInteger(value) && value > 0) policyVersions[policy] = value;
  });
  return {
    code: form.code.trim(),
    model_code: form.model_code.trim(),
    prompt_version: form.prompt_version.trim(),
    policy_versions: policyVersions,
    change_reason: form.change_reason.trim(),
    notes: (form.notes || '').trim(),
  };
}

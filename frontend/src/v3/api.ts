/**
 * Single Authoritative V3 API & Persistent SSE Client — strictly `/api/v3/*` ONLY (FIX-08, FIX-09, FIX-12).
 * Zero legacy `/api/v1` calls, zero V2 fallbacks.
 */
import { loadStoredSession } from './oidc';

export const V3_API_BASE = '/api/v3';

export class V3ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(status: number, message: string, detail?: unknown) {
    super(message);
    this.name = 'V3ApiError';
    this.status = status;
    this.detail = detail;
  }
}

export interface AuthMeResponse {
  staff_code?: string|null;
  created_at?: string;
  user_id: string;
  email: string;
  full_name: string;
  role: 'ADMIN' | 'TEACHER';
  subject_memberships: Record<string, 'PHU_TRACH' | 'THAM_GIA'>;
}

export interface SubjectItem {
  id: string;
  code: string;
  name: string;
  status: string;
  member_role: string | null;
}

export interface DocumentListItem {
  document_id: string;
  document_version_id: string;
  subject_id: string;
  title: string;
  file_name: string;
  parse_status: string;
  parser_engine: string;
  sha256_hash: string;
  section_coverage_ratio: number;
  is_revoked: boolean;
  created_at: string;
}

export interface QuestionListItem {
  question_id: string;
  subject_id: string;
  document_version_id: string;
  author_user_id: string;
  current_version_id: string;
  approved_version_id: string | null;
  version_number: number;
  lock_version: number;
  question_type: string;
  language: string;
  stem: string;
  share_scope: 'PRIVATE' | 'SUBJECT' | 'PROGRAM';
  created_at: string;
  origin_type: string;
  updated_at: string;
  bloom: number;
  clo_id: string | null;
  lifecycle_status: string;
  bank_status: string;
  content_sha256: string;
  weighted_score: number | null;
  hard_gate_passed: boolean | null;
  evaluation_decision: string | null;
}

export interface JobEventPayload {
  event_id: number;
  job_id: string;
  event_type: string;
  stage: string;
  progress_pct: number;
  payload: Record<string, unknown>;
  is_terminal: boolean;
  transport?: 'poll';
}

async function v3Fetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  if (!path.startsWith('/')) {
    throw new Error(`Invalid API path: ${path}`);
  }
  const session = loadStoredSession();
  const headers = new Headers(init.headers);
  if (session?.access_token) {
    headers.set('Authorization', `Bearer ${session.access_token}`);
  }
  if (!(init.body instanceof FormData) && init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const resp = await fetch(`${V3_API_BASE}${path}`, { ...init, headers });
  const text = await resp.text();
  let parsed: unknown = null;
  try {
    parsed = text ? JSON.parse(text) : null;
  } catch {
    parsed = text;
  }
  if (!resp.ok) {
    const msg =
      typeof parsed === 'object' && parsed !== null && 'detail' in parsed
        ? typeof (parsed as { detail: unknown }).detail === 'string'
          ? (parsed as { detail: string }).detail
          : JSON.stringify((parsed as { detail: unknown }).detail)
        : `HTTP ${resp.status}`;
    throw new V3ApiError(resp.status, msg, parsed);
  }
  return parsed as T;
}

export const v3Api = {
  getMe: () => v3Fetch<AuthMeResponse>('/auth/me'),
  getSystemInfo: () => v3Fetch<Record<string, unknown>>('/admin/system'),
  listOrganizations: () =>
    v3Fetch<{ items: Array<{ id: string; code: string; name: string; unit_type: string; is_active: boolean }> }>('/organizations'),
  createOrganization: (body: { code: string; name: string; unit_type: string }) =>
    v3Fetch<{ id: string; code: string; name: string }>('/organizations', { method: 'POST', body: JSON.stringify(body) }),
  listPrograms: () =>
    v3Fetch<{ items: Array<{ id: string; code: string; name: string; org_unit_id: string | null }> }>('/programs'),
  createProgram: (body: { code: string; name: string; org_unit_id?: string | null }) =>
    v3Fetch<{ id: string; code: string; name: string }>('/programs', { method: 'POST', body: JSON.stringify(body) }),
  listProgramPlos: (programId: string) =>
    v3Fetch<{ items: Array<{ id: string; code: string; description: string }> }>(
      '/programs/' + encodeURIComponent(programId) + '/plos'),
  createProgramPlo: (programId: string, body: { code: string; description: string }) =>
    v3Fetch<{ id: string; code: string }>('/programs/' + encodeURIComponent(programId) + '/plos',
      { method: 'POST', body: JSON.stringify(body) }),
  removeSubjectMember: (subjectId: string, userId: string) =>
    v3Fetch<{ removed: boolean }>('/subjects/' + encodeURIComponent(subjectId) + '/members/' + encodeURIComponent(userId),
      { method: 'DELETE' }),
  listSubjects: () => v3Fetch<{ items: SubjectItem[] }>('/subjects'),
  createSubject: (body: { code: string; name: string; program_id?: string; org_unit_id?: string }) =>
    v3Fetch<SubjectItem>('/subjects', { method: 'POST', body: JSON.stringify(body) }),
  listSubjectClos: (subjectId: string) =>
    v3Fetch<{ items: Array<{ id: string; code: string; description: string; bloom_target_min: number; bloom_target_max: number }> }>(`/subjects/${subjectId}/clos`),
  createSubjectClo: (subjectId: string, body: { code: string; description: string; bloom_target_min: number; bloom_target_max: number }) =>
    v3Fetch<{ id: string; code: string }>(`/subjects/${subjectId}/clos`, { method: 'POST', body: JSON.stringify(body) }),
  listSubjectMembers: (subjectId: string) =>
    v3Fetch<{ items: Array<{ membership_id: string; user_id: string; email: string; full_name: string; member_role: string }> }>(`/subjects/${subjectId}/members`),
  upsertSubjectMember: (subjectId: string, body: { user_id: string; member_role: 'PHU_TRACH' | 'THAM_GIA' }) =>
    v3Fetch<Record<string, unknown>>(`/subjects/${subjectId}/members`, { method: 'POST', body: JSON.stringify(body) }),
  listUsers: () =>
    v3Fetch<{ items: Array<{ id: string; email: string; full_name: string; role: string; staff_code: string | null; created_at: string; is_active: boolean }> }>('/users'),
  listAuditLogs: () =>
    v3Fetch<{ items: Array<{ id: number; actor_user_id: string | null; actor_role: string; action: string; resource_type: string; resource_id: string; subject_id: string | null; created_at: string }> }>('/audit-logs'),

  // Documents & Knowledge
  listDocuments: (subjectId?: string) =>
    v3Fetch<{ items: DocumentListItem[] }>(subjectId ? `/documents?subject_id=${encodeURIComponent(subjectId)}` : '/documents'),
  getTranscript: (id: string) => v3Fetch<{ sha256: string; transcript: string; pages: number[] }>(
    '/documents/' + encodeURIComponent(id) + '/transcript'),
  verifyTranscript: (id: string, expectedSha256: string, transcript: string, reason: string) =>
    v3Fetch<{ document_version_id: string; job_id: string }>('/documents/' + encodeURIComponent(id) + '/transcript', {
      method: 'POST', body: JSON.stringify({ expected_sha256: expectedSha256, transcript, reason, confirmed: true }),
    }),
  uploadDocument: (subjectId: string, file: File, title?: string) => {
    const fd = new FormData();
    fd.append('subject_id', subjectId);
    if (title) fd.append('title', title);
    fd.append('file', file);
    return v3Fetch<{ document_id: string; document_version_id: string; job_id: string; status_url: string; events_url: string }>('/documents', {
      method: 'POST',
      body: fd,
    });
  },
  revokeDocumentVersion: (docVerId: string, reason: string) =>
    v3Fetch<{ document_version_id: string; is_revoked: boolean; suspended_question_ids: string[] }>(`/documents/${docVerId}/revoke`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
  getKnowledgeMap: (docVerId: string) =>
    v3Fetch<{ document_version_id: string; section_coverage_ratio: number; count: number; knowledge_units: Array<{ id: string; heading_path: string[]; knowledge_type: string; concept: string; definition: string; estimated_question_capacity: number }> }>(`/knowledge/${docVerId}`),

  // Plans & Generation Jobs
  createGenerationPlan: (body: Record<string, unknown>) =>
    v3Fetch<{ plan_id: string; status: string; solver_backend: string; allocated_total: number; items: Array<Record<string, unknown>>; conflicting_constraints: string[]; adjustment_suggestions: string[] }>('/generation-plans', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  enqueueGenerationJob: (body: { plan_id: string; language: string; auto_evaluate: boolean; enable_refinement: boolean }) =>
    v3Fetch<{ job_id: string; status: string; status_url: string; events_url: string }>('/generation-jobs', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  // Questions, Evaluations & Human Review
  listQuestions: (subjectId?: string, lifecycleStatus?: string) => {
    const qs = new URLSearchParams();
    if (subjectId) qs.set('subject_id', subjectId);
    if (lifecycleStatus) qs.set('lifecycle_status', lifecycleStatus);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return v3Fetch<{ count: number; items: QuestionListItem[] }>(`/questions${suffix}`);
  },
  getQuestionDetail: (questionId: string) => v3Fetch<Record<string, unknown>>(`/questions/${questionId}`),
  enqueueEvaluation: (questionId: string, enableRefinement: boolean) =>
    v3Fetch<{ job_id: string; status: string; events_url: string }>(`/questions/${questionId}/evaluations`, {
      method: 'POST',
      body: JSON.stringify({ enable_refinement: enableRefinement }),
    }),
  createRevision: (questionId: string, expectedLockVersion: number, updatedQuestion: Record<string, unknown>) =>
    v3Fetch<Record<string, unknown>>(`/questions/${questionId}/versions`, {
      method: 'POST',
      body: JSON.stringify({ expected_lock_version: expectedLockVersion, updated_question: updatedQuestion }),
    }),
  updateShareScope: (questionId: string, shareScope: 'PRIVATE' | 'SUBJECT' | 'PROGRAM') =>
    v3Fetch<{ question_id: string; share_scope: string }>(`/questions/${questionId}/share-scope`, {
      method: 'PATCH',
      body: JSON.stringify({ share_scope: shareScope }),
    }),
  archiveQuestion: (questionId: string) =>
    v3Fetch<{ question_id: string; bank_status: string; lifecycle_status: string }>(`/questions/${questionId}/archive`, {
      method: 'POST',
    }),
  claimReview: (questionId: string, expectedLockVersion: number) =>
    v3Fetch<Record<string, unknown>>(`/reviews/${questionId}/claim`, {
      method: 'POST',
      body: JSON.stringify({ expected_lock_version: expectedLockVersion }),
    }),
  submitReviewDecision: (
    questionId: string,
    body: {
      expected_lock_version: number;
      expected_version_number: number;
      decision: 'APPROVE' | 'REJECT' | 'REQUEST_REVISION';
      checklist: Record<string, boolean>;
      comment: string;
      rejection_reason?: string;
    },
  ) =>
    v3Fetch<Record<string, unknown>>(`/reviews/${questionId}/decision`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  // Bank & Exams
  listOfficialBank: (subjectId?: string) =>
    v3Fetch<{ count: number; items: Array<Record<string, unknown>> }>(subjectId ? `/question-bank?subject_id=${encodeURIComponent(subjectId)}` : '/question-bank'),
  assembleExam: (body: { request: Record<string, unknown>; variant_codes: string[] }) =>
    v3Fetch<{ exam_id: string; status: string; snapshot_count: number; variants: Array<Record<string, unknown>> }>('/exams', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  listExams: (subjectId?: string) =>
    v3Fetch<{ items: Array<{ exam_id: string; can_access_content: boolean; variant_codes: string[]; subject_id: string; title: string; total_score: number; status: string; created_at: string }> }>(
      subjectId ? `/exams?subject_id=${encodeURIComponent(subjectId)}` : '/exams',
    ),
  getExamDetail: (examId: string) =>
    v3Fetch<{
      exam_id: string;
      subject_id: string;
      title: string;
      total_score: number;
      status: string;
      items: Array<Record<string, unknown>>;
      variants: Array<{ variant_code: string; title: string; items: Array<Record<string, unknown>> }>;
    }>(`/exams/${examId}`),
  exportExam: (examId: string, exportFormat: string, variantCode?: string) =>
    v3Fetch<{
      export_id: string;
      exam_id: string;
      variant_id: string | null;
      variant_code: string;
      format: string;
      status: string;
      error_code: string | null;
      filename: string;
      mime_type: string;
      byte_size: number;
      warnings: string[];
      incompatible_items: Array<Record<string, string>>;
      sha256_hash: string | null;
      download_url: string | null;
      content: string;
    }>(`/exams/${examId}/exports`, {
      method: 'POST',
      body: JSON.stringify({ export_format: exportFormat, variant_code: variantCode ?? null }),
    }),
  downloadExportBlob: async (downloadUrl: string, fallbackFilename: string): Promise<{ size: number; sha256: string | null; filename: string }> => {
    const session = loadStoredSession();
    const headers = new Headers();
    if (session?.access_token) {
      headers.set('Authorization', `Bearer ${session.access_token}`);
    }
    const target = new URL(downloadUrl, location.origin);
    if (target.origin !== location.origin ||
        !/^\/api\/v3\/(exams\/[\w-]+\/exports\/[\w-]+|documents\/[\w-]+)\/download$/.test(target.pathname)) {
      throw new Error('Đường dẫn tệp không hợp lệ');
    }
    const resp = await fetch(downloadUrl, { headers, redirect: 'error' });
    if (!resp.ok) {
      throw new V3ApiError(resp.status, `Download failed (HTTP ${resp.status})`);
    }
    const blob = await resp.blob();
    const sha256 = resp.headers.get('X-Content-SHA256');
    if (sha256) {
      const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', await blob.arrayBuffer()));
      const actual = Array.from(hash, n => n.toString(16).padStart(2, '0')).join('');
      if (actual !== sha256) throw new Error('Nội dung tệp không khớp mã kiểm tra.');
    }
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = fallbackFilename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    return { size: blob.size, sha256, filename: fallbackFilename };
  },

  // Jobs & Persistent SSE Stream
  listJobs: () =>
    v3Fetch<{ items: Array<{ job_id: string; job_type: string; subject_id: string | null; status: string; requested_by_user_id?: string; lease_expires_at?: string|null; attempt_count: number; fencing_token: number; error_message: string | null; created_at: string }> }>('/jobs'),
  getJob: (jobId: string) => v3Fetch<Record<string, unknown>>(`/jobs/${jobId}`),
  cancelJob: (jobId: string) => v3Fetch<{ job_id: string; status: string }>(`/jobs/${jobId}/cancel`, { method: 'POST' }),

  subscribeJobEvents: (
    jobId: string,
    onEvent: (ev: JobEventPayload) => void,
    onError?: () => void,
  ): (() => void) => {
    const session = loadStoredSession();
    const controller = new AbortController();
    let cursor = 0;
    function deliver(event: JobEventPayload) {
      if (controller.signal.aborted || !Number.isSafeInteger(event.event_id)
        || event.event_id <= cursor || event.job_id !== jobId) return false;
      onEvent(event);
      cursor = event.event_id;
      return event.is_terminal;
    }

    async function listen() {
      if (!session) { onError?.(); return; }
      while (!controller.signal.aborted && session) {
        try {
          const headers = new Headers({ Authorization: 'Bearer ' + session.access_token });
          if (cursor) headers.set('Last-Event-ID', String(cursor));
          const url = V3_API_BASE + '/jobs/' + encodeURIComponent(jobId) + '/events';
          const response = await fetch(url, { headers, signal: controller.signal });
          if ([401, 403, 404].includes(response.status)) {
            onError?.();
            return;
          }
          if (!response.ok || !response.body) throw new Error('SSE unavailable');
          const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
          let buffer = '';
          while (!controller.signal.aborted) {
            const { value, done } = await reader.read();
            if (done) break;
            const frames = (buffer + value).replace(/\r\n/g, '\n').split('\n\n');
            buffer = frames.pop() ?? '';
            for (const frame of frames) {
              const data = frame.split('\n').find((line) => line.startsWith('data:'));
              if (!data) continue;
              const event = JSON.parse(data.slice(5)) as JobEventPayload;
              if (deliver(event)) {
                await reader.cancel().catch(() => undefined);
                return;
              }
            }
          }
        } catch {
          if (controller.signal.aborted) return;
        }
        // Recover a disconnected stream using the last persisted event, never a synthetic percentage.
        if (controller.signal.aborted) return;
        try {
          const job = await v3Fetch<{ last_event?: JobEventPayload }>('/jobs/' + encodeURIComponent(jobId),
            { signal: controller.signal });
          if (job.last_event && deliver({ ...job.last_event, transport: 'poll' })) return;
        } catch (err) {
          if (controller.signal.aborted) return;
          if (err instanceof V3ApiError && [401, 403, 404].includes(err.status)) {
            onError?.();
            return;
          }
        }
        await new Promise((resolve) => setTimeout(resolve, 2500));
      }
    }
    void listen();
    return () => controller.abort();
  },
};

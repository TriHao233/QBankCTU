import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  activateEvaluationPolicy,
  activatePromptTemplate,
  addSubjectChapter,
  addSubjectLearningOutcome,
  applySubjectSyllabusImport,
  checkAiModelHealth,
  getCatalogOverview,
  previewSubjectSyllabusImport,
  saveAiModel,
  saveEvaluationPolicy,
  savePromptTemplate,
  saveSubject,
  setAiModelActive,
  testPromptTemplate,
  updateSubject,
  updateSubjectChapter,
  updateSubjectLearningOutcome,
  removeSubjectMember,
  setLearningOutcomeStatus,
  setSubjectMember,
  setSubjectStatus,
  listOrgUnits,
  listPrograms,
} from '../api/catalog';
import { listUsers } from '../api/users';
import EvaluatorVersionsPanel from '../components/EvaluatorVersionsPanel';
import OrganizationPanel from '../components/OrganizationPanel';
import { togglePloMapping } from '../utils/orgUnits';
import '../css/CatalogAdminPage.css';

const DEFAULT_WEIGHTS = {
  faithfulness: 0.35,
  contextual_relevancy: 0.20,
  answer_relevancy: 0.15,
  bloom_alignment: 0.15,
  clo_alignment: 0.15,
};

const DEFAULT_THRESHOLDS = { yellow_min: 0.5, green_min: 0.75, pass_min: 0.65 };
const EMPTY_SUBJECT_FORM = {
  id: '', subject_code: '', subject_name: '', description: '', program_ids: [], managing_unit_id: '',
};
const EMPTY_CHAPTER_FORM = { id: '', chapter_code: '', chapter_name: '', sequence_no: 1, is_active: true };
const EMPTY_CLO_FORM = {
  id: '', clo_code: '', description: '', target_weight: 1, clo_type: 'KIEN_THUC', bloom_target: '', chapter_ids: [],
  plo_mappings: [],
};
const EMPTY_MEMBER_FORM = { user_id: '', member_role: 'THAM_GIA' };

const SUBJECT_STATUS_LABEL = {
  DE_XUAT: 'Đề xuất',
  HOAT_DONG: 'Hoạt động',
  TU_CHOI: 'Từ chối',
  NGUNG_HOAT_DONG: 'Ngưng hoạt động',
};
const CLO_STATUS_LABEL = { DE_XUAT: 'Đề xuất', HIEU_LUC: 'Hiệu lực', TU_CHOI: 'Từ chối', NGUNG: 'Ngưng' };
const CLO_TYPE_LABEL = { KIEN_THUC: 'Kiến thức', KY_NANG: 'Kỹ năng', TU_CHU_TRACH_NHIEM: 'Tự chủ & trách nhiệm' };
const BLOOM_LEVELS = [[1, 'Nhớ'], [2, 'Hiểu'], [3, 'Vận dụng'], [4, 'Phân tích'], [5, 'Đánh giá'], [6, 'Sáng tạo']];
const MEMBER_ROLE_LABEL = { PHU_TRACH: 'Phụ trách', THAM_GIA: 'Tham gia' };

function subjectStatusOf(subject) {
  return subject?.status || (subject?.is_active === false ? 'NGUNG_HOAT_DONG' : 'HOAT_DONG');
}

function cloStatusOf(clo) {
  return clo?.status || (clo?.is_active === false ? 'NGUNG' : 'HIEU_LUC');
}

function askReason(message) {
  const reason = window.prompt(message);
  if (reason === null) return null;
  return reason.trim();
}

function compactJson(value) {
  return JSON.stringify(value, null, 2);
}

function usageText(counts = {}) {
  const parts = [
    counts.documents ? `${counts.documents} tài liệu` : '',
    counts.questions ? `${counts.questions} câu hỏi` : '',
    counts.exams ? `${counts.exams} đề` : '',
  ].filter(Boolean);
  return parts.length ? parts.join(' · ') : 'Chưa được dùng';
}

function childId(item) {
  return item?.id || item?._id || '';
}

function factoryText(model) {
  const status = model?.factory_status;
  if (!status) return 'Chưa kiểm tra kết nối';
  if (!status.supported) return status.error || 'Chưa hỗ trợ mô hình này';
  const runtime = status.runtime || {};
  return `${runtime.provider_class || 'Provider'}${runtime.model_name ? ` · ${runtime.model_name}` : ''}`;
}

function healthText(model) {
  const health = model?.last_health_check;
  if (!health) return 'Chưa kiểm tra kết nối';
  return health.status === 'OK'
    ? `OK · ${health.latency_ms || 0}ms`
    : `${health.status || 'FAILED'}${health.error ? ` · ${health.error}` : ''}`;
}

function subjectToForm(subject) {
  if (!subject) return EMPTY_SUBJECT_FORM;
  return {
    id: subject.id,
    subject_code: subject.subject_code || '',
    subject_name: subject.subject_name || '',
    description: subject.description || '',
    program_ids: (subject.program_ids || []).map(String),
    managing_unit_id: subject.managing_unit_id || '',
  };
}

function chapterToForm(chapter) {
  return {
    id: childId(chapter),
    chapter_code: chapter.chapter_code || '',
    chapter_name: chapter.chapter_name || '',
    sequence_no: chapter.sequence_no || 1,
    is_active: chapter.is_active !== false,
  };
}

function cloToForm(clo) {
  return {
    id: childId(clo),
    clo_code: clo.clo_code || '',
    description: clo.description || '',
    target_weight: clo.target_weight ?? 1,
    clo_type: clo.clo_type || 'KIEN_THUC',
    bloom_target: clo.bloom_target || '',
    chapter_ids: (clo.chapter_ids || []).map(String),
    plo_mappings: (clo.plo_mappings || []).map((item) => ({
      program_id: String(item.program_id), plo_code: item.plo_code,
    })),
  };
}

function CatalogAdminPage() {
  const [catalog, setCatalog] = useState({
    subjects: [],
    ai_models: [],
    prompt_templates: [],
    evaluation_policies: [],
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [activeSubjectId, setActiveSubjectId] = useState('');
  const [subjectForm, setSubjectForm] = useState(EMPTY_SUBJECT_FORM);
  const [chapterForm, setChapterForm] = useState(EMPTY_CHAPTER_FORM);
  const [cloForm, setCloForm] = useState(EMPTY_CLO_FORM);
  const [memberForm, setMemberForm] = useState(EMPTY_MEMBER_FORM);
  const [teachers, setTeachers] = useState([]);
  const [orgUnits, setOrgUnits] = useState([]);
  const [programs, setPrograms] = useState([]);
  const [modelForm, setModelForm] = useState({
    model_code: 'qwen3-8b',
    model_name: 'qwen3:8b',
    display_name: 'Qwen3 (8B)',
    description: 'Nhanh và phù hợp để sinh câu hỏi.',
    runtime: 'OLLAMA',
    kind: 'CHAT',
    revision: 'local',
    capabilities: 'QUESTION_GENERATION,QUESTION_EVALUATION',
    priority: 10,
    is_active: true,
    config: {
      endpoint: '',
      timeout_seconds: 300,
      temperature: 0,
      num_predict: 900,
      max_output_tokens: 2048,
    },
  });
  const [selectedPromptKey, setSelectedPromptKey] = useState('');
  const [promptForm, setPromptForm] = useState({ template_key: '', kind: 'QUESTION_TYPE', name: '', prompt_body: '' });
  const [policyForm, setPolicyForm] = useState({
    policy_name: 'Default question quality policy',
    weights: compactJson(DEFAULT_WEIGHTS),
    thresholds: compactJson(DEFAULT_THRESHOLDS),
  });
  const [healthCheckingCode, setHealthCheckingCode] = useState('');
  const [modelHealth, setModelHealth] = useState(null);
  const [promptTesting, setPromptTesting] = useState(false);
  const [promptPreview, setPromptPreview] = useState(null);
  const [saving, setSaving] = useState(false);
  const [syllabusPreview, setSyllabusPreview] = useState(null);
  const [syllabusBusy, setSyllabusBusy] = useState(false);
  const syllabusFileRef = useRef(null);

  const activeSubject = useMemo(
    () => catalog.subjects.find((subject) => subject.id === activeSubjectId) || catalog.subjects[0],
    [catalog.subjects, activeSubjectId],
  );
  const runtimeConfig = catalog.runtime_config || {};
  const teacherById = useMemo(() => new Map(teachers.map((item) => [String(item.id), item])), [teachers]);
  const linkedPrograms = useMemo(
    () => programs.filter((program) => (activeSubject?.program_ids || []).map(String).includes(program.id)),
    [programs, activeSubject],
  );
  const activeMembers = activeSubject?.members || [];

  const promptOptions = useMemo(() => {
    const latestByKey = new Map();
    catalog.prompt_templates.forEach((template) => {
      const current = latestByKey.get(template.template_key);
      if (!current || template.version > current.version) latestByKey.set(template.template_key, template);
    });
    return Array.from(latestByKey.values());
  }, [catalog.prompt_templates]);

  const loadCatalog = async (preferredSubjectId = activeSubjectId) => {
    setLoading(true);
    setError('');
    try {
      const result = await getCatalogOverview();
      setCatalog(result);
      const nextActive = result.subjects?.find((subject) => subject.id === preferredSubjectId) || result.subjects?.[0];
      if (nextActive) {
        setActiveSubjectId(nextActive.id);
        setSubjectForm((current) => (
          current.id || (!current.subject_code && !current.subject_name)
            ? subjectToForm(nextActive)
            : current
        ));
      }
    } catch (err) {
      setError(err.message || 'Không tải được dữ liệu nền');
    } finally {
      setLoading(false);
    }
  };

  const loadOrganization = async () => {
    const [unitResult, programResult] = await Promise.all([listOrgUnits(), listPrograms()]);
    setOrgUnits(unitResult?.items || []);
    setPrograms(programResult?.items || []);
  };

  useEffect(() => {
    loadCatalog();
    loadOrganization().catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    let cancelled = false;
    listUsers({ page: 1, pageSize: 100, role: 'Teacher' })
      .then((result) => {
        if (!cancelled) setTeachers((result.items || []).filter((item) => item.is_active !== false));
      })
      .catch(() => {
        if (!cancelled) setTeachers([]);
      });
    return () => { cancelled = true; };
  }, []);

  const runSave = async (action) => {
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const result = await action();
      await loadCatalog(result?.activeSubjectId);
    } catch (err) {
      setError(err.message || 'Lưu dữ liệu nền thất bại');
    } finally {
      setSaving(false);
    }
  };

  const handleSyllabusFileChange = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (!activeSubject?.id) {
      setError('Hãy chọn hoặc tạo học phần trước khi trích thông tin từ file PDF.');
      return;
    }
    setSyllabusBusy(true);
    setError('');
    setNotice('');
    setSyllabusPreview(null);
    try {
      const preview = await previewSubjectSyllabusImport(activeSubject.id, file);
      setSyllabusPreview(preview);
      setNotice(
        `Đã trích từ PDF: ${(preview.chapters || []).length} chương, ${(preview.clos || []).length} CLO. Kiểm tra bên dưới rồi bấm Áp dụng.`,
      );
    } catch (err) {
      const message = typeof err?.message === 'string' && err.message
        ? err.message
        : 'Không trích được thông tin từ file PDF';
      setSyllabusPreview(null);
      setError(message);
    } finally {
      setSyllabusBusy(false);
    }
  };

  const handleApplySyllabusImport = () => {
    if (!activeSubject?.id || !syllabusPreview) return;
    const draft = syllabusPreview;
    runSave(async () => {
      const result = await applySubjectSyllabusImport(activeSubject.id, {
        fill_subject_meta: true,
        description: draft.description || '',
        credits: draft.credits || null,
        chapters: draft.chapters || [],
        clos: draft.clos || [],
      });
      const notes = [];
      if (result.created_chapters?.length) notes.push(`thêm ${result.created_chapters.length} chương`);
      if (result.created_clos?.length) notes.push(`thêm ${result.created_clos.length} CLO`);
      if (result.skipped_chapters?.length) notes.push(`bỏ qua ${result.skipped_chapters.length} chương trùng`);
      if (result.skipped_clos?.length) notes.push(`bỏ qua ${result.skipped_clos.length} CLO trùng`);
      if (result.warnings?.length) notes.push(...result.warnings.slice(0, 3));
      setNotice(notes.length ? `Đã áp dụng dữ liệu từ PDF: ${notes.join('; ')}` : 'Đã áp dụng dữ liệu từ PDF.');
      setSyllabusPreview(null);
      return { activeSubjectId: activeSubject.id };
    });
  };

  const handleSelectSubject = (subject) => {
    setSyllabusPreview(null);
    setNotice('');
    setActiveSubjectId(subject.id);
    setSubjectForm(subjectToForm(subject));
    setChapterForm(EMPTY_CHAPTER_FORM);
    setCloForm(EMPTY_CLO_FORM);
    setMemberForm(EMPTY_MEMBER_FORM);
  };

  const handleNewSubject = () => {
    setSubjectForm(EMPTY_SUBJECT_FORM);
    setChapterForm(EMPTY_CHAPTER_FORM);
    setCloForm(EMPTY_CLO_FORM);
  };

  const handleSaveSubject = (event) => {
    event.preventDefault();
    runSave(async () => {
      const { id, ...form } = subjectForm;
      const payload = { ...form, managing_unit_id: form.managing_unit_id || null };
      const saved = id
        ? await updateSubject(id, payload)
        : await saveSubject(payload);
      setActiveSubjectId(saved.id);
      setSubjectForm(subjectToForm(saved));
      return { activeSubjectId: saved.id };
    });
  };

  const handleSaveChapter = (event) => {
    event.preventDefault();
    if (!activeSubject) return;
    runSave(async () => {
      const { id, ...payload } = chapterForm;
      const normalized = {
        ...payload,
        sequence_no: Number(chapterForm.sequence_no) || 1,
      };
      if (id) {
        await updateSubjectChapter(activeSubject.id, id, normalized);
      } else {
        await addSubjectChapter(activeSubject.id, normalized);
      }
      setChapterForm(EMPTY_CHAPTER_FORM);
    });
  };

  const handleSaveClo = (event) => {
    event.preventDefault();
    if (!activeSubject) return;
    runSave(async () => {
      const { id, ...payload } = cloForm;
      const normalized = {
        ...payload,
        target_weight: Number(cloForm.target_weight) || 0,
        bloom_target: cloForm.bloom_target ? Number(cloForm.bloom_target) : null,
      };
      if (id) {
        await updateSubjectLearningOutcome(activeSubject.id, id, normalized);
      } else {
        await addSubjectLearningOutcome(activeSubject.id, normalized);
      }
      setCloForm(EMPTY_CLO_FORM);
    });
  };

  const changeSubjectStatus = (status, reasonPrompt) => {
    if (!activeSubject) return;
    const reason = reasonPrompt ? askReason(reasonPrompt) : '';
    if (reason === null) return;
    if (reasonPrompt && reason.length < 5) {
      setError('Cần ghi lý do (ít nhất 5 ký tự).');
      return;
    }
    runSave(async () => {
      await setSubjectStatus(activeSubject.id, status, reason);
      return { activeSubjectId: activeSubject.id };
    });
  };

  const handleSaveMember = (event) => {
    event.preventDefault();
    if (!activeSubject || !memberForm.user_id) return;
    runSave(async () => {
      await setSubjectMember(activeSubject.id, memberForm.user_id, memberForm.member_role);
      setMemberForm(EMPTY_MEMBER_FORM);
      return { activeSubjectId: activeSubject.id };
    });
  };

  const switchMemberRole = (member) => {
    if (!activeSubject) return;
    runSave(async () => {
      await setSubjectMember(
        activeSubject.id,
        member.user_id,
        member.member_role === 'PHU_TRACH' ? 'THAM_GIA' : 'PHU_TRACH',
      );
      return { activeSubjectId: activeSubject.id };
    });
  };

  const handleRemoveMember = (member) => {
    if (!activeSubject) return;
    const name = teacherById.get(String(member.user_id))?.display_name || member.user_id;
    if (!window.confirm(`Gỡ ${name} khỏi học phần ${activeSubject.subject_code}?`)) return;
    runSave(async () => {
      await removeSubjectMember(activeSubject.id, member.user_id);
      return { activeSubjectId: activeSubject.id };
    });
  };

  const toggleChapterActive = (chapter) => {
    if (!activeSubject) return;
    runSave(async () => updateSubjectChapter(
      activeSubject.id,
      childId(chapter),
      { is_active: chapter.is_active === false },
    ));
  };

  const changeCloStatus = (clo, status, reasonPrompt) => {
    if (!activeSubject) return;
    const reason = reasonPrompt ? askReason(reasonPrompt) : '';
    if (reason === null) return;
    runSave(async () => {
      await setLearningOutcomeStatus(activeSubject.id, childId(clo), status, reason);
      return { activeSubjectId: activeSubject.id };
    });
  };

  const handleSaveModel = (event) => {
    event.preventDefault();
    const config = {
      timeout_seconds: Number(modelForm.config.timeout_seconds) || 300,
      temperature: Number(modelForm.config.temperature) || 0,
      ...(modelForm.runtime === 'GEMINI'
        ? { max_output_tokens: Number(modelForm.config.max_output_tokens) || 2048 }
        : { num_predict: Number(modelForm.config.num_predict) || 900 }),
      ...(modelForm.runtime === 'OLLAMA' && modelForm.config.endpoint.trim()
        ? { endpoint: modelForm.config.endpoint.trim() }
        : {}),
    };
    runSave(async () => saveAiModel({
      ...modelForm,
      capabilities: modelForm.capabilities.split(',').map((item) => item.trim()).filter(Boolean),
      priority: Number(modelForm.priority) || 0,
      config,
      is_local: modelForm.runtime === 'OLLAMA',
      is_active: modelForm.is_active,
    }));
  };

  const handleSelectModel = (model) => {
    setModelForm({
      model_code: model.model_code || '',
      model_name: model.model_name || '',
      display_name: model.display_name || model.model_name || '',
      description: model.description || '',
      runtime: model.runtime || 'OLLAMA',
      kind: model.kind || 'CHAT',
      revision: model.revision || 'local',
      capabilities: (model.capabilities || []).join(','),
      priority: model.priority ?? 10,
      is_active: model.is_active !== false,
      config: {
        endpoint: model.config?.endpoint || '',
        timeout_seconds: model.config?.timeout_seconds ?? 300,
        temperature: model.config?.temperature ?? 0,
        num_predict: model.config?.num_predict ?? 900,
        max_output_tokens: model.config?.max_output_tokens ?? 2048,
      },
    });
  };

  const toggleModelCapability = (capability) => {
    const values = modelForm.capabilities.split(',').map((item) => item.trim()).filter(Boolean);
    const next = values.includes(capability)
      ? values.filter((item) => item !== capability)
      : [...values, capability];
    setModelForm({ ...modelForm, capabilities: next.join(',') });
  };

  const toggleModelActive = (model) => {
    runSave(async () => setAiModelActive({
      model_code: model.model_code,
      is_active: model.is_active === false,
    }));
  };

  const handleCheckModelHealth = async (model) => {
    setHealthCheckingCode(model.model_code);
    setError('');
    try {
      const result = await checkAiModelHealth({
        model_code: model.model_code,
        timeout_seconds: 10,
      });
      setModelHealth(result);
      await loadCatalog();
    } catch (err) {
      setError(err.message || 'Kiểm tra kết nối mô hình thất bại');
    } finally {
      setHealthCheckingCode('');
    }
  };

  const handleSelectPrompt = (templateKey) => {
    setSelectedPromptKey(templateKey);
    const selected = promptOptions.find((template) => template.template_key === templateKey);
    if (selected) {
      setPromptForm({
        template_key: selected.template_key,
        kind: selected.kind,
        name: selected.name,
        prompt_body: selected.prompt_body,
      });
    }
  };

  const handleEditPromptVersion = (template) => {
    setSelectedPromptKey(template.template_key);
    setPromptForm({
      template_key: template.template_key,
      kind: template.kind,
      name: template.name,
      prompt_body: template.prompt_body,
    });
  };

  const handleSavePrompt = (event) => {
    event.preventDefault();
    runSave(async () => savePromptTemplate({ ...promptForm, create_new_version: true, is_active: true }));
  };

  const handleActivatePrompt = (template, isActive = true) => {
    runSave(async () => activatePromptTemplate({
      template_key: template.template_key,
      version: template.version,
      is_active: isActive,
    }));
  };

  const handleTestPrompt = async () => {
    setPromptTesting(true);
    setError('');
    try {
      const result = await testPromptTemplate({});
      setPromptPreview(result);
    } catch (err) {
      setError(err.message || 'Không build được prompt mẫu');
    } finally {
      setPromptTesting(false);
    }
  };

  const handleSavePolicy = (event) => {
    event.preventDefault();
    runSave(async () => saveEvaluationPolicy({
      policy_name: policyForm.policy_name,
      weights: JSON.parse(policyForm.weights),
      thresholds: JSON.parse(policyForm.thresholds),
      create_new_version: true,
      is_active: true,
    }));
  };

  const handleEditPolicy = (policy) => {
    setPolicyForm({
      policy_name: policy.policy_name,
      weights: compactJson(policy.weights || DEFAULT_WEIGHTS),
      thresholds: compactJson(policy.thresholds || DEFAULT_THRESHOLDS),
    });
  };

  const handleActivatePolicy = (policy, isActive = true) => {
    runSave(async () => activateEvaluationPolicy({
      policy_name: policy.policy_name,
      version: policy.version,
      is_active: isActive,
    }));
  };

  return (
    <main className="catalog-page">
      <section className="catalog-header">
        <div>
          <span>Khu vực quản trị</span>
          <h1>Cấu hình dữ liệu nền</h1>
        </div>
        <button type="button" onClick={() => loadCatalog()} disabled={loading || saving}>Làm mới</button>
      </section>
      {error && <p className="catalog-error">{error}</p>}
      {notice && <p className="catalog-notice">{notice}</p>}
      {loading ? (
        <p className="catalog-empty">Đang tải dữ liệu nền...</p>
      ) : (
        <section className="catalog-grid">
          <div className="catalog-card catalog-card--wide catalog-runtime-panel">
            <div className="catalog-card-title-row">
              <h2>Cấu hình AI đang chạy</h2>
              <span className={`catalog-status ${runtimeConfig.prompt_source === 'db' ? 'ok' : 'warn'}`}>
                Nguồn prompt: {runtimeConfig.prompt_source === 'db' ? 'cơ sở dữ liệu' : 'tệp mặc định'}
              </span>
            </div>
            <div className="runtime-grid">
              <div>
                <small>Sinh câu hỏi</small>
                <b>{runtimeConfig.generation_model_provider || '--'}</b>
                <span>{runtimeConfig.generation_factory?.runtime?.provider_class || factoryText(runtimeConfig.generation_catalog_model)}</span>
              </div>
              <div>
                <small>Đánh giá AI</small>
                <b>{runtimeConfig.evaluation_model_provider || '--'}</b>
                <span>{runtimeConfig.evaluation_factory?.runtime?.provider_class || factoryText(runtimeConfig.evaluation_catalog_model)}</span>
              </div>
              <div>
                <small>Prompt đang dùng trong CSDL</small>
                <b>{runtimeConfig.active_prompt_count ?? 0}</b>
                <span>{runtimeConfig.prompt_source === 'db' ? 'Đang được áp dụng' : 'Chưa áp dụng (đang dùng tệp mặc định)'}</span>
              </div>
              <div>
                <small>Bộ tiêu chí đang áp dụng</small>
                <b>{runtimeConfig.active_evaluation_policy?.policy_name || '--'}</b>
                <span>Phiên bản {runtimeConfig.active_evaluation_policy?.version || 1}</span>
              </div>
            </div>
            {(runtimeConfig.warnings || []).length > 0 && (
              <div className="catalog-warning-list">
                {runtimeConfig.warnings.map((warning) => (
                  <span key={warning}>{warning}</span>
                ))}
              </div>
            )}
          </div>

          <OrganizationPanel units={orgUnits} programs={programs} onChanged={loadOrganization} />

          <div className="catalog-card catalog-card--wide">
            <div className="catalog-card-title-row">
              <h2>Môn học / Chương / CLO</h2>
              <button type="button" className="catalog-ghost-button" onClick={handleNewSubject} disabled={saving}>
                Môn mới
              </button>
            </div>
            <form className="catalog-form catalog-form--inline" onSubmit={handleSaveSubject}>
              <label className="catalog-model-field">
                <span>Mã môn</span>
                <input placeholder="Ví dụ: CT177" value={subjectForm.subject_code} onChange={(e) => setSubjectForm({ ...subjectForm, subject_code: e.target.value })} />
              </label>
              <label className="catalog-model-field">
                <span>Tên môn</span>
                <input placeholder="Ví dụ: Cấu trúc dữ liệu" value={subjectForm.subject_name} onChange={(e) => setSubjectForm({ ...subjectForm, subject_name: e.target.value })} />
              </label>
              <label className="catalog-model-field">
                <span>Mô tả</span>
                <input placeholder="Nội dung chính của học phần" value={subjectForm.description} onChange={(e) => setSubjectForm({ ...subjectForm, description: e.target.value })} />
              </label>
              <label className="catalog-model-field">
                <span>Đơn vị quản lý</span>
                <select value={subjectForm.managing_unit_id} onChange={(e) => setSubjectForm({ ...subjectForm, managing_unit_id: e.target.value })}>
                  <option value="">Chưa chọn</option>
                  {orgUnits.filter((unit) => unit.is_active !== false || unit.id === subjectForm.managing_unit_id).map((unit) => (
                    <option key={unit.id} value={unit.id}>{unit.name}</option>
                  ))}
                </select>
              </label>
              {programs.length > 0 && (
                <label className="catalog-model-field">
                  <span>Thuộc chương trình đào tạo</span>
                  <select
                    value={subjectForm.program_ids[0] || ''}
                    onChange={(e) => setSubjectForm({
                      ...subjectForm,
                      program_ids: e.target.value ? [e.target.value] : [],
                    })}
                  >
                    <option value="">Chưa chọn</option>
                    {programs
                      .filter((program) => program.is_active !== false || subjectForm.program_ids.includes(program.id))
                      .map((program) => (
                        <option key={program.id} value={program.id}>
                          {program.code} - {program.name}
                        </option>
                      ))}
                  </select>
                </label>
              )}
              <button type="submit" disabled={saving}>{subjectForm.id ? 'Lưu môn' : 'Tạo môn'}</button>
            </form>
            <div className="subject-layout">
              <div className="subject-list">
                {catalog.subjects.map((subject) => (
                  <button
                    type="button"
                    className={`${activeSubject?.id === subject.id ? 'active' : ''} ${subjectStatusOf(subject) !== 'HOAT_DONG' ? 'inactive' : ''}`}
                    key={subject.id}
                    onClick={() => handleSelectSubject(subject)}
                  >
                    <b>{subject.subject_code}</b>
                    <span>{subject.subject_name}</span>
                    <small>{SUBJECT_STATUS_LABEL[subjectStatusOf(subject)]}</small>
                    <small>{usageText(subject.usage_counts)}</small>
                  </button>
                ))}
              </div>
              <div className="subject-detail">
                <div className="catalog-detail-head">
                  <div>
                    <h3>{activeSubject?.subject_name || 'Chưa có môn'}</h3>
                    {activeSubject && (
                      <p>
                        {SUBJECT_STATUS_LABEL[subjectStatusOf(activeSubject)]} · {usageText(activeSubject.usage_counts)}
                        {activeSubject.status_reason ? ` · Lý do: ${activeSubject.status_reason}` : ''}
                      </p>
                    )}
                  </div>
                  {activeSubject && (
                    <div className="catalog-item-actions">
                      {subjectStatusOf(activeSubject) === 'DE_XUAT' && (
                        <>
                          <button type="button" className="catalog-ghost-button" onClick={() => changeSubjectStatus('HOAT_DONG')} disabled={saving}>
                            Duyệt và kích hoạt
                          </button>
                          <button type="button" className="catalog-ghost-button" onClick={() => changeSubjectStatus('TU_CHOI', 'Lý do từ chối đề xuất học phần:')} disabled={saving}>
                            Từ chối
                          </button>
                        </>
                      )}
                      {subjectStatusOf(activeSubject) === 'HOAT_DONG' && (
                        <button type="button" className="catalog-ghost-button" onClick={() => changeSubjectStatus('NGUNG_HOAT_DONG', 'Lý do ngưng hoạt động học phần:')} disabled={saving}>
                          Ngưng hoạt động
                        </button>
                      )}
                      {subjectStatusOf(activeSubject) === 'NGUNG_HOAT_DONG' && (
                        <button type="button" className="catalog-ghost-button" onClick={() => changeSubjectStatus('HOAT_DONG')} disabled={saving}>
                          Kích hoạt lại
                        </button>
                      )}
                    </div>
                  )}
                </div>
                {activeSubject && subjectStatusOf(activeSubject) === 'DE_XUAT' && (
                  <p className="catalog-empty">
                    Điều kiện kích hoạt: ít nhất 1 CLO Kiến thức/Kỹ năng hiệu lực có Bloom mục tiêu, tổng trọng số bằng 1 và ít nhất 1 giảng viên phụ trách.
                  </p>
                )}
                {activeSubject ? (
                  <>
                    <div className="catalog-syllabus-import" id="catalog-syllabus-import">
                      <div className="catalog-syllabus-import__head">
                        <div>
                          <h4>Trích thông tin từ file PDF</h4>
                          <p>Tải file PDF (ví dụ CT177H) để gợi ý chương và CLO. Xem trước rồi mới áp dụng; mã trùng sẽ được bỏ qua.</p>
                          {syllabusBusy && <p className="catalog-syllabus-import__status">Đang gửi và trích thông tin từ file PDF…</p>}
                          {error && <p className="catalog-syllabus-import__error">{error}</p>}
                        </div>
                        <div className="catalog-item-actions">
                          <input
                            ref={syllabusFileRef}
                            type="file"
                            accept=".pdf,application/pdf"
                            hidden
                            onChange={handleSyllabusFileChange}
                          />
                          <button
                            type="button"
                            className="catalog-ghost-button"
                            disabled={saving || syllabusBusy}
                            onClick={() => syllabusFileRef.current?.click()}
                          >
                            {syllabusBusy ? 'Đang đọc…' : 'Chọn file PDF'}
                          </button>
                          {syllabusPreview && (
                            <>
                              <button type="button" className="catalog-ghost-button" disabled={saving || syllabusBusy} onClick={() => setSyllabusPreview(null)}>
                                Hủy xem trước
                              </button>
                              <button type="button" disabled={saving || syllabusBusy} onClick={handleApplySyllabusImport}>
                                Áp dụng vào học phần
                              </button>
                            </>
                          )}
                        </div>
                      </div>
                      {syllabusPreview && (
                        <div className="catalog-syllabus-preview">
                          <p>
                            <b>{syllabusPreview.source_filename || 'File PDF'}</b>
                            {syllabusPreview.subject_code ? ` · ${syllabusPreview.subject_code}` : ''}
                            {syllabusPreview.subject_name ? ` · ${syllabusPreview.subject_name}` : ''}
                            {syllabusPreview.credits ? ` · ${syllabusPreview.credits} tín chỉ` : ''}
                          </p>
                          {(syllabusPreview.warnings || []).length > 0 && (
                            <div className="catalog-warning-list">
                              {syllabusPreview.warnings.map((warning) => <span key={warning}>{warning}</span>)}
                            </div>
                          )}
                          <div className="catalog-syllabus-preview__grid">
                            <div>
                              <h5>Chương ({(syllabusPreview.chapters || []).length})</h5>
                              <ul>
                                {(syllabusPreview.chapters || []).map((chapter) => (
                                  <li key={chapter.chapter_code}>
                                    <b>{chapter.chapter_code}</b> {chapter.chapter_name}
                                    {(chapter.clo_codes || []).length > 0 ? ` · ${chapter.clo_codes.join(', ')}` : ''}
                                  </li>
                                ))}
                              </ul>
                            </div>
                            <div>
                              <h5>CLO ({(syllabusPreview.clos || []).length})</h5>
                              <ul>
                                {(syllabusPreview.clos || []).map((clo) => (
                                  <li key={clo.clo_code}>
                                    <b>{clo.clo_code}</b> [{CLO_TYPE_LABEL[clo.clo_type] || clo.clo_type}]
                                    {clo.bloom_target ? ` · Bloom ${clo.bloom_target}` : ''}
                                    <span>{clo.description}</span>
                                  </li>
                                ))}
                              </ul>
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                    <div className="catalog-columns">
                      <form className="catalog-form" onSubmit={handleSaveChapter}>
                        <h4>{chapterForm.id ? 'Sửa chương' : 'Thêm chương'}</h4>
                        <label className="catalog-model-field">
                          <span>Mã chương</span>
                          <input placeholder="Ví dụ: C1" value={chapterForm.chapter_code} onChange={(e) => setChapterForm({ ...chapterForm, chapter_code: e.target.value })} />
                        </label>
                        <label className="catalog-model-field">
                          <span>Tên chương</span>
                          <input placeholder="Ví dụ: Danh sách liên kết" value={chapterForm.chapter_name} onChange={(e) => setChapterForm({ ...chapterForm, chapter_name: e.target.value })} />
                        </label>
                        <label className="catalog-model-field">
                          <span>Thứ tự chương</span>
                          <input type="number" min="1" value={chapterForm.sequence_no} onChange={(e) => setChapterForm({ ...chapterForm, sequence_no: e.target.value })} />
                        </label>
                        <label className="catalog-check">
                          <input type="checkbox" checked={chapterForm.is_active} onChange={(e) => setChapterForm({ ...chapterForm, is_active: e.target.checked })} />
                          Đang dùng
                        </label>
                        <div className="catalog-form-actions">
                          {chapterForm.id && (
                            <button type="button" className="catalog-ghost-button" onClick={() => setChapterForm(EMPTY_CHAPTER_FORM)} disabled={saving}>
                              Hủy
                            </button>
                          )}
                          <button type="submit" disabled={!activeSubject || saving}>{chapterForm.id ? 'Lưu chương' : 'Thêm chương'}</button>
                        </div>
                      </form>
                      <form className="catalog-form" onSubmit={handleSaveClo}>
                        <h4>{cloForm.id ? 'Sửa CLO' : 'Thêm CLO'}</h4>
                        <label className="catalog-model-field">
                          <span>Mã CLO</span>
                          <input placeholder="Ví dụ: CLO1" value={cloForm.clo_code} onChange={(e) => setCloForm({ ...cloForm, clo_code: e.target.value })} />
                        </label>
                        <label className="catalog-model-field">
                          <span>Mô tả chuẩn đầu ra</span>
                          <input placeholder="Sinh viên có khả năng..." value={cloForm.description} onChange={(e) => setCloForm({ ...cloForm, description: e.target.value })} />
                        </label>
                        <label className="catalog-model-field">
                          <span>Trọng số (0–1)</span>
                          <input type="number" min="0" max="1" step="0.05" value={cloForm.target_weight} onChange={(e) => setCloForm({ ...cloForm, target_weight: e.target.value })} />
                        </label>
                        <label className="catalog-model-field">
                          <span>Loại CLO</span>
                          <select value={cloForm.clo_type} onChange={(e) => setCloForm({ ...cloForm, clo_type: e.target.value })}>
                            {Object.entries(CLO_TYPE_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                          </select>
                        </label>
                        <label className="catalog-model-field">
                          <span>Bloom mục tiêu (mức tối đa)</span>
                          <select value={cloForm.bloom_target} onChange={(e) => setCloForm({ ...cloForm, bloom_target: e.target.value })}>
                            <option value="">Chưa khai báo</option>
                            {BLOOM_LEVELS.map(([level, label]) => <option key={level} value={level}>{level} - {label}</option>)}
                          </select>
                        </label>
                        {(activeSubject?.chapters || []).length > 0 && (
                          <fieldset className="catalog-model-field">
                            <span>Chương liên quan</span>
                            <div className="catalog-check-list">
                              {(activeSubject.chapters || []).map((chapter) => {
                                const id = String(childId(chapter));
                                return (
                                  <label className="catalog-check" key={id}>
                                    <input
                                      type="checkbox"
                                      checked={cloForm.chapter_ids.includes(id)}
                                      onChange={() => setCloForm({
                                        ...cloForm,
                                        chapter_ids: cloForm.chapter_ids.includes(id)
                                          ? cloForm.chapter_ids.filter((item) => item !== id)
                                          : [...cloForm.chapter_ids, id],
                                      })}
                                    />
                                    {chapter.chapter_code} - {chapter.chapter_name}
                                  </label>
                                );
                              })}
                            </div>
                          </fieldset>
                        )}
                        {linkedPrograms.map((program) => (
                          <fieldset className="catalog-model-field" key={program.id}>
                            <span>PLO ánh xạ · {program.code}</span>
                            {(program.plos || []).length === 0 ? (
                              <small>CTĐT chưa khai báo PLO.</small>
                            ) : (
                              <div className="catalog-check-list">
                                {(program.plos || []).map((plo) => (
                                  <label className="catalog-check" key={plo.plo_code} title={plo.description}>
                                    <input
                                      type="checkbox"
                                      checked={cloForm.plo_mappings.some((item) => item.program_id === program.id && item.plo_code === plo.plo_code)}
                                      onChange={() => setCloForm({
                                        ...cloForm,
                                        plo_mappings: togglePloMapping(cloForm.plo_mappings, program.id, plo.plo_code),
                                      })}
                                    />
                                    {plo.plo_code}{plo.description ? ` - ${plo.description}` : ''}
                                  </label>
                                ))}
                              </div>
                            )}
                          </fieldset>
                        ))}
                        <div className="catalog-form-actions">
                          {cloForm.id && (
                            <button type="button" className="catalog-ghost-button" onClick={() => setCloForm(EMPTY_CLO_FORM)} disabled={saving}>
                              Hủy
                            </button>
                          )}
                          <button type="submit" disabled={!activeSubject || saving}>{cloForm.id ? 'Lưu CLO' : 'Thêm CLO'}</button>
                        </div>
                      </form>
                    </div>
                    <form className="catalog-form catalog-form--inline" onSubmit={handleSaveMember}>
                      <h4>Giảng viên của học phần</h4>
                      <label className="catalog-model-field">
                        <span>Giảng viên</span>
                        <select value={memberForm.user_id} onChange={(e) => setMemberForm({ ...memberForm, user_id: e.target.value })}>
                          <option value="">Chọn giảng viên</option>
                          {teachers.map((item) => (
                            <option key={item.id} value={item.id}>{item.display_name || item.email} · {item.email}</option>
                          ))}
                        </select>
                      </label>
                      <label className="catalog-model-field">
                        <span>Vai trò trong học phần</span>
                        <select value={memberForm.member_role} onChange={(e) => setMemberForm({ ...memberForm, member_role: e.target.value })}>
                          <option value="THAM_GIA">Tham gia</option>
                          <option value="PHU_TRACH">Phụ trách</option>
                        </select>
                      </label>
                      <button type="submit" disabled={saving || !memberForm.user_id}>Phân công</button>
                    </form>
                    <div className="catalog-list">
                      {activeMembers.length === 0 && (
                        <p className="catalog-empty">Chưa có giảng viên nào. Học phần cần ít nhất 1 giảng viên phụ trách để hoạt động.</p>
                      )}
                      {activeMembers.map((member) => {
                        const teacher = teacherById.get(String(member.user_id));
                        return (
                          <article className="catalog-list-item" key={member.user_id}>
                            <div>
                              <b>{teacher?.display_name || teacher?.email || member.user_id}</b>
                              <span>{MEMBER_ROLE_LABEL[member.member_role] || member.member_role}{teacher?.email ? ` · ${teacher.email}` : ''}</span>
                            </div>
                            <div className="catalog-item-actions">
                              <button type="button" className="catalog-ghost-button" onClick={() => switchMemberRole(member)} disabled={saving}>
                                {member.member_role === 'PHU_TRACH' ? 'Chuyển sang tham gia' : 'Giao phụ trách'}
                              </button>
                              <button type="button" className="catalog-ghost-button" onClick={() => handleRemoveMember(member)} disabled={saving}>
                                Gỡ
                              </button>
                            </div>
                          </article>
                        );
                      })}
                    </div>
                    <div className="catalog-list">
                      {(activeSubject?.chapters || []).map((chapter) => (
                        <article className={`catalog-list-item ${chapter.is_active === false ? 'inactive' : ''}`} key={childId(chapter)}>
                          <div>
                            <b>{chapter.chapter_code} - {chapter.chapter_name}</b>
                            <span>{usageText(chapter.usage_counts)}</span>
                          </div>
                          <div className="catalog-item-actions">
                            <button type="button" className="catalog-ghost-button" onClick={() => setChapterForm(chapterToForm(chapter))} disabled={saving}>
                              Sửa
                            </button>
                            <button type="button" className="catalog-ghost-button" onClick={() => toggleChapterActive(chapter)} disabled={saving}>
                              {chapter.is_active === false ? 'Kích hoạt' : 'Tạm khóa'}
                            </button>
                          </div>
                        </article>
                      ))}
                      {(activeSubject?.learning_outcomes || []).map((clo) => (
                        <article className={`catalog-list-item ${cloStatusOf(clo) !== 'HIEU_LUC' ? 'inactive' : ''}`} key={childId(clo)}>
                          <div>
                            <b>{clo.clo_code}: {clo.description}</b>
                            <span>
                              {CLO_TYPE_LABEL[clo.clo_type] || 'Kiến thức'}
                              {clo.bloom_target ? ` · Bloom ≤ ${clo.bloom_target}` : ' · Chưa có Bloom mục tiêu'}
                              {` · v${clo.version || 1} · ${CLO_STATUS_LABEL[cloStatusOf(clo)]} · ${usageText(clo.usage_counts)}`}
                            </span>
                          </div>
                          <div className="catalog-item-actions">
                            <button type="button" className="catalog-ghost-button" onClick={() => setCloForm(cloToForm(clo))} disabled={saving}>
                              Sửa
                            </button>
                            {cloStatusOf(clo) === 'DE_XUAT' && (
                              <>
                                <button type="button" className="catalog-ghost-button" onClick={() => changeCloStatus(clo, 'HIEU_LUC')} disabled={saving}>
                                  Duyệt
                                </button>
                                <button type="button" className="catalog-ghost-button" onClick={() => changeCloStatus(clo, 'TU_CHOI', 'Lý do từ chối CLO:')} disabled={saving}>
                                  Từ chối
                                </button>
                              </>
                            )}
                            {cloStatusOf(clo) === 'HIEU_LUC' && (
                              <button type="button" className="catalog-ghost-button" onClick={() => changeCloStatus(clo, 'NGUNG', 'Lý do ngưng CLO (câu hỏi chưa duyệt sẽ được gắn cờ):')} disabled={saving}>
                                Ngưng
                              </button>
                            )}
                            {cloStatusOf(clo) === 'NGUNG' && (
                              <button type="button" className="catalog-ghost-button" onClick={() => changeCloStatus(clo, 'HIEU_LUC')} disabled={saving}>
                                Kích hoạt lại
                              </button>
                            )}
                          </div>
                        </article>
                      ))}
                    </div>
                  </>
                ) : (
                  <p className="catalog-empty">Tạo hoặc chọn một môn ở bên trái để thêm chương và CLO.</p>
                )}
              </div>
            </div>
          </div>

          <div className="catalog-card catalog-card--wide catalog-card--split">
            <h2>Mô hình AI</h2>
            <p className="catalog-card-note">Thêm phiên bản mới hoặc đổi model đang dùng mà không cần sửa code.</p>
            <form className="catalog-form" onSubmit={handleSaveModel}>
              <label className="catalog-model-field">
                <span>Tên hiển thị</span>
                <input placeholder="Ví dụ: Qwen3 (8B)" value={modelForm.display_name} onChange={(e) => setModelForm({ ...modelForm, display_name: e.target.value })} />
              </label>
              <label className="catalog-model-field">
                <span>Mã cấu hình</span>
                <input placeholder="Ví dụ: qwen3-8b" value={modelForm.model_code} onChange={(e) => setModelForm({ ...modelForm, model_code: e.target.value })} />
              </label>
              <label className="catalog-model-field">
                <span>Tên model và phiên bản</span>
                <input placeholder="Ví dụ: qwen3:8b" value={modelForm.model_name} onChange={(e) => setModelForm({ ...modelForm, model_name: e.target.value })} />
              </label>
              <label className="catalog-model-field">
                <span>Nền tảng</span>
                <select value={modelForm.runtime} onChange={(e) => setModelForm({ ...modelForm, runtime: e.target.value })}>
                  <option value="OLLAMA">Ollama</option>
                  <option value="GEMINI">Gemini</option>
                </select>
              </label>
              <label className="catalog-model-field">
                <span>Mô tả ngắn</span>
                <input placeholder="Người dùng nên chọn model này khi nào?" value={modelForm.description} onChange={(e) => setModelForm({ ...modelForm, description: e.target.value })} />
              </label>
              <div className="catalog-model-capabilities">
                <span>Dùng cho</span>
                <label className="catalog-check">
                  <input type="checkbox" checked={modelForm.capabilities.includes('QUESTION_GENERATION')} onChange={() => toggleModelCapability('QUESTION_GENERATION')} />
                  Sinh câu hỏi
                </label>
                <label className="catalog-check">
                  <input type="checkbox" checked={modelForm.capabilities.includes('QUESTION_EVALUATION')} onChange={() => toggleModelCapability('QUESTION_EVALUATION')} />
                  Đánh giá câu hỏi
                </label>
              </div>
              <details className="catalog-model-advanced">
                <summary>Cài đặt nâng cao</summary>
                <label className="catalog-model-field">
                  <span>Thời gian chờ (giây)</span>
                  <input type="number" min="1" max="1800" value={modelForm.config.timeout_seconds} onChange={(e) => setModelForm({ ...modelForm, config: { ...modelForm.config, timeout_seconds: e.target.value } })} />
                </label>
                <label className="catalog-model-field">
                  <span>Độ sáng tạo</span>
                  <input type="number" min="0" max="2" step="0.1" value={modelForm.config.temperature} onChange={(e) => setModelForm({ ...modelForm, config: { ...modelForm.config, temperature: e.target.value } })} />
                </label>
                {modelForm.runtime === 'OLLAMA' ? (
                  <>
                    <label className="catalog-model-field">
                      <span>Số token tối đa</span>
                      <input type="number" min="1" max="32768" value={modelForm.config.num_predict} onChange={(e) => setModelForm({ ...modelForm, config: { ...modelForm.config, num_predict: e.target.value } })} />
                    </label>
                    <label className="catalog-model-field">
                      <span>Địa chỉ Ollama (để trống để dùng mặc định)</span>
                      <input placeholder="http://.../api/generate" value={modelForm.config.endpoint} onChange={(e) => setModelForm({ ...modelForm, config: { ...modelForm.config, endpoint: e.target.value } })} />
                    </label>
                  </>
                ) : (
                  <label className="catalog-model-field">
                    <span>Số token tối đa</span>
                    <input type="number" min="1" max="65536" value={modelForm.config.max_output_tokens} onChange={(e) => setModelForm({ ...modelForm, config: { ...modelForm.config, max_output_tokens: e.target.value } })} />
                  </label>
                )}
              </details>
              <label className="catalog-model-field">
                <span>Thứ tự hiển thị</span>
                <input type="number" min="0" value={modelForm.priority} onChange={(e) => setModelForm({ ...modelForm, priority: e.target.value })} />
              </label>
              <label className="catalog-check">
                <input type="checkbox" checked={modelForm.is_active} onChange={(e) => setModelForm({ ...modelForm, is_active: e.target.checked })} />
                Đang dùng
              </label>
              <button type="submit" disabled={saving}>Lưu mô hình</button>
            </form>
            <div className="catalog-list">
              {catalog.ai_models.length === 0 && <p className="catalog-list-empty">Chưa có mô hình AI nào. Điền form bên trái để thêm mô hình đầu tiên.</p>}
              {catalog.ai_models.map((model) => (
                <article className={`catalog-list-item ${model.is_active === false ? 'inactive' : ''}`} key={model._id || model.model_code}>
                  <div>
                    <b>{model.display_name || model.model_name}</b>
                    <span>{model.model_name} · {model.runtime}</span>
                    <span>{factoryText(model)}</span>
                    <span>{healthText(model)}</span>
                  </div>
                  <div className="catalog-item-actions">
                    <button type="button" className="catalog-ghost-button" onClick={() => handleSelectModel(model)} disabled={saving}>
                      Sửa
                    </button>
                    <button type="button" className="catalog-ghost-button" onClick={() => toggleModelActive(model)} disabled={saving}>
                      {model.is_active === false ? 'Kích hoạt' : 'Tạm khóa'}
                    </button>
                    <button type="button" onClick={() => handleCheckModelHealth(model)} disabled={saving || healthCheckingCode === model.model_code}>
                      {healthCheckingCode === model.model_code ? 'Đang kiểm tra...' : 'Kiểm tra'}
                    </button>
                  </div>
                </article>
              ))}
            </div>
            {modelHealth && (
              <p className={`catalog-result ${modelHealth.status === 'OK' ? 'ok' : 'warn'}`}>
                {modelHealth.status === 'OK' ? 'Mô hình hoạt động tốt' : 'Mô hình chưa sẵn sàng'}
                {' · '}{modelHealth.latency_ms || 0} ms
              </p>
            )}
          </div>

          <div className="catalog-card catalog-card--wide">
            <div className="catalog-card-title-row">
              <h2>Mẫu prompt</h2>
              <button type="button" className="catalog-ghost-button" onClick={handleTestPrompt} disabled={promptTesting}>
                {promptTesting ? 'Đang dựng prompt...' : 'Xem trước prompt'}
              </button>
            </div>
            <div className="prompt-layout">
              <label className="catalog-model-field prompt-picker">
                <span>Prompt cần sửa</span>
                <select value={selectedPromptKey} onChange={(e) => handleSelectPrompt(e.target.value)}>
                  <option value="">Tạo prompt mới</option>
                {promptOptions.map((template) => (
                  <option key={template.template_key} value={template.template_key}>
                      {template.name || template.template_key} - phiên bản {template.version}
                    </option>
                  ))}
                </select>
              </label>
              <form className="catalog-form" onSubmit={handleSavePrompt}>
                <label className="catalog-model-field">
                  <span>Mã prompt</span>
                  <input placeholder="Ví dụ: trac_nghiem" value={promptForm.template_key} onChange={(e) => setPromptForm({ ...promptForm, template_key: e.target.value })} />
                </label>
                <label className="catalog-model-field">
                  <span>Nhóm prompt</span>
                  <input placeholder="QUESTION_TYPE" value={promptForm.kind} onChange={(e) => setPromptForm({ ...promptForm, kind: e.target.value })} />
                </label>
                <label className="catalog-model-field">
                  <span>Tên hiển thị</span>
                  <input placeholder="Ví dụ: Trắc nghiệm 4 lựa chọn" value={promptForm.name} onChange={(e) => setPromptForm({ ...promptForm, name: e.target.value })} />
                </label>
                <label className="catalog-model-field">
                  <span>Nội dung prompt</span>
                  <textarea rows={9} value={promptForm.prompt_body} onChange={(e) => setPromptForm({ ...promptForm, prompt_body: e.target.value })} />
                </label>
                <button type="submit" disabled={saving}>Lưu phiên bản mới</button>
              </form>
            </div>
            {promptPreview && (
              <div className="prompt-preview">
                <div className="catalog-card-title-row">
                  <b>Xem trước prompt · {promptPreview.length} ký tự</b>
                  <span className={`catalog-status ${promptPreview.prompt_source === 'db' ? 'ok' : 'warn'}`}>
                    {promptPreview.prompt_source === 'db' ? 'Nguồn: CSDL' : 'Nguồn: tệp mặc định'}
                  </span>
                </div>
                <pre>{promptPreview.rendered_prompt}</pre>
              </div>
            )}
            <div className="catalog-list">
              {catalog.prompt_templates.map((template) => (
                <article className={`catalog-list-item ${template.is_active ? '' : 'inactive'}`} key={`${template.template_key}-${template.version}`}>
                  <div>
                    <b>{template.name || template.template_key}</b>
                    <span>{template.template_key} · phiên bản {template.version} {template.is_active ? '· đang dùng' : ''}</span>
                  </div>
                  <div className="catalog-item-actions">
                    <button type="button" className="catalog-ghost-button" onClick={() => handleEditPromptVersion(template)} disabled={saving}>
                      Sửa
                    </button>
                    <button type="button" onClick={() => handleActivatePrompt(template, !template.is_active)} disabled={saving}>
                      {template.is_active ? 'Ngừng dùng' : 'Dùng phiên bản này'}
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </div>

          <div className="catalog-card catalog-card--wide catalog-card--split">
            <h2>Bộ tiêu chí đánh giá</h2>
            <p className="catalog-card-note">Mỗi lần lưu tạo một phiên bản mới và áp dụng ngay phiên bản đó khi AI thẩm định câu hỏi.</p>
            <form className="catalog-form" onSubmit={handleSavePolicy}>
              <label className="catalog-model-field">
                <span>Tên bộ tiêu chí</span>
                <input value={policyForm.policy_name} onChange={(e) => setPolicyForm({ ...policyForm, policy_name: e.target.value })} />
              </label>
              <label className="catalog-model-field">
                <span>Trọng số (JSON)</span>
                <textarea rows={7} value={policyForm.weights} onChange={(e) => setPolicyForm({ ...policyForm, weights: e.target.value })} />
              </label>
              <label className="catalog-model-field">
                <span>Ngưỡng điểm (JSON)</span>
                <textarea rows={5} value={policyForm.thresholds} onChange={(e) => setPolicyForm({ ...policyForm, thresholds: e.target.value })} />
              </label>
              <button type="submit" disabled={saving}>Lưu phiên bản tiêu chí</button>
            </form>
            <div className="catalog-list">
              {catalog.evaluation_policies.length === 0 && <p className="catalog-list-empty">Chưa có phiên bản tiêu chí nào được lưu.</p>}
              {catalog.evaluation_policies.map((policy) => (
                <article className={`catalog-list-item ${policy.is_active ? '' : 'inactive'}`} key={policy._id || `${policy.policy_name}-${policy.version}`}>
                  <div>
                    <b>{policy.policy_name}</b>
                    <span>Phiên bản {policy.version} {policy.is_active ? '· đang dùng' : ''}</span>
                  </div>
                  <div className="catalog-item-actions">
                    <button type="button" className="catalog-ghost-button" onClick={() => handleEditPolicy(policy)} disabled={saving}>
                      Sửa
                    </button>
                    <button type="button" onClick={() => handleActivatePolicy(policy, !policy.is_active)} disabled={saving}>
                      {policy.is_active ? 'Ngừng dùng' : 'Dùng phiên bản này'}
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </div>
          <EvaluatorVersionsPanel />
        </section>
      )}
    </main>
  );
}

export default CatalogAdminPage;

import { Link, useSearchParams } from 'react-router-dom';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faBookOpen, faArrowRight, faUpload } from '@fortawesome/free-solid-svg-icons';
import '../css/GeneratePage.css';
import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { JobEventPayload, v3Api } from '../api';
import { BlueprintPlanFormSchema, BlueprintPlanFormValues, QuestionTypeValues } from '../schemas';

import { GenerationPresets } from '../components/GenerationPresets';
import { useAuth } from '../AuthContext';

export function GeneratePage() {
  const {user}=useAuth();
  const [params, setParams] = useSearchParams();
  const qc=useQueryClient();
  const [uploadedId,setUploadedId]=useState('');
  const [uploadTab, setUploadTab] = useState(!params.has('source'));
  const [uploadJob,setUploadJob] = useState('');
  const [uploadProgress,setUploadProgress] = useState('');
  const [onePerType, setOnePerType] = useState(false);
  const subjectsQ = useQuery({ queryKey: ['v3-subjects'], queryFn: v3Api.listSubjects });
  const [planResult, setPlanResult] = useState<Record<string, unknown> | null>(null);
  const [activeJobId, setActiveJobId] = useState<string | null>(() => {
    const id = params.get('job');
    return id && /^[a-zA-Z0-9_-]{1,100}$/.test(id) ? id : null;
  });
  const [events, setEvents] = useState<JobEventPayload[]>([]);
  const [errorMsg, setErrorMsg] = useState<string>('');

  const { register, watch, setValue, getValues, handleSubmit, formState: { errors,isSubmitting } } = useForm<BlueprintPlanFormValues>({
    resolver: zodResolver(BlueprintPlanFormSchema) as never,
    defaultValues: {
      subject_id: params.get('subject') ?? '',
      document_version_id: '',
      total_questions: 3,
      language: 'vi',
      allowed_question_types: ['TYPE-01', 'TYPE-03', 'TYPE-04'],
      auto_evaluate: true,
      enable_refinement: true,
    },
  });

  const subjectId = watch('subject_id');
  const selectedTypes = watch('allowed_question_types') || [];

  useEffect(() => {
    if (!subjectId && subjectsQ.data?.items?.length) {
      setValue('subject_id', subjectsQ.data.items[0].id);
    }
  }, [subjectId, subjectsQ.data, setValue]);

  const docsQ = useQuery({
    queryKey: ['v3-documents', subjectId],
    queryFn: () => v3Api.listDocuments(subjectId),
    enabled: Boolean(subjectId),
  });

  useEffect(() => {
    const readyDoc = (docsQ.data?.items ?? []).find((d) => !d.is_revoked && d.parse_status === 'READY');
    const ready=docsQ.data?.items.filter(d=>!d.is_revoked&&d.parse_status==='READY')??[];
    const desired=uploadedId||getValues('document_version_id')||params.get('source');
    const preferred=ready.find(d=>d.document_version_id===desired);
    if(uploadedId&&!preferred){
      setValue('document_version_id','');
      return;
    }
    setValue('document_version_id', preferred?.document_version_id ?? readyDoc?.document_version_id ?? '');
  }, [docsQ.data, setValue, params,uploadedId,getValues]);

  useEffect(() => {
    if (!activeJobId) return;
    return v3Api.subscribeJobEvents(activeJobId, (ev) => {
      setEvents((prev) => [...prev, ev]);
      if(ev.is_terminal)void qc.invalidateQueries({queryKey:['v3-questions']});
    }, () => {
      setErrorMsg('Không thể theo dõi tác vụ. Hãy kiểm tra phiên đăng nhập và quyền truy cập.');
      setActiveJobId(null);
    });
  }, [activeJobId,qc]);

  const toggleType = (qt: (typeof QuestionTypeValues)[number]) => {
    const next = selectedTypes.includes(qt) ? selectedTypes.filter((x) => x !== qt) : [...selectedTypes, qt];
    setValue('allowed_question_types', next,{shouldValidate:true});
  };

  const onSolveAndGenerate = async (values: BlueprintPlanFormValues) => {
    setErrorMsg('');
    if(uploadTab){
      setErrorMsg('Hãy tải tài liệu mới hoặc chuyển sang chọn tài liệu đã xử lý.');
      return;
    }
    setActiveJobId(null);
    setPlanResult(null);
    setEvents([]);
    setParams({subject:values.subject_id,source:values.document_version_id},{replace:true});
    try {
      const plan = await v3Api.createGenerationPlan({
        subject_id: values.subject_id,
        document_version_id: values.document_version_id,
        total_questions: onePerType ? values.allowed_question_types.length : values.total_questions,
        ...(onePerType ? { type_quotas: Object.fromEntries(values.allowed_question_types.map(t => [t, 1])) } : {}),
        allowed_question_types: values.allowed_question_types,
      });
      setPlanResult(plan);
      if (plan.status === 'INFEASIBLE') {
        setErrorMsg(`Blueprint INFEASIBLE: ${(plan.conflicting_constraints || []).join('; ')}`);
        return;
      }
      const job = await v3Api.enqueueGenerationJob({
        plan_id: plan.plan_id,
        language: values.language,
        auto_evaluate: values.auto_evaluate,
        enable_refinement: values.enable_refinement,
      });
      setActiveJobId(job.job_id);
      setParams({subject:values.subject_id,source:values.document_version_id,job:job.job_id},{replace:true});
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Lỗi lập kế hoạch / sinh câu hỏi');
    }
  };


  const source = watch('document_version_id');
  const running = Boolean(activeJobId && !events.some(e=>e.is_terminal));
  const busy = running || isSubmitting || Boolean(uploadJob) || uploadProgress==='Đang tải lên...';
  const currentEvent = events[events.length-1];
  const summary = currentEvent?.is_terminal ? currentEvent.payload?.result as {
    requested_count?:number;generated_count?:number;outcomes?:Array<{question_type:string;status:string}>;
  }|undefined : undefined;
  const missing = (summary?.outcomes??[]).filter(o=>!['GENERATED_DRAFT','IDEMPOTENT_SKIP_EXISTING'].includes(o.status));
  const questions = useQuery({queryKey:['v3-questions',subjectId,activeJobId],enabled:Boolean(activeJobId && subjectId && source),
    queryFn:()=>v3Api.listQuestions(subjectId),refetchInterval:running?5000:false});
  const drafts = (questions.data?.items??[]).filter(q=>q.document_version_id===source);
  const refresh=docsQ.refetch;
  useEffect(()=>{
    if(!uploadJob)return;
    let disposed=false;
    const close=v3Api.subscribeJobEvents(uploadJob,e=>{
      setUploadProgress(e.stage+' '+e.progress_pct+'%');
      if(e.is_terminal){
        void refresh().then(result=>{
          if(disposed)return;
          setUploadJob('');
          if(result.data?.items.some(d=>d.document_version_id===uploadedId&&!d.is_revoked&&d.parse_status==='READY')){
            setUploadTab(false);
          }else{
            setErrorMsg('Tài liệu mới chưa sẵn sàng. Hãy kiểm tra kết quả trong kho tài liệu.');
          }
        });
      }
    },()=>{
      setUploadJob('');
      setErrorMsg('Không thể theo dõi tác vụ. Hãy kiểm tra quyền truy cập và kho tài liệu.');
    });
    return ()=>{disposed=true;close();};
  },[uploadJob,refresh,uploadedId]);
  async function upload(file?:File) {
    if (!file || busy) return;
    if (!subjectId) {setErrorMsg('Vui lòng chọn học phần trước khi tải tệp.');return;}
    try {
      setErrorMsg('');setUploadProgress('Đang tải lên...');
      const result = await v3Api.uploadDocument(subjectId,file);
      setUploadedId(result.document_version_id);
      setUploadJob(result.job_id);
    } catch(e) { setErrorMsg(e instanceof Error?e.message:'Lỗi tải tệp');setUploadProgress(''); }
  }
  return (
    <main className="generate-page">
      <section className="page-hero"><div className="container"><div className="page-hero-badge">RAG question studio</div>
        <h1 className="page-hero-title">Trình sinh câu hỏi bằng AI</h1>
        <p className="page-hero-desc">Chọn tài liệu, đặt ma trận Bloom và độ khó, rồi rà từng câu nháp kèm đáp án và dẫn chứng nguồn.</p>
        <Link to="/huong-dan" className="gen-help-link"><FontAwesomeIcon icon={faBookOpen}/> Hướng dẫn sinh câu hỏi</Link></div></section>
      <section className="gen-steps"><div className="container gen-steps-row">
        <div className={'gen-step '+(busy||source?'gen-step--active':'')}><span className="gen-step-num">1</span><span className="gen-step-label">Tải tài liệu</span></div>
        <div className="gen-step-line"/><div className={'gen-step '+(source&&!uploadTab?'gen-step--active':'')}><span className="gen-step-num">2</span><span className="gen-step-label">Cấu hình sinh câu hỏi</span></div>
        <div className="gen-step-line"/><div className={'gen-step '+(drafts.length?'gen-step--active':'')}><span className="gen-step-num">3</span><span className="gen-step-label">Xem trước &amp; duyệt</span></div>
      </div></section>
      <section className="gen-body">
        <div className="container gen-grid">
        <form className="gen-form-card" onSubmit={handleSubmit(onSolveAndGenerate)}>
          <div className="gen-panel-head"><div><span className="gen-panel-kicker">Thiết lập</span>
            <h2 className="gen-card-title">Nguồn và ma trận</h2></div>
            <span className="plan-total">{onePerType?selectedTypes.length:watch('total_questions')}/50 câu</span></div>
          {activeJobId && <div role="status" className={'gen-status '+(running?'':currentEvent?.stage==='COMPLETED'?'gen-status--done':'gen-status--warning')}>
            {running && <span className="gen-status-spinner" aria-hidden="true"/>}
            <div className="gen-status-text">
              <strong>{currentEvent ? currentEvent.stage+' · '+currentEvent.progress_pct+'%' : 'Đang kết nối tác vụ…'}</strong>
              {summary?.generated_count!==undefined && <span>Đã tạo {summary.generated_count}/{summary.requested_count??summary.outcomes?.length??'—'} câu nháp</span>}
              {missing.map((item,i)=><span key={i}>{item.question_type} · {item.status}</span>)}
              <span className="job-badge">Mã tác vụ {activeJobId}</span>
            </div>
          </div>}
          <div className="field-group">
          <span className="field-label">Tài liệu nguồn</span>
          <div className="source-mode-switch">
            <button type="button" aria-pressed={uploadTab} className={'source-mode-btn '+(uploadTab?'source-mode-btn--active':'')} disabled={busy} onClick={()=>setUploadTab(true)}>Tải tài liệu mới</button>
            <button type="button" aria-pressed={!uploadTab} className={'source-mode-btn '+(!uploadTab?'source-mode-btn--active':'')} disabled={busy} onClick={()=>{setUploadedId('');setUploadTab(false);}}>Chọn tài liệu đã xử lý</button>
          </div>
          {uploadTab && <label className={'upload-drop'+(uploadJob?' upload-drop--disabled':'')} onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();void upload(e.dataTransfer.files[0])}}>
            <FontAwesomeIcon icon={faUpload} className="upload-dropzone-icon"/>
            <span>Kéo thả hoặc chọn PDF, DOCX, Markdown, TXT</span>
            <span className="upload-hint">PDF được định tuyến theo từng trang · kiểm tra bản OCR trước khi sinh</span>
            <input aria-label="Chọn tệp" className="file-picker" disabled={busy} type="file" accept=".docx,.pdf,.txt,.md,.markdown" onChange={e=>{void upload(e.target.files?.[0]);e.target.value='';}}/>
          </label>}
          </div>
          {uploadProgress && <p role="status">{uploadProgress} · <Link to="/quan-ly-tai-lieu">Kiểm tra tài liệu</Link></p>}
          {user && <GenerationPresets key={user.user_id} owner={user.user_id} disabled={busy}
            setValue={setValue} getValues={getValues} onePerType={onePerType} setOnePerType={setOnePerType}/>}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label htmlFor="subject_id" className="field-label">Học phần</label>
              <select id="subject_id" disabled={busy} {...register('subject_id',{onChange:()=>{setUploadedId('');setUploadJob('');setUploadProgress('');}})} className="field-select">
                {(subjectsQ.data?.items ?? []).map((s) => (
                  <option key={s.id} value={s.id}>{s.code} — {s.name}</option>
                ))}
              </select>
            </div>
            {!uploadTab && <div>
              <label htmlFor="document_version_id" className="field-label">Phiên bản học liệu READY</label>
              <select id="document_version_id" disabled={busy} {...register('document_version_id')} className="field-select">
                {(docsQ.data?.items ?? []).filter((d) => !d.is_revoked && d.parse_status === 'READY').map((d) => (
                  <option key={d.document_version_id} value={d.document_version_id}>
                    {d.file_name} ({d.document_version_id})
                  </option>
                ))}
              </select>
            </div>}
            <div>
              <label htmlFor="total_questions" className="field-label">Số lượng câu</label>
              <input id="total_questions" aria-label="Tổng số câu" readOnly={onePerType} type="number" min={1} max={50} {...register('total_questions')} className="field-input" />
            </div>
            <div>
              <label htmlFor="language" className="field-label">Ngôn ngữ</label>
              <select id="language" {...register('language')} className="field-select">
                <option value="vi">Tiếng Việt (vi)</option>
                <option value="en">English (en)</option>
              </select>
            </div>
          </div>

          <div>
            <div className="text-xs font-semibold text-slate-600 mb-2">7 dạng câu hỏi chuẩn hóa (QTI / V3):</div>
            <div className="flex flex-wrap gap-2">
              {QuestionTypeValues.map((qt) => (
                <button
                  key={qt}
                  type="button"
                  aria-pressed={selectedTypes.includes(qt)}
                  onClick={() => toggleType(qt)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold border ${
                    selectedTypes.includes(qt) ? 'bg-blue-700 text-white border-blue-700' : 'bg-white text-slate-700 border-slate-300'
                  }`}
                >
                  {qt}
                </button>
              ))}
            </div>
            {errors.allowed_question_types && <p className="mt-1 text-xs text-red-600">{errors.allowed_question_types.message}</p>}
          </div>

          <div className="flex flex-wrap gap-6 text-sm">
            <label className="flex items-center gap-2">
              <input type="checkbox" {...register('auto_evaluate')} />
              Tự động kiểm định độc lập bằng Model B (gemma3:4b) + QQAF 71
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" {...register('enable_refinement')} />
              Bật tự sửa có mục tiêu tối đa 2 vòng (tạo phiên bản bất biến mới)
            </label>
          </div>

          {errorMsg && <div role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{errorMsg}</div>}

          <label className="block text-sm">
            <input type="checkbox" checked={onePerType} onChange={e => setOnePerType(e.target.checked)} />
            {' '}Mỗi dạng đã chọn một câu ({selectedTypes.length} câu)
          </label>
          {(errors.subject_id||errors.document_version_id)&&<p role="alert">Chọn học phần và tài liệu đã xử lý.</p>}
          <button type="submit" disabled={busy} aria-label="Giải CP-SAT và sinh câu hỏi" className="btn btn--primary">
            Sinh câu hỏi
          </button>
        </form>

          <div className="gen-preview-card">
            <div className="gen-card-title-row"><div><span className="gen-panel-kicker">Kết quả</span><h2 className="gen-card-title">Bảng nháp câu hỏi</h2></div>
              <div className="gen-preview-actions"><Link className="gen-bank-link" to="/quan-ly">Quản lý câu hỏi <FontAwesomeIcon icon={faArrowRight}/></Link><span className="gen-preview-count">{drafts.length} câu hỏi</span></div>
            </div>
      {(planResult || activeJobId) && (
        <details className="qb-detail">
          <summary>Chi tiết ma trận và tiến độ</summary>
          {planResult && <div className="font-bold text-slate-900">
            Kết quả CP-SAT: {String(planResult.status)} ({String(planResult.solver_backend)}) — {String(planResult.allocated_total)} vị trí
          </div>}
          {events.length > 0 && (
            <div tabIndex={0} role="log" aria-label="Tiến độ tạo câu hỏi" className="mt-3 rounded-lg bg-slate-900 p-3 font-mono text-xs text-emerald-300 space-y-1 max-h-60 overflow-y-auto">
              {events.map((ev) => (
                <div key={ev.event_id}>
                  [{ev.transport==='poll'?'HTTP':'SSE'} #{ev.event_id}] {ev.stage} ({ev.progress_pct}%) — {ev.event_type}
                </div>
              ))}
            </div>
          )}
        </details>
      )}

            {drafts.length ? <><p>Các câu từ phiên bản tài liệu này</p>{drafts.map(q=><article className="card" key={q.question_id}><strong>{q.question_type}</strong>
              <p>{q.stem}</p><Link to={'/kiem-duyet?q='+q.question_id}>Xem chi tiết · {q.lifecycle_status}</Link></article>)}</> :
              <div className="gen-preview-empty"><p>Chưa có câu hỏi nháp.</p><span>Tải tài liệu, cấu hình và bấm sinh câu hỏi để xem kết quả tại đây.</span></div>}
          </div>
        </div>
      </section>
    </main>
  );
}

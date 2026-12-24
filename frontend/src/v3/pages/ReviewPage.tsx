import {QuestionPreview} from '../components/QuestionPreview';
import {useSearchParams} from 'react-router-dom';
import '../css/ReviewQueuePage.css';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { v3Api } from '../api';
import { useAuth } from '../AuthContext';
import { HumanReviewFormSchema, HumanReviewFormValues } from '../schemas';

const CHECKLIST_LABELS: Array<{ key: keyof HumanReviewFormValues['checklist']; label: string }> = [
  { key: 'verified_correct_answer', label: '1. Đã xác minh đáp án đúng hoàn toàn chính xác' },
  { key: 'verified_source_evidence', label: '2. Đã xác minh bằng chứng bám sát học liệu nguồn' },
  { key: 'verified_unambiguous_stem', label: '3. Thân câu hỏi rõ ràng, không mơ hồ hay lộ đáp án' },
  { key: 'verified_options_and_distractors', label: '4. Các lựa chọn & đáp án nhiễu hợp lý, đồng nhất' },
  { key: 'verified_clo_alignment', label: '5. Phù hợp chuẩn đầu ra học phần (Official CLO)' },
  { key: 'verified_bloom_and_predicted_difficulty', label: '6. Khớp cấp độ Bloom thực chất & độ khó dự kiến' },
  { key: 'approved_for_designated_scope', label: '7. Đủ tiêu chuẩn đưa vào Ngân hàng câu hỏi chính thức' },
];

const EMPTY_CHECKLIST: HumanReviewFormValues['checklist'] = {
  verified_correct_answer: false,
  verified_source_evidence: false,
  verified_unambiguous_stem: false,
  verified_options_and_distractors: false,
  verified_clo_alignment: false,
  verified_bloom_and_predicted_difficulty: false,
  approved_for_designated_scope: false,
};

export function ReviewPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [params] = useSearchParams();
  const [selectedQid, setSelectedQid] = useState<string | null>(params.get('q'));
  const [search,setSearch] = useState('');
  const [subject,setSubject] = useState('');
  const [status,setStatus] = useState('');
  const [tab,setTab]=useState(0);
  const [advanced,setAdvanced]=useState(false);
  const [from,setFrom]=useState('');
  const [until,setUntil]=useState('');
  const [language,setLanguage]=useState('');
  const [type,setType]=useState('');
  const [bloom,setBloom]=useState('');
  const [myItems,setMyItems]=useState(false);
  const extraFilters=[language,type,bloom,myItems].filter(Boolean).length;
  function clearFilters() {
    setSearch('');setSubject('');setStatus('');setFrom('');setUntil('');
    setLanguage('');setType('');setBloom('');setMyItems(false);
  }
  const subjects=useQuery({queryKey:['v3-subjects'],queryFn:v3Api.listSubjects});
  const [msg, setMsg] = useState<string>('');
  const [editStem, setEditStem] = useState<string>('');
  const [showEditBox, setShowEditBox] = useState<boolean>(false);
  const [showAll71, setShowAll71] = useState<boolean>(false);

  const listQ = useQuery({ queryKey: ['v3-questions'], queryFn: () => v3Api.listQuestions(), refetchInterval: 6000 });
  const detailQ = useQuery({
    queryKey: ['v3-question-detail', selectedQid],
    queryFn: () => v3Api.getQuestionDetail(selectedQid!),
    enabled: Boolean(selectedQid),
  });

  const { register, handleSubmit, reset, formState: { errors } } = useForm<HumanReviewFormValues>({
    resolver: zodResolver(HumanReviewFormSchema),
    defaultValues: {
      decision: 'APPROVE',
      checklist: { ...EMPTY_CHECKLIST },
      comment: '',
      rejection_reason: '',
    },
  });

  const detail = detailQ.data as Record<string, unknown> | undefined;
  const currentPayload = detail?.current_payload as Record<string, unknown> | undefined;
  const evals = (detail?.evaluations as Array<Record<string, unknown>> | undefined) ?? [];
  const versions = (detail?.versions as Array<Record<string, unknown>> | undefined) ?? [];
  const latestEval = evals.find((run) => run.question_version_id === detail?.current_version_id);
  const curVersionRow = versions.find((v) => v.version_id === detail?.current_version_id);

  const handleClaim = async () => {
    if (!selectedQid || !detail) return;
    setMsg('');
    try {
      await v3Api.claimReview(selectedQid, Number(detail.lock_version));
      setMsg('Đã nhận kiểm duyệt (HUMAN_REVIEWING). Vui lòng xác nhận đủ 7/7 tiêu chí.');
      reset({ decision: 'APPROVE', checklist: { ...EMPTY_CHECKLIST }, comment: '', rejection_reason: '' });
      void qc.invalidateQueries({ queryKey: ['v3-question-detail', selectedQid] });
      void qc.invalidateQueries({ queryKey: ['v3-questions'] });
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Nhận kiểm duyệt thất bại');
    }
  };

  const onSubmitReview = async (values: HumanReviewFormValues) => {
    if (!selectedQid || !detail || !curVersionRow) return;
    setMsg('');
    try {
      const res = await v3Api.submitReviewDecision(selectedQid, {
        expected_lock_version: Number(detail.lock_version),
        expected_version_number: Number(curVersionRow.version_number),
        decision: values.decision,
        checklist: values.checklist,
        comment: values.comment,
        rejection_reason: values.rejection_reason || undefined,
      });
      setMsg(`Kết quả kiểm duyệt: ${String(res.lifecycle_status)} (bank=${String(res.bank_status)})`);
      void qc.invalidateQueries({ queryKey: ['v3-question-detail', selectedQid] });
      void qc.invalidateQueries({ queryKey: ['v3-questions'] });
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Gửi quyết định thất bại');
    }
  };

  const handleReEvaluate = async () => {
    if (!selectedQid) return;
    setMsg('');
    try {
      const res = await v3Api.enqueueEvaluation(selectedQid, true);
      setMsg(`Đã xếp hàng kiểm định lại bằng Model B (HTTP 202): job=${res.job_id}`);
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Lỗi xếp hàng kiểm định');
    }
  };

  const handleSaveHumanRevision = async () => {
    if (!selectedQid || !detail || !currentPayload || editStem.trim().length < 5) return;
    setMsg('');
    try {
      const updated = { ...currentPayload, stem: editStem.trim() };
      const res = await v3Api.createRevision(selectedQid, Number(detail.lock_version), updated);
      setMsg(`Đã tạo phiên bản bất biến mới v${String(res.version_number)} ở trạng thái DRAFT (phải qua AI Evaluation + Human Review lại).`);
      setShowEditBox(false);
      void qc.invalidateQueries({ queryKey: ['v3-question-detail', selectedQid] });
      void qc.invalidateQueries({ queryKey: ['v3-questions'] });
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Lưu phiên bản mới thất bại');
    }
  };

  const handleArchive = async () => {
    if (!selectedQid) return;
    setMsg('');
    try {
      const res = await v3Api.archiveQuestion(selectedQid);
      setMsg(`Đã lưu trữ (ARCHIVED) câu hỏi ${res.question_id}; đề thi lịch sử vẫn giữ nguyên snapshot.`);
      void qc.invalidateQueries({ queryKey: ['v3-question-detail', selectedQid] });
      void qc.invalidateQueries({ queryKey: ['v3-questions'] });
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Lưu trữ thất bại');
    }
  };


  const canEdit = user?.role==='TEACHER' && !!detail && (detail.author_user_id===user.user_id ||
    user.subject_memberships[String(detail.subject_id)]==='PHU_TRACH');
  const all=(listQ.data?.items??[]).filter(q=>!subject||q.subject_id===subject);
  const stages=[...new Set(all.map(q=>q.lifecycle_status))];
  const filtered=all.filter(q=>(!status||q.lifecycle_status===status)
    && (!tab|| (tab===1 ? Boolean(q.approved_version_id) : q.evaluation_decision!==null))
    && (!language||q.language===language) && (!type||q.question_type===type)
    && (!bloom||String(q.bloom)===bloom) && (!myItems||q.author_user_id===user?.user_id)
    && (!from||new Date(q.created_at).toLocaleDateString('sv-SE')>=from)
    && (!until||new Date(q.created_at).toLocaleDateString('sv-SE')<=until)
    && (q.question_id+' '+q.stem).toLocaleLowerCase().includes(search.trim().toLocaleLowerCase()));
  const empty=!selectedQid&&!filtered.length;
  return (
  <main className="review-page">
    <section className="review-toolbar">
      <div className="review-toolbar__title"><span>Hàng đợi kiểm duyệt</span><h1>Kiểm duyệt câu hỏi</h1></div>
      <button className="btn btn--outline" onClick={()=>void listQ.refetch()}>Làm mới</button>
    </section>
    <nav className="review-workspace-tabs" aria-label="Khu vực người duyệt">
      {['Hàng cần duyệt','Đã xử lý','Kết quả kiểm định AI'].map((name,i)=>
        <button key={name} className={tab===i?'is-active':''} aria-pressed={tab===i} onClick={()=>{setTab(i);setStatus('');}}>{name}</button>)}
    </nav>
    <section className="review-summary">
      {[['Chờ duyệt','AI_VERIFIED'],['Đang duyệt','HUMAN_REVIEWING'],['Bản nháp','DRAFT'],['Cần sửa','NEEDS_REVISION'],['Đã duyệt','COMPLETE']].map(([label,key])=>
        <button key={key} onClick={()=>{setTab(0);setStatus(key===status?'':key);}} aria-pressed={status===key}>
          <b>{all.filter(q=>q.lifecycle_status===key).length}</b><span>{label}</span>
        </button>)}
    </section>
    <div className={empty?'review-layout review-layout--empty':'review-layout'}>
      <div className="review-list-panel">
        <div className="review-filters">
          <div className="review-filter-primary">
          <input type="search" aria-label="Tìm nội dung" placeholder="Tìm mã hoặc nội dung câu hỏi..." value={search} onChange={e=>setSearch(e.target.value)}/>
          <select aria-label="Học phần" value={subject} onChange={e=>{setSubject(e.target.value);setStatus('');}}>
            <option value="">Tất cả học phần</option>{subjects.data?.items.map(s=><option value={s.id} key={s.id}>{s.name}</option>)}
          </select>
          <select aria-label="Trạng thái" value={status} onChange={e=>setStatus(e.target.value)}>
            <option value="">Tất cả trạng thái</option>{[...new Set([...stages,status])].filter(Boolean).map(i=><option key={i}>{i}</option>)}
          </select>
          <button type="button" aria-expanded={advanced} className={advanced||extraFilters?'is-active':''}
            onClick={()=>setAdvanced(!advanced)}>Bộ lọc nâng cao{extraFilters?' ('+extraFilters+')':''}</button>
          </div>
          <div className="review-date-range">
            <span>Ngày tạo</span>
            <label>Từ<input type="date" value={from} max={until||undefined} onChange={e=>setFrom(e.target.value)}/></label>
            <label>Đến<input type="date" value={until} min={from||undefined} onChange={e=>setUntil(e.target.value)}/></label>
          </div>
          {advanced&&<div className="review-filter-advanced">
            <select aria-label="Ngôn ngữ" value={language} onChange={e=>setLanguage(e.target.value)}>
              <option value="">Tất cả ngôn ngữ</option><option value="vi">Tiếng Việt</option><option value="en">Tiếng Anh</option>
            </select>
            <select aria-label="Dạng câu hỏi" value={type} onChange={e=>setType(e.target.value)}>
              <option value="">Tất cả dạng câu</option>
              {Array.from({length:7},(_,i)=><option key={i}>{'TYPE-0'+(i+1)}</option>)}
            </select>
            <select aria-label="Mức Bloom" value={bloom} onChange={e=>setBloom(e.target.value)}>
              <option value="">Tất cả mức Bloom</option>
              {Array.from({length:6},(_,i)=><option value={i+1} key={i}>Mức {i+1}</option>)}
            </select>
            <label className="review-filter-toggle"><input type="checkbox" checked={myItems}
              onChange={e=>setMyItems(e.target.checked)}/>Câu của tôi</label>
          </div>}
          {(search||status||subject||from||until||extraFilters>0)&&
            <button type="button" className="review-filter-reset" onClick={clearFilters}>Xóa bộ lọc</button>}
        </div>
        {listQ.isError?<p role="alert">Không tải được hàng đợi.</p>:!filtered.length&&
          <p className="review-empty" role="status">{listQ.isPending?'Đang tải...':'Chưa có câu hỏi cần xử lý'}</p>}
        <div className="space-y-2 max-h-[75vh] overflow-y-auto">
          {filtered.map((q) => (
            <button
              key={q.question_id}
              type="button"
              onClick={() => {
                setSelectedQid(q.question_id); setShowEditBox(false); reset();
                setMsg('');
              }}
              className={`w-full text-left rounded-lg border p-3 transition ${
                selectedQid === q.question_id ? 'border-blue-600 bg-blue-50' : 'border-slate-200 hover:bg-slate-50'
              }`}
            >
              <div className="flex items-center justify-between text-xs">
                <span className="font-mono font-semibold text-blue-700">
                  {q.question_type} · v{q.version_number}
                </span>
                <span className="rounded bg-slate-200 px-1.5 py-0.5 font-semibold">{q.lifecycle_status}</span>
              </div>
              <div className="mt-1 line-clamp-2 text-sm text-slate-800">{q.stem}</div>
              <div className="mt-1 flex items-center justify-between text-xs text-slate-500">
                <span>QQAF: {q.weighted_score !== null ? q.weighted_score.toFixed(2) : '—'}</span>
                <span>Gate: {q.hard_gate_passed === null ? '—' : q.hard_gate_passed ? 'PASS' : 'BLOCKED'}</span>
              </div>
            </button>
          ))}
        </div>
      </div>
      {!empty && (
      <div className="lg:col-span-7 space-y-4">
        {detailQ.isError ? <p role="alert">Không thể mở phiên bản này. Hãy kiểm tra quyền truy cập và nguồn tài liệu.</p> : !detail ? (
          <div className="rounded-xl bg-white p-8 text-center text-sm text-slate-500 border border-slate-200">
            Chọn một câu hỏi bên trái để xem báo cáo kiểm định QQAF 71 tiêu chí, Blind Solver và lịch sử phiên bản bất biến.
          </div>
        ) : (
          <>
            <div className="rounded-xl bg-white p-5 shadow-sm border border-slate-200 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono text-xs text-slate-500">{String(detail.question_id)}</span>
                  <h2 className="text-base font-bold text-slate-900">{String(currentPayload?.stem ?? '')}</h2>
                </div>
                <div className="flex flex-wrap gap-2">
                  {canEdit && (
                    <>
                      <button
                        type="button"
                        onClick={() => {
                          setEditStem(String(currentPayload?.stem ?? ''));
                          setShowEditBox((prev) => !prev);
                        }}
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold hover:bg-slate-50"
                      >
                        Chỉnh sửa (tạo v+1 DRAFT)
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleReEvaluate()}
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold hover:bg-slate-50"
                      >
                        Chạy lại Model B + Sửa
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleArchive()}
                        className="rounded-lg border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50"
                      >
                        Lưu trữ
                      </button>
                    </>
                  )}
                  {user?.role === 'TEACHER' && curVersionRow?.lifecycle_status === 'AI_VERIFIED' && (
                    <button
                      type="button"
                      onClick={() => void handleClaim()}
                      className="rounded-lg bg-blue-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-800"
                    >
                      Nhận kiểm duyệt (Claim)
                    </button>
                  )}
                </div>
              </div>

              {msg && <div className="rounded-lg bg-blue-50 p-3 text-xs font-medium text-blue-800">{msg}</div>}

              {showEditBox && (
                <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 space-y-2">
                  <div className="text-xs font-semibold text-amber-900">
                    Chỉnh sửa nội dung thân câu hỏi (Tạo phiên bản bất biến mới v+1 DRAFT — bắt buộc kiểm định AI lại):
                  </div>
                  <textarea
                    aria-label="Chỉnh sửa nội dung thân câu hỏi" rows={3}
                    value={editStem}
                    onChange={(e) => setEditStem(e.target.value)}
                    className="w-full rounded border border-amber-300 bg-white p-2 text-xs"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => void handleSaveHumanRevision()}
                      className="rounded bg-amber-700 px-3 py-1 text-xs font-semibold text-white hover:bg-amber-800"
                    >
                      Lưu phiên bản v+1 DRAFT
                    </button>
                    <button
                      type="button"
                      onClick={() => setShowEditBox(false)}
                      className="rounded border border-slate-300 bg-white px-3 py-1 text-xs"
                    >
                      Hủy
                    </button>
                  </div>
                </div>
              )}

              {currentPayload&&<QuestionPreview question={currentPayload}/>}

              <div>
                <div className="text-xs font-bold uppercase text-slate-500">Lịch sử phiên bản bất biến ({versions.length})</div>
                {evals.filter((run) => run.question_version_id !== detail?.current_version_id).map((run) => (
                  <p key={String(run.evaluation_run_id)} className="text-xs text-slate-600">
                    Kiểm định lịch sử · {String(run.question_version_id)} · {String(run.rubric_version_id)} · {String(run.decision)}
                  </p>
                ))}
                <ul className="mt-1 space-y-1 text-xs font-mono">
                  {versions.map((v) => (
                    <li key={String(v.version_id)}>
                      v{String(v.version_number)} [{String(v.lifecycle_status)}] ({String(v.origin_type)}) — sha256:{String(v.content_sha256).slice(0, 14)}
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            {latestEval && (
              <div className="rounded-xl bg-white p-5 shadow-sm border border-slate-200 space-y-3 text-sm">
                <div className="flex items-center justify-between">
                  <h3 className="font-bold text-slate-900">Báo cáo {String(latestEval.rubric_version_id)} (Model B: {String(latestEval.evaluator_model)})</h3>
                  <span className={`rounded px-2 py-0.5 text-xs font-bold ${latestEval.hard_gate_passed ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'}`}>
                    {String(latestEval.decision)} ({String(latestEval.weighted_score ?? 'N/A')})
                  </span>
                </div>
                <div className="text-xs text-slate-600">
                  Blind Solver đồng thuận: <strong>{String(latestEval.blind_agrees)}</strong> | Blockers:{' '}
                  <span className="font-mono text-red-700">{JSON.stringify(latestEval.hard_gate_blockers)}</span>
                </div>
                {Boolean(latestEval.evidence_report) && (
                  <div className="rounded bg-slate-50 p-2.5 text-xs font-mono text-slate-700">
                    Semantic Evidence: entailment=<strong>{String((latestEval.evidence_report as Record<string, unknown>).entailment ?? 'N/A')}</strong> ·
                    contradiction=<strong>{String((latestEval.evidence_report as Record<string, unknown>).contradiction ?? 'N/A')}</strong> ·
                    sufficiency=<strong>{String((latestEval.evidence_report as Record<string, unknown>).sufficiency ?? 'N/A')}</strong> ·
                    method={String((latestEval.evidence_report as Record<string, unknown>).verifier_method ?? 'N/A')}
                  </div>
                )}
                <div>
                  <button
                    type="button"
                    onClick={() => setShowAll71((prev) => !prev)}
                    className="text-xs font-semibold text-blue-700 hover:underline"
                  >
                    {showAll71
                      ? 'Thu gọn bảng 71 tiêu chí QQAF'
                      : `Xem chi tiết ${Array.isArray(latestEval.criteria) ? latestEval.criteria.length : 0} tiêu chí QQAF`}
                  </button>
                  {showAll71 && Array.isArray(latestEval.criteria) && (
                    <div className="mt-2 max-h-64 overflow-y-auto rounded border border-slate-200">
                      <table className="min-w-full text-left text-xs">
                        <thead className="bg-slate-100 text-slate-600">
                          <tr>
                            <th className="p-1.5">ID</th>
                            <th className="p-1.5">Verdict</th>
                            <th className="p-1.5">Score</th>
                            <th className="p-1.5">Severity</th>
                            <th className="p-1.5">Stage</th>
                            <th className="p-1.5">Reason</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 font-mono">
                          {(latestEval.criteria as Array<Record<string, unknown>>).map((c) => (
                            <tr key={String(c.criterion_id)}>
                              <td className="p-1.5 font-bold">{String(c.criterion_id)}<br />{String(c.name ?? '')}</td>
                              <td className="p-1.5">{String(c.verdict)}</td>
                              <td className="p-1.5">{String(c.ordinal_score ?? '—')}</td>
                              <td className="p-1.5">{String(c.severity)}</td>
                              <td className="p-1.5">{String(c.stage)}</td>
                              <td className="p-1.5 font-sans">{String(c.reason ?? '')}
                        <div className="text-xs text-slate-600">{Array.isArray(c.evidence_refs) && c.evidence_refs.join(', ')}
                          {c.validator != null && <details><summary>Kiểm tra tất định</summary>
                            <code className="break-all">{JSON.stringify(c.validator)}</code></details>}</div>
                        {Boolean(c.remediation) && <div>{String(c.remediation)}</div>}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>
            )}

            {user?.role === 'TEACHER' && curVersionRow?.lifecycle_status === 'HUMAN_REVIEWING' && (
              <form onSubmit={handleSubmit(onSubmitReview)} className="rounded-xl bg-white p-5 shadow-sm border border-blue-200 space-y-3">
                <h3 className="font-bold text-slate-900">Biểu mẫu Phê duyệt Giảng viên (7/7 Checklist bắt buộc, mặc định chưa tick)</h3>
                <div className="space-y-2">
                  {CHECKLIST_LABELS.map((item) => (
                    <label key={item.key} className="flex items-start gap-2 text-sm">
                      <input type="checkbox" {...register(`checklist.${item.key}`)} className="mt-1" />
                      <span>{item.label}</span>
                    </label>
                  ))}
                </div>
                {errors.checklist && <p className="text-xs text-red-600">{String(errors.checklist.message)}</p>}
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  <div>
                    <label htmlFor="decision" className="block text-xs font-semibold text-slate-600">Quyết định</label>
                    <select id="decision" {...register('decision')} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                      <option value="APPROVE">APPROVE → COMPLETE (Ngân hàng chính thức)</option>
                      <option value="REQUEST_REVISION">REQUEST_REVISION (Yêu cầu chỉnh sửa)</option>
                      <option value="REJECT">REJECT (Từ chối)</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="reason" className="block text-xs font-semibold text-slate-600">Lý do từ chối / nhận xét</label>
                    <input id="reason" type="text" {...register('rejection_reason')} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                    {errors.rejection_reason && <p className="text-xs text-red-600">{errors.rejection_reason.message}</p>}
                  </div>
                </div>
                <button type="submit" className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800">
                  Xác nhận quyết định (Optimistic Lock v{String(detail.lock_version)})
                </button>
              </form>
            )}
          </>
        )}
      </div>
      )}
    </div>
  </main>
  );
}

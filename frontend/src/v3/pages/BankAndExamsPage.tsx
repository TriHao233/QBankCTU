import '../css/ExamListPage.css';
import '../css/ExamBuilderPage.css';
import { Link, useParams, useNavigate, useLocation } from 'react-router-dom';
import {useAuth} from '../AuthContext';
import { Button } from '../components/ui/button';
import { useEffect, useRef, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { v3Api } from '../api';
import { ExamAssembleFormSchema, ExamAssembleFormValues } from '../schemas';

export function BankAndExamsPage() {
  const {examId}=useParams();
  const modal=useRef<HTMLDialogElement>(null);
  const initial=useLocation().state as {subject?:string;title?:string;count?:number}|null;
  const {user}=useAuth();
  const navigate=useNavigate();
  const detail=useQuery({queryKey:['v3-exam',examId],queryFn:()=>v3Api.getExamDetail(examId!),enabled:Boolean(examId&&examId!=='new')});
  const qc = useQueryClient();
  const subjectsQ = useQuery({ queryKey: ['v3-subjects'], queryFn: v3Api.listSubjects });
  const [subjectId, setSubjectId] = useState<string>(initial?.subject||'');
  const [selectedVariantByExam, setSelectedVariantByExam] = useState<Record<string, string>>({});
  const [exportPreview, setExportPreview] = useState<string>('');
  const [msg, setMsg] = useState<string>('');

  const { register, setValue, handleSubmit,formState:{errors,isSubmitting} } = useForm<ExamAssembleFormValues>({
    resolver: zodResolver(ExamAssembleFormSchema) as never,
    defaultValues: { subject_id: initial?.subject||'', title: initial?.title||'Đề thi', total_questions: initial?.count||1, variant_codes_csv: '101,102' },
  });

  useEffect(() => {
    if (examId && !subjectId && subjectsQ.data?.items?.length) {
      const first = subjectsQ.data.items[0].id;
      setSubjectId(first);
      setValue('subject_id', first);
    }
  }, [subjectId, subjectsQ.data, setValue, examId]);

  const bankQ = useQuery({
    queryKey: ['v3-bank', subjectId],
    queryFn: () => v3Api.listOfficialBank(subjectId || undefined),
    enabled: Boolean(subjectId),
  });
  const examsQ = useQuery({
    queryKey: ['v3-exams', subjectId],
    queryFn: () => v3Api.listExams(subjectId || undefined),
  });

  const onAssemble = async (values: ExamAssembleFormValues) => {
    setMsg('');
    try {
      const codes = values.variant_codes_csv.split(',').map((s) => s.trim()).filter(Boolean);
      const res = await v3Api.assembleExam({
        request: {
          exam_id: `exam_${Date.now().toString(36)}`,
          subject_id: values.subject_id,
          title: values.title,
          total_questions: values.total_questions,
        },
        variant_codes: codes.length ? codes : ['101', '102'],
      });
      setMsg(`Đã lập đề thi bất biến ${res.exam_id} (${res.snapshot_count} snapshots, ${res.variants.length} mã đề).`);
      navigate('/lam-de-thi');
      void qc.invalidateQueries({ queryKey: ['v3-exams'] });
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Lập đề thi thất bại');
    }
  };

  const handleExport = async (examId: string, fmt: string) => {
    setMsg('');
    try {
      const variantCode = selectedVariantByExam[examId] ?? examsQ.data?.items.find((e) => e.exam_id === examId)?.variant_codes[0] ?? 'BASE';
      const res = await v3Api.exportExam(examId, fmt, variantCode);
      if (res.download_url) {
        const dl = await v3Api.downloadExportBlob(res.download_url, res.filename || `${examId}_${variantCode}.${fmt.toLowerCase()}`);
        setMsg(
          `Đã xuất & tải tệp thật ${fmt} (Mã đề ${res.variant_code}): ${dl.filename} (${dl.size} bytes, sha256=${(res.sha256_hash ?? '').slice(0, 12)})`,
        );
      } else {
        setMsg(`Xuất ${fmt} (Mã đề ${res.variant_code}): status=${res.status}`);
      }
      setExportPreview(res.content || '');
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Xuất đề thất bại');
    }
  };

  const selector=(
          <select aria-label="Học phần"
            value={subjectId}
            onChange={(e) => {
              setSubjectId(e.target.value);
              setValue('subject_id', e.target.value);
            }}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          >
            {!examId&&<option value="">Tất cả học phần</option>}
        {(subjectsQ.data?.items ?? []).map((s) => (
              <option key={s.id} value={s.id}>{s.code} — {s.name}</option>
            ))}
          </select>
  );
  const rows=examsQ.data?.items??[];
  if(examId) return <main className="exam-builder-page">
    <section className="builder-hero"><div className="container">
      <Link to="/lam-de-thi" className="btn btn--outline">← Danh sách đề thi</Link>
      <h1 className="page-hero-title">{detail.data?.title||'Đề thi'}</h1>
    </div></section>
    <section className="builder-body"><div className="container builder-grid">
      <nav className="builder-steps" aria-label="Các bước lập đề">
        {['Thông tin đề thi','Câu hỏi','Mã đề','Xuất đề'].map((step,i)=>
          <button key={step} className={i===0?'builder-step builder-step--active':'builder-step'} onClick={()=>i===3?navigate('/lam-de-thi'):document.getElementById(['intro','question-count','variants'][i])?.scrollIntoView()}>{i+1}. {step}</button>)}
      </nav>
      <div className="builder-content card qb-form" id="intro">
        <section className="lifecycle-bar">{detail.data?.status||'Nháp'} · {detail.data?.items.length??0} câu</section>
        <h2 className="step-title">Thông tin đề thi</h2>
        {examId!=='new'&&detail.isPending?<p role="status">Đang tải đề thi...</p>:detail.data?.exam_id ? <>
          <p id="question-count">{detail.data.items.length} câu · {detail.data.total_score} điểm</p>
          <ol>{detail.data.items.map((item,i)=><li key={i}>{String((item.snapshot as {stem?:string}|undefined)?.stem??item.question_id??i+1)}</li>)}</ol>
          <p id="variants">Mã đề {detail.data.variants.map(v=>v.variant_code).join(', ')}</p>
        </> : detail.isError ? <p role="alert">Không thể mở đề thi.</p> : user?.role==='TEACHER' && <>
          <label className="field-group">Học phần{selector}</label>
          <p className="field-hint">Chỉ sử dụng câu hỏi đã duyệt, còn hiệu lực trong ngân hàng.</p>
          <p id="question-count">Có {bankQ.data?.count??0} câu hỏi sẵn sàng.</p>
          <form onSubmit={handleSubmit(onAssemble)} className="space-y-3">
          <div>
            <label htmlFor="title" className="field-label">Tiêu đề đề thi</label>
            <input id="title" type="text" {...register('title')} className="field-input" />
          </div>
          <div>
            <label htmlFor="total_questions" className="field-label">Số câu hỏi</label>
            <input id="total_questions" type="number" min={1} {...register('total_questions')} className="field-input" />
          </div>
          <div>
            <label id="variants" htmlFor="variant_codes_csv" className="field-label">Mã đề (cách nhau dấu phẩy)</label>
            <input id="variant_codes_csv" type="text" {...register('variant_codes_csv')} className="field-input" />
          </div>
        {Object.entries(errors).map(([field,error])=><p key={field} role="alert">{error.message}</p>)}
        {msg && <div className="rounded-lg bg-blue-50 p-3 text-sm text-blue-800">{msg}</div>}
        <button type="submit" disabled={isSubmitting} className="btn btn--primary">
          Lập đề thi bất biến
        </button>
      </form>
        </>}
      </div>
    </div></section>
  </main>;
  return <main className="exam-list-page">
    <section className="page-hero"><div className="container exam-hero-row">
      <div><div className="page-hero-badge">Làm đề thi</div><h1 className="page-hero-title">Danh sách đề thi</h1>
        <p className="page-hero-desc">Tạo đề thi trắc nghiệm hoàn chỉnh từ ngân hàng câu hỏi đã được duyệt, trộn mã đề và xuất PDF/DOCX theo chuẩn đề thi giấy.</p></div>
      {user?.role==='TEACHER'&&<button className="btn btn--primary" onClick={()=>modal.current?.showModal()}>+ Tạo đề thi mới</button>}
    </div></section>
    {user?.role==='TEACHER'&&<dialog ref={modal} aria-labelledby="exam-title">
      <form className="modal-card" onSubmit={e=>{
        e.preventDefault();
        const data=new FormData(e.currentTarget);
        modal.current?.close();
        navigate('/lam-de-thi/new',{state:{title:String(data.get('name')),subject:String(data.get('subject')),count:Number(data.get('count'))}});
      }}>
        <h2 className="profile-card-title" id="exam-title">Tạo đề thi mới</h2>
        <label className="field-group"><span className="field-label">Tên đề thi</span>
          <input name="name" className="field-input" defaultValue="Đề kiểm tra" maxLength={200} required/></label>
        <label className="field-group"><span className="field-label">Môn học/học phần</span>
          <select className="field-select" name="subject" key={subjectId} defaultValue={subjectId} required>
            <option value="">Chọn môn học</option>
            {subjectsQ.data?.items.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}
          </select></label>
        <label className="field-group"><span className="field-label">Số lượng câu hỏi</span>
          <input className="field-input" name="count" type="number" defaultValue={1} min={1} required/></label>
        <div className="modal-actions"><button type="button" className="btn btn--outline" onClick={()=>modal.current?.close()}>Hủy</button>
          <button type="submit" className="btn btn--primary">Tiếp tục</button></div>
      </form>
    </dialog>}
    <section className="exam-list-body"><div className="container">
      {subjectsQ.data?.items.length ? selector:null}
      {msg&&<p role="status">{msg}</p>}
      <div className="exam-grid">
      {examsQ.isError?<p role="alert">Không tải được đề thi.</p>:!rows.length&&
        <p className="empty-note">{examsQ.isPending?'Đang tải...':'Chưa có đề thi nào. Bấm “Tạo đề thi mới” để bắt đầu.'}</p>}
      
        {(examsQ.data?.items ?? []).map((ex) => (
        <div key={ex.exam_id} className="card exam-card">
            <div>
              <div className="font-bold text-slate-900">{ex.can_access_content?<Link to={'/lam-de-thi/'+ex.exam_id}>{ex.title}</Link>:ex.title}</div>
              <div className="text-xs font-mono text-slate-500">{ex.exam_id} · điểm: {ex.total_score}</div>
            </div>
            {ex.can_access_content?<div className="flex flex-wrap items-center gap-2">
              <select
                aria-label={`Chọn mã đề cho ${ex.exam_id}`}
                value={selectedVariantByExam[ex.exam_id] ?? ex.variant_codes[0] ?? 'BASE'}
                onChange={(e) => setSelectedVariantByExam((prev) => ({ ...prev, [ex.exam_id]: e.target.value }))}
                className="rounded border border-slate-300 px-2 py-1 text-xs font-mono"
              >
                {ex.variant_codes.map((code) => <option key={code} value={code}>Mã đề {code}</option>)}
                <option value="BASE">Bản gốc (BASE)</option>
              </select>
              {['PDF', 'DOCX', 'MOODLE_XML', 'MOODLE_GIFT', 'ANSWER_KEY'].map((fmt) => (
                <Button variant="outline"
                  key={fmt}
                  type="button"
                  onClick={() => void handleExport(ex.exam_id, fmt)}
                  className="rounded border border-slate-300 px-2.5 py-1 text-xs font-semibold hover:bg-slate-100"
                >
                  Tải {fmt}
                </Button>
              ))}
            </div>:<p className="field-hint">Chỉ chủ đề thi hoặc giảng viên phụ trách được xem và tải nội dung đề.</p>}
          </div>
        ))}
      </div>
        {exportPreview && (
          <pre className="max-h-64 overflow-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100">{exportPreview}</pre>
        )}
    </div></section>
  </main>;
}

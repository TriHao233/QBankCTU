import '../css/DocumentManagePage.css';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faMagnifyingGlass, faUpload } from '@fortawesome/free-solid-svg-icons';
import { Link } from 'react-router-dom';
import { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Button } from '../components/ui/button';
import { JobEventPayload, v3Api } from '../api';

import {useAuth} from '../AuthContext';
export function DocumentsPage() {
  const teacher=useAuth().user?.role==='TEACHER';
  const qc = useQueryClient();
  const [review, setReview] = useState<{
    id: string; fileName: string; sha256: string; transcript: string; pages: number[];
  } | null>(null);
  const [saving, setSaving] = useState(false);
  const subjectsQ = useQuery({ queryKey: ['v3-subjects'], queryFn: v3Api.listSubjects });
  const [subjectId, setSubjectId] = useState<string>('');
  const [file, setFile] = useState<File | null>(null);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [jobEvents, setJobEvents] = useState<JobEventPayload[]>([]);
  const [selectedDocVer, setSelectedDocVer] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string>('');

  useEffect(() => {
    if (!subjectId && subjectsQ.data?.items?.length) {
      setSubjectId(subjectsQ.data.items[0].id);
    }
  }, [subjectId, subjectsQ.data]);

  const docsQ = useQuery({
    queryKey: ['v3-documents'],
    queryFn: () => v3Api.listDocuments(),
  });

  const kmapQ = useQuery({
    queryKey: ['v3-kmap', selectedDocVer],
    queryFn: () => v3Api.getKnowledgeMap(selectedDocVer!),
    enabled: Boolean(selectedDocVer),
  });

  useEffect(() => {
    if (!activeJobId) return;
    const unsub = v3Api.subscribeJobEvents(activeJobId, (ev) => {
      setJobEvents((prev) => [...prev, ev]);
      if (ev.is_terminal) {
        void qc.invalidateQueries({ queryKey: ['v3-documents'] });
      }
    }, () => setStatusMsg('Không thể xem tác vụ. Hãy kiểm tra phiên đăng nhập và quyền truy cập.'));
    return unsub;
  }, [activeJobId, qc]);

  const handleUpload = async () => {
    if (!subjectId || !file) return;
    setStatusMsg('');
    setJobEvents([]);
    try {
      const res = await v3Api.uploadDocument(subjectId, file, file.name);
      setActiveJobId(res.job_id);
      setStatusMsg(`Đã xếp hàng xử lý bền vững (HTTP 202): job=${res.job_id}`);
      void qc.invalidateQueries({ queryKey: ['v3-documents'] });
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : 'Upload thất bại');
    }
  };

  const openTranscript = async (id: string, fileName: string) => {
    setReview(null);
    try {
      const data = await v3Api.getTranscript(id);
      setReview({ id, fileName, ...data });
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : 'Không thể mở bản trích xuất.');
    }
  };

  const handleRevoke = async (docVerId: string) => {
    const reason = window.prompt('Nhập lý do thu hồi phiên bản học liệu (>= 5 ký tự):', 'Nội dung học liệu đã lỗi thời');
    if (!reason || reason.trim().length < 5) return;
    try {
      const res = await v3Api.revokeDocumentVersion(docVerId, reason);
      setStatusMsg(`Đã thu hồi ${docVerId}; đình chỉ ${res.suspended_question_ids.length} câu hỏi ngân hàng.`);
      void qc.invalidateQueries({ queryKey: ['v3-documents'] });
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : 'Thu hồi thất bại');
    }
  };


  const [uploading, setUploading] = useState(new URLSearchParams(location.search).has('upload'));
  const [search,setSearch] = useState('');
  const [filter,setFilter] = useState('');
  const [state,setState] = useState('');
  const documents = docsQ.data?.items ?? [];
  const rows=documents.filter(d=>(!filter || filter===d.subject_id) &&
    (!state || (d.is_revoked?'REVOKED':d.parse_status)===state) &&
    (d.file_name+' '+d.title).toLocaleLowerCase().includes(search.trim().toLocaleLowerCase()));
  return (
    <div className="document-manage-page">
      <header className="document-manage-hero">
        <div><p className="document-manage-eyebrow">Thư viện học liệu</p>
          <h1>Quản lý tài liệu</h1><p>Quản lý tài liệu đã tải lên, nội dung OCR và phạm vi sử dụng giáo trình.</p>
        </div>
        {teacher&&<button type="button" className="document-primary-btn" aria-expanded={uploading} onClick={()=>setUploading(!uploading)}>
          <FontAwesomeIcon icon={faUpload}/> {uploading?'Đóng biểu mẫu':'Tải tài liệu mới'}
        </button>}
      </header>
      <section className="document-stats">
        <div><b>{documents.length}</b><span>Tài liệu thư viện</span></div>
        <div><b>{rows.filter(d=>!d.is_revoked&&d.parse_status==='READY').length}</b><span>Sẵn sàng trên trang này</span></div>
        <div><b>{subjectsQ.data?.items.length ?? 0}</b><span>Học phần đang dùng</span></div>
      </section>
      <section className="document-toolbar">
        <form onSubmit={e=>e.preventDefault()}><FontAwesomeIcon icon={faMagnifyingGlass}/>
          <input aria-label="Tìm tài liệu" value={search} onChange={e=>setSearch(e.target.value)}
            placeholder="Tìm theo tên tài liệu hoặc tên file gốc (nhấn Enter hoặc Tìm)"/>
          <button className="document-search-btn">Tìm</button></form>
        <select aria-label="Lọc học phần" value={filter} onChange={e=>setFilter(e.target.value)}>
          <option value="">Tất cả học phần</option>{subjectsQ.data?.items.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}
        </select>
        <select aria-label="Lọc trạng thái" value={state} onChange={e=>setState(e.target.value)}>
          <option value="">Tất cả trạng thái</option>
          {['READY','NEEDS_REVIEW','FAILED','REVOKED'].map(s=><option key={s}>{s}</option>)}
        </select>
      </section>
      {teacher && uploading && <div className="card qb-form">
        <div className="mt-4 flex flex-wrap items-end gap-3">
          <div>
            <label htmlFor="doc-subject" className="block text-xs font-semibold text-slate-600">Học phần</label>
            <select
              id="doc-subject" value={subjectId}
              onChange={(e) => { setSubjectId(e.target.value); setReview(null); setSelectedDocVer(null); }}
              className="mt-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              {(subjectsQ.data?.items ?? []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.code} — {s.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="doc-upload" className="block text-xs font-semibold text-slate-600">Tệp học liệu (PDF, DOCX, MD, TXT)</label>
            <input
              id="doc-upload" type="file"
              accept=".pdf,.docx,.md,.markdown,.txt"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="mt-1 block text-sm"
            />
          </div>
          <button
            type="button"
            onClick={() => void handleUpload()}
            disabled={!file || !subjectId}
            className="rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-50"
          >
            Tải lên & Xử lý (HTTP 202 + SSE)
          </button>
        </div>
        {statusMsg && <p role="status" className="mt-3 text-sm text-blue-800">{statusMsg}</p>}
        {jobEvents.length > 0 && (
          <div className="mt-3 rounded-lg bg-slate-900 p-3 font-mono text-xs text-emerald-300 space-y-1">
            {jobEvents.map((ev) => (
              <div key={ev.event_id}>
                [{ev.transport === 'poll' ? 'HTTP' : 'SSE'} #{ev.event_id}] {ev.stage} ({ev.progress_pct}%) — {ev.event_type}
              </div>
            ))}
          </div>
        )}
      </div>
      }
      {docsQ.isError ? <p className="document-error" role="alert">Không tải được tài liệu.</p> :
       docsQ.isPending ? <p role="status">Đang tải tài liệu...</p> :
       !rows.length ? <section className="document-grid"><p className="document-empty">Không có tài liệu phù hợp với bộ lọc.</p></section> :
       <div className="card qb-table">
        <div className="mt-3 overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="py-2 pr-4">Tên tệp</th>
                <th className="py-2 pr-4">Trạng thái</th>
                <th className="py-2 pr-4">Parser</th>
                <th className="py-2 pr-4">Độ phủ</th>
                <th className="py-2 pr-4">SHA-256</th>
                <th className="py-2">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((d) => (
                <tr key={d.document_version_id}>
                  <td className="py-2 pr-4 font-medium">{d.file_name}</td>
                  <td className="py-2 pr-4">
                    <span className={`rounded px-2 py-0.5 text-xs font-semibold ${d.is_revoked ? 'bg-red-100 text-red-700' : 'bg-emerald-100 text-emerald-800'}`}>
                      {d.is_revoked ? 'REVOKED' : d.parse_status === 'NEEDS_REVIEW' ? 'Cần kiểm tra OCR' : d.parse_status}
                    </span>
                  </td>
                  <td className="py-2 pr-4 font-mono text-xs">{d.parser_engine}</td>
                  <td className="py-2 pr-4">{Math.round(d.section_coverage_ratio * 100)}%</td>
                  <td className="py-2 pr-4 font-mono text-xs">{d.sha256_hash.slice(0, 12)}...</td>
                  <td className="py-2 space-x-2">
                    <button
                      type="button"
                      disabled={d.parse_status !== 'READY' || d.is_revoked}
                      onClick={() => setSelectedDocVer(d.document_version_id)}
                      className="text-xs font-semibold text-blue-700 hover:underline"
                    >
                      Knowledge Map
                    </button>
                    {teacher && d.parse_status === 'NEEDS_REVIEW' && !d.is_revoked &&
                      <Button variant="outline" type="button" onClick={() => void openTranscript(d.document_version_id, d.file_name)}>
                        Kiểm tra bản trích xuất
                      </Button>}
                    {teacher && !d.is_revoked && d.parse_status==='READY' && <Link className="btn btn--outline" to={'/sinh-cau-hoi?source='+encodeURIComponent(d.document_version_id)+'&subject='+encodeURIComponent(d.subject_id)}>Sinh câu hỏi</Link>}
                    {teacher && !d.is_revoked && (
                      <button
                        type="button"
                        onClick={() => void handleRevoke(d.document_version_id)}
                        className="text-xs font-semibold text-red-700 hover:underline"
                      >
                        Thu hồi nguồn
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
    </div>
}
      {review && (
        <form key={review.id} className="space-y-3 rounded-xl border bg-white p-5" onSubmit={async event => {
          event.preventDefault();
          if (saving) return;
          setSaving(true);
          const reason = String(new FormData(event.currentTarget).get('reason') ?? '');
          try {
            const result = await v3Api.verifyTranscript(review.id, review.sha256, review.transcript, reason);
            setJobEvents([]);
            setActiveJobId(result.job_id);
            setReview(null);
            setStatusMsg('Đã lưu phiên bản mới để xử lý. Bản gốc vẫn được cách ly.');
            await qc.invalidateQueries({ queryKey: ['v3-documents'] });
          } catch (error) {
            setStatusMsg(error instanceof Error ? error.message : 'Không lưu được bản đã kiểm tra.');
          } finally { setSaving(false); }
        }}>
          <h2 className="font-semibold">{review.fileName}</h2>
          <p>Đối chiếu toàn bộ văn bản, bảng, đơn vị và công thức với bản gốc.
            {review.pages.length > 0 && ' Các trang cần OCR gồm ' + review.pages.join(', ') + '.'}</p>
          <Button type="button" variant="outline" onClick={() => void v3Api.downloadExportBlob(
            '/api/v3/documents/' + review.id + '/download', review.fileName,
          ).catch(error => setStatusMsg(error.message))}>Tải bản gốc</Button>
          <label className="block">Bản văn bản đã đối chiếu
            <textarea required rows={12} className="block w-full rounded border p-2" value={review.transcript}
              onChange={e => setReview({ ...review, transcript: e.target.value })} />
          </label>
          <label className="block">Ghi chú xác minh
            <input name="reason" required minLength={5} maxLength={500} className="block w-full rounded border p-2" />
          </label>
          <label className="block"><input type="checkbox" required /> Tôi đã đối chiếu nội dung với tài liệu gốc.</label>
          <Button type="submit" disabled={saving || !review.transcript.trim()}>Lưu phiên bản đã kiểm tra</Button>
          <Button type="button" variant="outline" onClick={() => setReview(null)}>Hủy</Button>
        </form>
      )}

      {selectedDocVer && kmapQ.data && (
        <div className="rounded-xl bg-white p-6 shadow-sm border border-slate-200">
          <h3 className="text-base font-bold text-slate-900">
            Global Knowledge Map ({kmapQ.data.count} đơn vị kiến thức — phủ {Math.round(kmapQ.data.section_coverage_ratio * 100)}%)
          </h3>
          <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
            {kmapQ.data.knowledge_units.map((ku) => (
              <div key={ku.id} className="rounded-lg border border-slate-200 p-3 text-sm">
                <div className="text-xs font-semibold text-blue-700">{ku.heading_path.join(' > ')}</div>
                <div className="mt-1 font-bold text-slate-900">{ku.concept}</div>
                <p className="mt-1 text-xs text-slate-600">{ku.definition}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

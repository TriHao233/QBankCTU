import '../css/CatalogAdminPage.css';
import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { v3Api } from '../api';
import { CurriculumPanel } from '../components/CurriculumPanel';

export function AdminAuditPage() {
  const qc = useQueryClient();
  const system=useQuery({queryKey:['v3-system'],queryFn:v3Api.getSystemInfo});
  const usersQ = useQuery({ queryKey: ['v3-users'], queryFn: v3Api.listUsers });
  const orgsQ = useQuery({ queryKey: ['v3-orgs'], queryFn: v3Api.listOrganizations });
  const progsQ = useQuery({ queryKey: ['v3-progs'], queryFn: v3Api.listPrograms });
  const subjectsQ = useQuery({ queryKey: ['v3-subjects'], queryFn: v3Api.listSubjects });
  const [programId, setProgramId] = useState('');
  const [newSubjCode, setNewSubjCode] = useState('');
  const [newSubjName, setNewSubjName] = useState('');
  const [adminMsg, setAdminMsg] = useState('');

  const handleCreateSubject = async () => {
    if (!newSubjCode.trim() || !newSubjName.trim()) return;
    setAdminMsg('');
    try {
      const created = await v3Api.createSubject({ code: newSubjCode.trim(), name: newSubjName.trim(),
        program_id: programId || undefined,
        org_unit_id: progsQ.data?.items.find(p => p.id === programId)?.org_unit_id ?? undefined });
      setAdminMsg(`Đã tạo học phần ${created.code} — ${created.name}`);
      setNewSubjCode('');
      setNewSubjName('');
      void qc.invalidateQueries({ queryKey: ['v3-subjects'] });
    } catch (err) {
      setAdminMsg(err instanceof Error ? err.message : 'Tạo học phần thất bại');
    }
  };

  return (
    <main className="catalog-page">
      <section className="catalog-header"><div><span>Khu vực quản trị</span><h1>Cấu hình dữ liệu nền</h1></div>
        <button onClick={()=>void qc.invalidateQueries()} className="btn btn--primary">Làm mới</button>
      </section>
      <section className="catalog-grid">
        <div className="catalog-card catalog-card--wide catalog-runtime-panel">
          <h2>Cấu hình AI đang chạy</h2>
          <div className="runtime-grid">{[['Sinh câu hỏi',String(system.data?.generator_model??'—')],['Kiểm định AI',String(system.data?.evaluator_model??'—')],['Kiểm định','QQAF V1.1'],['Kho dữ liệu','PostgreSQL']].map(([label,value])=>
            <div key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
        </div>
        <div className="catalog-card catalog-card--wide qb-form">
      <CurriculumPanel organizations={orgsQ.data?.items ?? []} programs={progsQ.data?.items ?? []}
        subjects={subjectsQ.data?.items ?? []} teachers={usersQ.data?.items.filter(u => u.is_active && u.role === 'TEACHER') ?? []} />
        </div>
        <div className="catalog-card catalog-card--wide qb-form">
        <h2 className="text-base font-bold text-slate-900">
          Danh mục Tổ chức ({orgsQ.data?.items.length ?? 0}) · CTĐT ({progsQ.data?.items.length ?? 0}) · Học phần ({subjectsQ.data?.items.length ?? 0})
        </h2>
        <div className="flex flex-wrap gap-2">
          <input
            type="text"
            aria-label="Mã học phần"
            placeholder="Mã HP (VD: CT299)"
            value={newSubjCode}
            onChange={(e) => setNewSubjCode(e.target.value)}
            className="rounded border border-slate-300 px-3 py-1.5 text-xs"
          />
          <input
            type="text"
            aria-label="Tên học phần mới"
            placeholder="Tên học phần mới"
            value={newSubjName}
            onChange={(e) => setNewSubjName(e.target.value)}
            className="rounded border border-slate-300 px-3 py-1.5 text-xs flex-1"
          />
          <select aria-label="Chương trình của học phần" value={programId} onChange={e => setProgramId(e.target.value)}
            className="max-w-full rounded border border-slate-300 px-2 text-xs">
            <option value="">Chưa gắn chương trình</option>
            {progsQ.data?.items.map(p => <option key={p.id} value={p.id}>{p.code} · {p.name}</option>)}
          </select>
          <button
            type="button"
            onClick={() => void handleCreateSubject()}
            className="rounded bg-blue-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-800"
          >
            Thêm học phần
          </button>
        </div>
        {adminMsg && <div className="text-xs text-blue-700">{adminMsg}</div>}
        <div className="grid grid-cols-1 gap-2 md:grid-cols-3 text-xs">
          {(subjectsQ.data?.items ?? []).map((s) => (
            <div key={s.id} className="rounded border border-slate-200 p-2">
              <div className="font-mono font-bold text-slate-800">{s.code}</div>
              <div className="text-slate-600">{s.name} ({s.status})</div>
            </div>
          ))}
        </div>
      </div>
      </section>
    </main>
  );
}

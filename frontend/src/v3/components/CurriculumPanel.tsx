import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { v3Api, V3ApiError } from '../api';
import { LearningOutcomeSchema, type LearningOutcome } from '../schemas';
import { Button } from './ui/button';

type CatalogItem = { id: string; name: string; code: string };
type PanelProps = {
  organizations: CatalogItem[];
  programs: CatalogItem[];
  subjects: CatalogItem[];
  teachers: Array<{ id: string; full_name: string; email: string }>;
};

const input = 'min-h-10 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm focus-visible:ring-2 focus-visible:ring-blue-600';
const submit = 'px-3 py-2 text-sm';

function errorMessage(error: unknown) {
  if (error instanceof V3ApiError && error.status === 409) {
    return 'Không thể lưu. Kiểm tra mã trùng hoặc phân công người phụ trách khác trước khi đổi vai trò.';
  }
  return error instanceof Error ? error.message : 'Không thể lưu thay đổi.';
}

function OutcomeEditor({ kind, id }: { kind: 'CLO' | 'PLO'; id: string }) {
  const client = useQueryClient();
  const key = [kind, id];
  const items = useQuery({ queryKey: key, queryFn: async () => kind === 'CLO'
    ? (await v3Api.listSubjectClos(id)).items : (await v3Api.listProgramPlos(id)).items });
  const [message, setMessage] = useState('');
  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<LearningOutcome>({
    resolver: zodResolver(LearningOutcomeSchema), defaultValues: { min: 1, max: 4 },
  });
  const save = handleSubmit(async ({ code, description, min, max }) => {
    setMessage('');
    try {
      if (kind === 'PLO') await v3Api.createProgramPlo(id, { code, description });
      else await v3Api.createSubjectClo(id, { code, description, bloom_target_min: min, bloom_target_max: max });
      reset();
      await client.invalidateQueries({ queryKey: key });
      setMessage('Đã lưu ' + code);
    } catch (error) {
      setMessage(errorMessage(error));
    }
  });
  return (
    <form onSubmit={save} className="space-y-3" aria-label={'Tạo ' + kind}>
      <h3 className="font-semibold">Chuẩn đầu ra {kind}</h3>
      {items.isPending && <p role="status">Đang tải…</p>}
      {items.isError && <p role="alert">Không tải được chuẩn đầu ra.</p>}
      {items.data?.length === 0 && <p>Chưa có chuẩn đầu ra.</p>}
      <ul>{items.data?.map(row => <li key={row.id} className="border-b border-slate-200 py-2">
        <strong>{row.code}</strong> · {row.description}
      </li>)}</ul>
      <label className="block">Mã {kind}<input className={input} {...register('code')} /></label>
      <label className="block">Mô tả {kind}<textarea className={input} {...register('description')} /></label>
      {kind === 'CLO' && <div className="grid grid-cols-2 gap-2">
        <label>Bloom tối thiểu<input className={input} type="number" min={1} max={6} {...register('min', { valueAsNumber: true })} /></label>
        <label>Bloom tối đa<input className={input} type="number" min={1} max={6} {...register('max', { valueAsNumber: true })} /></label>
      </div>}
      {Object.entries(errors).map(([field, e]) => <p key={field} role="alert" className="text-red-800">{e.message}</p>)}
      <Button className={submit} disabled={isSubmitting}>Thêm {kind}</Button>
      <p role="status">{message}</p>
    </form>
  );
}

function Picker({ label, rows, id, setId }: { label: string; rows: CatalogItem[]; id: string; setId: (s: string) => void }) {
  return <label className="block">{label}
    <select className={input} value={id} onChange={e => setId(e.target.value)}>
      <option value="">Chọn trong danh mục</option>
      {rows.map(row => <option value={row.id} key={row.id}>{row.code} · {row.name}</option>)}
    </select>
  </label>;
}

export function CurriculumPanel({ organizations, programs, subjects, teachers }: PanelProps) {
  const [org, setOrg] = useState('');
  const [program, setProgram] = useState('');
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  const [saving, setSaving] = useState(false);
  const [removing, setRemoving] = useState('');
  const client = useQueryClient();
  const members = useQuery({ queryKey: ['members', subject], enabled: !!subject,
    queryFn: () => v3Api.listSubjectMembers(subject) });

  async function mutate(action: () => Promise<void>, key: string[]) {
    if (saving) return;
    setSaving(true);
    setMessage('');
    try {
      await action();
      await client.invalidateQueries({ queryKey: key });
      await client.invalidateQueries({ queryKey: ['v3-audit'] });
      setMessage('Đã lưu thay đổi.');
    } catch (error) {
      setMessage(errorMessage(error));
    } finally {
      setSaving(false);
    }
  }
  function create(event: FormEvent<HTMLFormElement>, type: 'org' | 'program') {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const code = String(data.get('code')).trim();
    const name = String(data.get('name')).trim();
    if (code.length < 2 || name.length < 2) {
      setMessage('Mã và tên cần ít nhất hai ký tự.');
      return;
    }
    void mutate(async () => {
      if (type === 'org') setOrg((await v3Api.createOrganization({ code, name, unit_type: 'DEPARTMENT' })).id);
      else setProgram((await v3Api.createProgram({ code, name, org_unit_id: org })).id);
      form.reset();
    }, [type === 'org' ? 'v3-orgs' : 'v3-progs']);
  }
  function assign(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const member_role = form.get('role') === 'PHU_TRACH' ? 'PHU_TRACH' : 'THAM_GIA';
    void mutate(async () => {
      await v3Api.upsertSubjectMember(subject, { user_id: String(form.get('teacher')), member_role });
    }, ['members', subject]);
  }
  return <section className="rounded-xl border border-slate-200 bg-white p-6 text-sm shadow-sm">
    <h2 className="mb-4 text-base font-bold">Chương trình, chuẩn đầu ra và phân công</h2>
    <div className="grid gap-6 lg:grid-cols-2">
      <div className="space-y-4">
        {(['org', 'program'] as const).map(type => {
          const name = type === 'org' ? 'bộ môn' : 'chương trình';
          return <div className="space-y-2" key={type}>
            <form onSubmit={e => create(e, type)} className="grid gap-2 sm:grid-cols-2">
              <label>Mã {name}<input required name="code" minLength={2} maxLength={64} className={input} /></label>
              <label>Tên {name}<input required name="name" minLength={2} maxLength={255} className={input} /></label>
              <Button className={submit} disabled={saving || (type === 'program' && !org)}>Thêm {name}</Button>
            </form>
            {type === 'org'
              ? <Picker label="Đơn vị quản lý" rows={organizations} id={org} setId={setOrg} />
              : <Picker label="Chương trình cho PLO" rows={programs} id={program} setId={setProgram} />}
          </div>;
        })}
        {program && <OutcomeEditor kind="PLO" id={program} key={program} />}
      </div>
      <div className="space-y-4">
        <Picker label="Học phần cho CLO và phân công" rows={subjects} id={subject}
          setId={s => { setSubject(s); setRemoving(''); setMessage(''); }} />
        {subject && <>
          <OutcomeEditor kind="CLO" id={subject} key={subject} />
          <form key={'members-' + subject} className="space-y-2 border-t border-slate-200 pt-4" onSubmit={assign}>
            <label>Giảng viên<select className={input} required name="teacher" defaultValue="">
              <option value="">Chọn giảng viên</option>
              {teachers.map(t => <option key={t.id} value={t.id}>{t.full_name} · {t.email}</option>)}
            </select></label>
            <label>Vai trò học phần<select className={input} name="role">
              <option value="THAM_GIA">Tham gia</option>
              <option value="PHU_TRACH">Phụ trách</option>
            </select></label>
            <Button className={submit} disabled={saving}>Lưu phân công</Button>
          </form>
          {members.isError && <p role="alert">Không tải được phân công.</p>}
          {members.data?.items.length === 0 && <p>Chưa có phân công.</p>}
          {members.data?.items.map(m => <div className="flex flex-wrap items-center gap-2" key={m.membership_id}>
            <span>{m.full_name} · {m.member_role === 'PHU_TRACH' ? 'Phụ trách' : 'Tham gia'}</span>
            {removing === m.user_id
              ? <><Button className={submit} disabled={saving} onClick={() => void mutate(async () => {
                await v3Api.removeSubjectMember(subject, m.user_id);
                setRemoving('');
              }, ['members', subject])}>Xác nhận gỡ</Button>
              <Button className={submit} variant="outline" onClick={() => setRemoving('')}>Hủy</Button></>
              : <Button className={submit} variant="outline" onClick={() => setRemoving(m.user_id)}>Gỡ phân công</Button>}
          </div>)}
        </>}
      </div>
    </div>
    <p className="mt-2 font-medium text-blue-800" role="status">{message}</p>
  </section>;
}

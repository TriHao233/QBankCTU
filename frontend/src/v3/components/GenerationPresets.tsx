import { useRef, useState } from 'react';
import type { UseFormGetValues, UseFormSetValue } from 'react-hook-form';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faChevronDown } from '@fortawesome/free-solid-svg-icons';
import { z } from 'zod';
import { BlueprintPlanFormSchema, type BlueprintPlanFormValues } from '../schemas';

// A preset never confers access to a document, a course or a job.
const preset = BlueprintPlanFormSchema.omit({subject_id:true,document_version_id:true}).extend({
  name:z.string().trim().min(1).max(64),
  onePerType:z.boolean(),
});
type Preset = z.infer<typeof preset>;

function readPresets(key: string): Preset[] {
  const list = z.array(preset).max(50).parse(JSON.parse(localStorage.getItem(key) || '[]'));
  if (list.some(p => new Set(p.allowed_question_types).size !== p.allowed_question_types.length)) {
    throw new Error('Mẫu có dạng câu hỏi lặp.');
  }
  return list;
}

type Props = {
  owner: string;
  disabled: boolean;
  getValues: UseFormGetValues<BlueprintPlanFormValues>;
  setValue: UseFormSetValue<BlueprintPlanFormValues>;
  onePerType: boolean;
  setOnePerType: (value:boolean) => void;
};

export function GenerationPresets({owner, disabled, getValues, setValue, onePerType, setOnePerType}: Props) {
  const key = 'qbankctu.v31.presets.' + owner;
  const [open,setOpen] = useState(false);
  const [items,setItems] = useState<Preset[]>([]);
  const [selected,setSelected] = useState('');
  const [error,setError] = useState('');
  const [confirming,setConfirming] = useState(false);
  const [action,setAction] = useState<'save'|'remove'>('save');
  const dialog = useRef<HTMLDialogElement>(null);
  const nameInput = useRef<HTMLInputElement>(null);

  function update(name?:string) {
    setError('');
    try {
      let next = readPresets(key);
      if (name !== undefined) {
        const label = name.trim();
        if (action === 'save') {
          const value = preset.safeParse({...getValues(),name:label,onePerType});
          if (!value.success) return setError('Kiểm tra tên mẫu, số lượng và dạng câu hỏi.');
          if (next.length >= 50) return setError('Bạn đã lưu 50 mẫu trên thiết bị này.');
          if (next.some(i=>i.name===label)) return setError('Tên mẫu đã được dùng.');
          next = [...next,value.data];
        } else {
          next = next.filter(i=>i.name!==selected);
        }
        localStorage.setItem(key,JSON.stringify(next));
        setSelected(action==='save' ? label : '');
        dialog.current?.close();
      }
      setItems(next);
    } catch {
      setError('Không thể đọc hoặc lưu mẫu trên trình duyệt này.');
    }
  }

  function choose(name: string) {
    setSelected(name);
    const item = items.find(i=>i.name===name);
    if (!item) return;
    for (const field of ['total_questions','language','allowed_question_types','auto_evaluate','enable_refinement'] as const) {
      setValue(field,item[field],{shouldValidate:true});
    }
    setOnePerType(item.onePerType);
  }

  function confirm(next:'save'|'remove') {
    setConfirming(true);
    setAction(next);
    setError('');
    if (nameInput.current) nameInput.current.value = '';
    dialog.current?.showModal();
  }

  return (
    <div className="field-group preset-section">
      <button type="button" className="preset-toggle" aria-expanded={open} onClick={()=>{
        if (!open) update();
        setOpen(!open);
      }}>
        <span className="preset-toggle-label">Mẫu cấu hình sinh câu hỏi
          <small>Lưu dạng câu hỏi, số lượng, ngôn ngữ và chế độ kiểm định trên thiết bị này</small></span>
        {items.length>0 && <span className="preset-toggle-count">{items.length}</span>}
        <FontAwesomeIcon icon={faChevronDown} className={'preset-toggle-chevron'+(open?' preset-toggle-chevron--open':'')}/>
      </button>
      {open && (
        <div className="preset-section-body">
          <div className="field-label-row">
            <label className="field-label" htmlFor="saved-config">Mẫu đã lưu</label>
            <button type="button" className="preset-save-btn" disabled={disabled} onClick={()=>confirm('save')}>Lưu mẫu hiện tại</button>
          </div>
          <div className="preset-control-row">
            <select id="saved-config" className="field-select" value={selected} disabled={disabled||!items.length}
              onChange={event=>choose(event.target.value)}>
              <option value="">{items.length?'Chọn mẫu cấu hình đã lưu':'Chưa có mẫu đã lưu'}</option>
              {items.map(item=><option key={item.name}>{item.name}</option>)}
            </select>
            <button type="button" className="preset-delete-btn" disabled={disabled||!selected}
              onClick={()=>confirm('remove')}>Xóa mẫu</button>
          </div>
          {error && !confirming && <p role="alert">{error}</p>}
        </div>
      )}
      <dialog ref={dialog} className="preset-dialog" aria-labelledby="preset-confirm" onClose={()=>{setError('');setConfirming(false);}}>
        <h3 id="preset-confirm">{action==='save'?'Lưu mẫu cấu hình':'Xóa mẫu “'+selected+'”?'}</h3>
        {action==='save' && <label className="field-label">Tên mẫu
          <input ref={nameInput} className="field-input" maxLength={64} onKeyDown={e=>{
            if(e.key==='Enter'){e.preventDefault();update(e.currentTarget.value);}
          }}/></label>}
        {error && <p className="preset-dialog-error" role="alert">{error}</p>}
        <div className="preset-dialog-actions">
          <button type="button" className="btn btn--outline" onClick={()=>dialog.current?.close()}>Hủy</button>
          <button type="button" className="btn btn--primary" disabled={disabled}
            onClick={()=>update(nameInput.current?.value||'')}>{action==='save'?'Lưu mẫu':'Xác nhận xóa'}</button>
        </div>
      </dialog>
    </div>
  );
}

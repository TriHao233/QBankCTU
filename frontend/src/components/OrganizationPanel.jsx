import React, { useState } from 'react';
import { createOrgUnit, createProgram, updateOrgUnit, updateProgram } from '../api/catalog';
import { formatPloLines, parsePloLines, unitName } from '../utils/orgUnits';

const EMPTY_UNIT_FORM = { code: '', name: '', unit_type: 'SCHOOL', parent_id: '' };
const EMPTY_PROGRAM_FORM = { id: '', code: '', name: '', org_unit_id: '', plo_text: '' };
const UNIT_TYPE_LABEL = { SCHOOL: 'Trường', DEPARTMENT: 'Khoa/Bộ môn' };

/** Admin quản lý đơn vị (Trường, Khoa/Bộ môn) và CTĐT cùng danh sách PLO. */
function OrganizationPanel({ units, programs, onChanged }) {
  const [unitForm, setUnitForm] = useState(EMPTY_UNIT_FORM);
  const [programForm, setProgramForm] = useState(EMPTY_PROGRAM_FORM);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const run = async (action) => {
    setBusy(true);
    setError('');
    try {
      await action();
      await onChanged();
    } catch (err) {
      setError(err.message || 'Lưu danh mục đơn vị thất bại');
    } finally {
      setBusy(false);
    }
  };

  const handleSaveUnit = (event) => {
    event.preventDefault();
    run(async () => {
      await createOrgUnit({
        ...unitForm,
        parent_id: unitForm.unit_type === 'SCHOOL' ? null : unitForm.parent_id || null,
      });
      setUnitForm(EMPTY_UNIT_FORM);
    });
  };

  const handleSaveProgram = (event) => {
    event.preventDefault();
    run(async () => {
      const payload = {
        name: programForm.name,
        org_unit_id: programForm.org_unit_id || null,
        plos: parsePloLines(programForm.plo_text),
      };
      if (programForm.id) {
        await updateProgram(programForm.id, payload);
      } else {
        await createProgram({ ...payload, code: programForm.code });
      }
      setProgramForm(EMPTY_PROGRAM_FORM);
    });
  };

  const editProgram = (program) => setProgramForm({
    id: program.id,
    code: program.code,
    name: program.name,
    org_unit_id: program.org_unit_id || '',
    plo_text: formatPloLines(program.plos || []),
  });

  return (
    <div className="catalog-card catalog-card--wide">
      <div className="catalog-card-title-row">
        <h2>Đơn vị và chương trình đào tạo</h2>
      </div>
      {error && <p className="catalog-empty" role="alert">{error}</p>}
      <div className="catalog-columns">
        <div>
          <form className="catalog-form" onSubmit={handleSaveUnit}>
            <h4>Thêm đơn vị</h4>
            <label className="catalog-model-field">
              <span>Mã đơn vị</span>
              <input placeholder="Ví dụ: CNTT" value={unitForm.code} onChange={(e) => setUnitForm({ ...unitForm, code: e.target.value })} required />
            </label>
            <label className="catalog-model-field">
              <span>Tên đơn vị</span>
              <input placeholder="Ví dụ: Trường CNTT&TT" value={unitForm.name} onChange={(e) => setUnitForm({ ...unitForm, name: e.target.value })} required />
            </label>
            <label className="catalog-model-field">
              <span>Loại</span>
              <select value={unitForm.unit_type} onChange={(e) => setUnitForm({ ...unitForm, unit_type: e.target.value, parent_id: '' })}>
                {Object.entries(UNIT_TYPE_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
            {unitForm.unit_type === 'DEPARTMENT' && (
              <label className="catalog-model-field">
                <span>Thuộc đơn vị</span>
                <select value={unitForm.parent_id} onChange={(e) => setUnitForm({ ...unitForm, parent_id: e.target.value })} required>
                  <option value="">Chọn đơn vị cha</option>
                  {units.filter((unit) => unit.is_active !== false).map((unit) => (
                    <option key={unit.id} value={unit.id}>{UNIT_TYPE_LABEL[unit.unit_type]} · {unit.name}</option>
                  ))}
                </select>
              </label>
            )}
            <div className="catalog-form-actions">
              <button type="submit" disabled={busy}>Thêm đơn vị</button>
            </div>
          </form>
          <div className="catalog-list">
            {units.length === 0 && <p className="catalog-empty">Chưa có đơn vị nào.</p>}
            {units.map((unit) => (
              <div className={`catalog-list-item ${unit.is_active === false ? 'inactive' : ''}`} key={unit.id}>
                <div>
                  <b>{unit.code} · {unit.name}</b>
                  <span>
                    {UNIT_TYPE_LABEL[unit.unit_type]}
                    {unit.parent_id ? ` · thuộc ${unitName(units, unit.parent_id)}` : ''}
                    {unit.is_active === false ? ' · Ngưng hoạt động' : ''}
                  </span>
                </div>
                <div className="catalog-item-actions">
                  <button
                    type="button"
                    className="catalog-ghost-button"
                    disabled={busy}
                    onClick={() => run(() => updateOrgUnit(unit.id, { is_active: unit.is_active === false }))}
                  >
                    {unit.is_active === false ? 'Kích hoạt' : 'Ngưng'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
        <div>
          <form className="catalog-form" onSubmit={handleSaveProgram}>
            <h4>{programForm.id ? 'Sửa chương trình đào tạo' : 'Thêm chương trình đào tạo'}</h4>
            <label className="catalog-model-field">
              <span>Mã CTĐT</span>
              <input placeholder="Ví dụ: 7480201" value={programForm.code} disabled={Boolean(programForm.id)} onChange={(e) => setProgramForm({ ...programForm, code: e.target.value })} required />
            </label>
            <label className="catalog-model-field">
              <span>Tên CTĐT</span>
              <input placeholder="Ví dụ: Công nghệ thông tin" value={programForm.name} onChange={(e) => setProgramForm({ ...programForm, name: e.target.value })} required />
            </label>
            <label className="catalog-model-field">
              <span>Đơn vị quản lý</span>
              <select value={programForm.org_unit_id} onChange={(e) => setProgramForm({ ...programForm, org_unit_id: e.target.value })}>
                <option value="">Chưa chọn</option>
                {units.filter((unit) => unit.is_active !== false).map((unit) => (
                  <option key={unit.id} value={unit.id}>{unit.name}</option>
                ))}
              </select>
            </label>
            <label className="catalog-model-field">
              <span>Danh sách PLO (mỗi dòng: Mã | Mô tả)</span>
              <textarea rows={5} placeholder={'PLO1 | Vận dụng kiến thức nền tảng...\nPLO2 | Phân tích, thiết kế...'} value={programForm.plo_text} onChange={(e) => setProgramForm({ ...programForm, plo_text: e.target.value })} />
            </label>
            <div className="catalog-form-actions">
              {programForm.id && (
                <button type="button" className="catalog-ghost-button" onClick={() => setProgramForm(EMPTY_PROGRAM_FORM)} disabled={busy}>
                  Hủy
                </button>
              )}
              <button type="submit" disabled={busy}>{programForm.id ? 'Lưu CTĐT' : 'Thêm CTĐT'}</button>
            </div>
          </form>
          <div className="catalog-list">
            {programs.length === 0 && <p className="catalog-empty">Chưa có chương trình đào tạo nào.</p>}
            {programs.map((program) => (
              <div className={`catalog-list-item ${program.is_active === false ? 'inactive' : ''}`} key={program.id}>
                <div>
                  <b>{program.code} · {program.name}</b>
                  <span>
                    {(program.plos || []).map((plo) => plo.plo_code).join(', ') || 'Chưa có PLO'}
                    {program.org_unit_id ? ` · ${unitName(units, program.org_unit_id)}` : ''}
                    {program.is_active === false ? ' · Ngưng hoạt động' : ''}
                  </span>
                </div>
                <div className="catalog-item-actions">
                  <button type="button" className="catalog-ghost-button" disabled={busy} onClick={() => editProgram(program)}>Sửa</button>
                  <button
                    type="button"
                    className="catalog-ghost-button"
                    disabled={busy}
                    onClick={() => run(() => updateProgram(program.id, { is_active: program.is_active === false }))}
                  >
                    {program.is_active === false ? 'Kích hoạt' : 'Ngưng'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

export default OrganizationPanel;

export const ACADEMIC_TITLES = ['', 'CN', 'KS', 'ThS', 'TS', 'PGS.TS', 'GS.TS'];

export const POSITION_TITLES = [
  'Giảng viên',
  'Giảng viên chính',
  'Giảng viên cao cấp',
  'Trợ giảng',
  'Trưởng bộ môn',
  'Phó trưởng bộ môn',
];

export function activeUnits(units = []) {
  return units.filter((unit) => unit.is_active !== false);
}

export function schoolsOf(units = []) {
  return units.filter((unit) => unit.unit_type === 'SCHOOL');
}

/** Khoa/Bộ môn thuộc (trực tiếp hoặc gián tiếp) một Trường, kèm độ sâu để thụt lề khi hiển thị. */
export function departmentsUnder(units = [], schoolId = '') {
  if (!schoolId) return [];
  const children = new Map();
  units.forEach((unit) => {
    if (!unit.parent_id) return;
    children.set(unit.parent_id, [...(children.get(unit.parent_id) || []), unit]);
  });
  const result = [];
  const visit = (parentId, depth) => {
    if (depth > 5) return;
    (children.get(parentId) || [])
      .slice()
      .sort((a, b) => a.name.localeCompare(b.name, 'vi'))
      .forEach((unit) => {
        if (unit.unit_type !== 'DEPARTMENT') return;
        result.push({ ...unit, depth });
        visit(unit.id, depth + 1);
      });
  };
  visit(schoolId, 0);
  return result;
}

export function unitName(units = [], unitId = '') {
  return units.find((unit) => unit.id === unitId)?.name || '';
}

/** Mỗi dòng "PLO1 | Mô tả" thành một PLO; dòng trống bị bỏ qua. */
export function parsePloLines(text = '') {
  return text
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const [code, ...rest] = line.split('|');
      return { plo_code: code.trim().toUpperCase(), description: rest.join('|').trim() };
    })
    .filter((item) => item.plo_code);
}

export function formatPloLines(plos = []) {
  return plos.map((item) => (item.description ? `${item.plo_code} | ${item.description}` : item.plo_code)).join('\n');
}

export function togglePloMapping(mappings = [], programId, ploCode) {
  const exists = mappings.some((item) => item.program_id === programId && item.plo_code === ploCode);
  return exists
    ? mappings.filter((item) => !(item.program_id === programId && item.plo_code === ploCode))
    : [...mappings, { program_id: programId, plo_code: ploCode }];
}

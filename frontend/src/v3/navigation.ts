import type { AuthMeResponse } from './api';

const publicPaths = new Set(['/trang-chu','/gioi-thieu','/huong-dan','/lien-he','/dang-nhap','/dang-ky']);
const shared = new Set(['/ho-so','/tong-ket','/quan-ly','/quan-ly-tai-lieu','/lich-cong-viec','/lam-de-thi']);
const teacher = new Set(['/quan-ly-hoc-phan','/kiem-duyet','/sinh-cau-hoi']);
const admin = new Set(['/tong-quan','/danh-muc','/nhat-ky-he-thong','/quan-ly-nguoi-dung','/duyet-ai','/quan-ly-moodle','/quan-ly-job']);

export function canAccessPath(user: AuthMeResponse | null, path: string) {
  if (publicPaths.has(path)) return true;
  if (!user) return false;
  if (shared.has(path) || path.startsWith('/lam-de-thi/')) return true;
  return user.role === 'ADMIN' ? admin.has(path) : teacher.has(path);
}

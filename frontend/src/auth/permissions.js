// Nghiệp vụ V2: chỉ còn Admin và Giảng viên (docs/LUONG_NGHIEP_VU_VA_PHAN_QUYEN_V2.md mục 2–3).
export const ROLES = Object.freeze(["Admin", "Teacher"]);

// Tài khoản "Reviewer" cũ (dữ liệu chưa migrate hoặc phiên lưu trước đó) được đọc như Giảng viên.
export function normalizeRole(role) {
  return role === "Reviewer" ? "Teacher" : role;
}

export const PERMISSIONS = Object.freeze({
  teacherWorkspace: Object.freeze(["Teacher"]),
  teacherAdminWorkspace: Object.freeze(["Teacher", "Admin"]),
  adminWorkspace: Object.freeze(["Admin"]),
  authenticated: Object.freeze(["Admin", "Teacher"]),
});

// Keep in sync with backend/core/dependencies.py.
export const ROLE_DEFAULT_PERMISSIONS = Object.freeze({
  Admin: Object.freeze([
    "admin.overview",
    "admin.users",
    "admin.catalog",
    "admin.ai_config",
    "admin.audit",
    "admin.jobs",
    "admin.moodle",
    "documents.view_all",
    "documents.administer",
    "questions.view_all",
    "questions.administer",
  ]),
  Teacher: Object.freeze([
    "documents.manage_own",
    "questions.generate",
    "questions.manage_own",
    "questions.review_subject",
    "questions.share_bank",
    "questions.use_shared_bank",
    "questions.export_moodle",
    "exams.manage_own",
    "catalog.subjects.propose",
  ]),
});

// Mã quyền bản 1 còn trong dữ liệu cũ được đọc theo nghĩa mới.
export const LEGACY_PERMISSION_ALIASES = Object.freeze({
  "reviews.manage": "questions.review_subject",
  "catalog.subjects.manage_own": "catalog.subjects.propose",
});

export const TEACHER_ASSIGNABLE_PERMISSIONS = ROLE_DEFAULT_PERMISSIONS.Teacher;
export const ASSIGNABLE_PERMISSIONS = TEACHER_ASSIGNABLE_PERMISSIONS;
export const PERMISSION_LABELS = Object.freeze({
  'documents.manage_own': 'Quản lý tài liệu của mình',
  'questions.generate': 'Sinh câu hỏi bằng AI',
  'questions.manage_own': 'Soạn và quản lý câu hỏi của mình',
  'questions.review_subject': 'Duyệt câu hỏi',
  'questions.share_bank': 'Chia sẻ câu hỏi, tài liệu và đề thi',
  'questions.use_shared_bank': 'Dùng ngân hàng được chia sẻ',
  'questions.export_moodle': 'Xuất bản Moodle',
  'exams.manage_own': 'Làm đề thi',
  'catalog.subjects.propose': 'Đề xuất học phần / CLO',
});

function normalizePermissions(list) {
  return (list || []).map((item) => LEGACY_PERMISSION_ALIASES[item] || item);
}

export function assignablePermissions(list) {
  return [...new Set(normalizePermissions(list).filter((item) => ASSIGNABLE_PERMISSIONS.includes(item)))];
}

export function hasEffectivePermission(user, permission) {
  if (!user) return false;
  return permissionsForUser(user).includes(permission);
}

export const ROUTE_PERMISSION_KEYS = Object.freeze({
  "/sinh-cau-hoi": Object.freeze(["questions.generate"]),
  "/quan-ly": Object.freeze(["questions.manage_own"]),
  "/lam-de-thi": Object.freeze(["exams.manage_own"]),
  "/quan-ly-tai-lieu": Object.freeze(["documents.manage_own"]),
  "/lam-de-thi/:examId": Object.freeze(["exams.manage_own"]),
  "/kiem-duyet": Object.freeze(["questions.review_subject"]),
  "/tong-ket": Object.freeze(["questions.manage_own"]),
  "/duyet-ai": Object.freeze(["admin.ai_config"]),
  "/tong-quan": Object.freeze(["admin.overview"]),
  "/danh-muc": Object.freeze(["admin.catalog"]),
  "/quan-ly-nguoi-dung": Object.freeze(["admin.users"]),
  "/nhat-ky-he-thong": Object.freeze(["admin.audit"]),
  "/quan-ly-job": Object.freeze(["admin.jobs"]),
  "/quan-ly-moodle": Object.freeze(["admin.moodle"]),
});

// Admin chỉ theo dõi (chỉ đọc) ở trang câu hỏi, tài liệu, đề thi và hàng đợi duyệt;
// backend vẫn chặn mọi thao tác soạn/duyệt của Admin.
export const PROTECTED_ROUTE_ROLES = Object.freeze({
  "/sinh-cau-hoi": PERMISSIONS.teacherWorkspace,
  "/quan-ly": PERMISSIONS.teacherAdminWorkspace,
  "/lam-de-thi": PERMISSIONS.teacherAdminWorkspace,
  "/lam-de-thi/:examId": PERMISSIONS.teacherAdminWorkspace,
  "/quan-ly-hoc-phan": PERMISSIONS.teacherWorkspace,
  "/quan-ly-tai-lieu": PERMISSIONS.teacherAdminWorkspace,
  "/kiem-duyet": PERMISSIONS.teacherAdminWorkspace,
  "/tong-ket": PERMISSIONS.teacherAdminWorkspace,
  "/duyet-ai": PERMISSIONS.adminWorkspace,
  "/tong-quan": PERMISSIONS.adminWorkspace,
  "/danh-muc": PERMISSIONS.adminWorkspace,
  "/quan-ly-nguoi-dung": PERMISSIONS.adminWorkspace,
  "/nhat-ky-he-thong": PERMISSIONS.adminWorkspace,
  "/quan-ly-job": PERMISSIONS.adminWorkspace,
  "/quan-ly-moodle": PERMISSIONS.adminWorkspace,
  "/lich-cong-viec": PERMISSIONS.authenticated,
  "/ho-so": PERMISSIONS.authenticated,
});

export const ROLE_LANDING_PATHS = Object.freeze({
  Admin: "/tong-quan",
  Teacher: "/sinh-cau-hoi",
});

function splitPath(pathname) {
  return pathname.replace(/\/+$/, "").split("/").filter(Boolean);
}

export function pathMatches(pattern, pathname) {
  const patternParts = splitPath(pattern);
  const pathParts = splitPath(pathname);
  if (patternParts.length !== pathParts.length) return false;
  return patternParts.every((part, index) => (
    part.startsWith(":") || part === pathParts[index]
  ));
}

export function rolesForPath(pathname) {
  const entry = Object.entries(PROTECTED_ROUTE_ROLES).find(([pattern]) => (
    pathMatches(pattern, pathname)
  ));
  return entry?.[1] || null;
}

// `user.permissions` from the backend is already the effective set (role defaults
// plus grants minus revokes), so it replaces the role defaults instead of extending them.
export function permissionsForUser(userOrRole) {
  if (!userOrRole) return [];
  if (typeof userOrRole === "string") return [...(ROLE_DEFAULT_PERMISSIONS[normalizeRole(userOrRole)] || [])];
  const role = normalizeRole(userOrRole.role);
  if (role === "Admin") return [...ROLE_DEFAULT_PERMISSIONS.Admin];
  if (Array.isArray(userOrRole.permissions)) {
    return [...new Set(normalizePermissions(userOrRole.permissions))];
  }
  return [...(ROLE_DEFAULT_PERMISSIONS[role] || [])];
}

export function permissionsForPath(pathname) {
  const entry = Object.entries(ROUTE_PERMISSION_KEYS).find(([pattern]) => (
    pathMatches(pattern, pathname)
  ));
  return entry?.[1] || null;
}

export function canAccessPath(userOrRole, pathname) {
  const roles = rolesForPath(pathname);
  if (!roles) return true;
  const role = normalizeRole(typeof userOrRole === "string" ? userOrRole : userOrRole?.role);
  if (!role) return false;
  if (role === "Admin") return roles.includes("Admin");
  if (!roles.includes(role)) return false;
  const requiredPermissions = permissionsForPath(pathname);
  if (!requiredPermissions?.length) return true;
  const permissions = permissionsForUser(userOrRole);
  return requiredPermissions.every((permission) => permissions.includes(permission));
}

const FALLBACK_LANDING_PATHS = Object.freeze([
  "/sinh-cau-hoi",
  "/quan-ly",
  "/lam-de-thi",
  "/kiem-duyet",
  "/ho-so",
]);

export function landingPathForRole(userOrRole, requestedPath) {
  const role = normalizeRole(typeof userOrRole === "string" ? userOrRole : userOrRole?.role);
  const requestedPathname = typeof requestedPath === "string"
    ? requestedPath.split("?")[0]
    : null;
  if (requestedPathname && canAccessPath(userOrRole, requestedPathname)) {
    return requestedPath;
  }
  const preferred = ROLE_LANDING_PATHS[role];
  if (preferred && canAccessPath(userOrRole, preferred)) return preferred;
  if (!role) return "/trang-chu";
  return FALLBACK_LANDING_PATHS.find((path) => canAccessPath(userOrRole, path)) || "/trang-chu";
}

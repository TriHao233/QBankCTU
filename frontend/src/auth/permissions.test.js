import test from "node:test";
import assert from "node:assert/strict";

import { ROLE_DEFAULT_PERMISSIONS, ASSIGNABLE_PERMISSIONS, assignablePermissions, hasEffectivePermission, PROTECTED_ROUTE_ROLES, canAccessPath, landingPathForRole, normalizeRole, permissionsForUser, rolesForPath } from "./permissions.js";

const PROTECTED_APP_ROUTES = [
  "/sinh-cau-hoi",
  "/quan-ly",
  "/lam-de-thi",
  "/lam-de-thi/:examId",
  "/quan-ly-hoc-phan",
  "/quan-ly-tai-lieu",
  "/kiem-duyet",
  "/tong-ket",
  "/duyet-ai",
  "/tong-quan",
  "/danh-muc",
  "/quan-ly-nguoi-dung",
  "/nhat-ky-he-thong",
  "/quan-ly-job",
  "/quan-ly-moodle",
  "/lich-cong-viec",
  "/ho-so",
];

test("admin supervises but never generates questions", () => {
  assert.equal(canAccessPath("Admin", "/sinh-cau-hoi"), false);
  assert.equal(canAccessPath("Admin", "/quan-ly-hoc-phan"), false);
  assert.equal(canAccessPath("Admin", "/quan-ly"), true);
  assert.equal(canAccessPath("Admin", "/quan-ly-tai-lieu"), true);
  assert.equal(canAccessPath("Admin", "/lam-de-thi/abc123"), true);
  assert.equal(canAccessPath("Admin", "/kiem-duyet"), true);
  assert.equal(canAccessPath("Admin", "/duyet-ai"), true);
  assert.equal(canAccessPath("Admin", "/tong-quan"), true);
  assert.equal(canAccessPath("Admin", "/nhat-ky-he-thong"), true);
  assert.equal(canAccessPath("Admin", "/quan-ly-job"), true);
  assert.equal(canAccessPath("Admin", "/quan-ly-moodle"), true);
});

test("teacher can access teacher workspace and subject review routes", () => {
  assert.equal(canAccessPath("Teacher", "/sinh-cau-hoi"), true);
  assert.equal(canAccessPath("Teacher", "/quan-ly"), true);
  assert.equal(canAccessPath("Teacher", "/quan-ly-tai-lieu"), true);
  assert.equal(canAccessPath("Teacher", "/quan-ly-hoc-phan"), true);
  assert.equal(canAccessPath("Teacher", "/lam-de-thi/abc123"), true);
  assert.equal(canAccessPath("Teacher", "/kiem-duyet"), true);
  assert.equal(canAccessPath("Teacher", "/lich-cong-viec"), true);
});

test("summary dashboard is open to question authors and admins", () => {
  assert.equal(canAccessPath("Teacher", "/tong-ket"), true);
  assert.equal(canAccessPath("Admin", "/tong-ket"), true);
  assert.equal(canAccessPath({ role: "Teacher", permissions: ["exams.manage_own"] }, "/tong-ket"), false);
  assert.equal(canAccessPath(null, "/tong-ket"), false);
});

test("calendar requires an authenticated user", () => {
  assert.equal(canAccessPath(null, "/lich-cong-viec"), false);
  assert.equal(canAccessPath("Admin", "/lich-cong-viec"), true);
});

test("teacher cannot access admin-only routes", () => {
  assert.equal(canAccessPath("Teacher", "/duyet-ai"), false);
  assert.equal(canAccessPath("Teacher", "/tong-quan"), false);
  assert.equal(canAccessPath("Teacher", "/quan-ly-nguoi-dung"), false);
  assert.equal(canAccessPath("Teacher", "/nhat-ky-he-thong"), false);
  assert.equal(canAccessPath("Teacher", "/quan-ly-job"), false);
  assert.equal(canAccessPath("Teacher", "/quan-ly-moodle"), false);
});

test("admin permissions are never granted to a teacher", () => {
  assert.equal(
    canAccessPath({ role: "Teacher", permissions: ["admin.users"] }, "/quan-ly-nguoi-dung"),
    false,
  );
});

test("legacy Reviewer accounts are read as teachers", () => {
  assert.equal(normalizeRole("Reviewer"), "Teacher");
  assert.equal(canAccessPath("Reviewer", "/kiem-duyet"), true);
  assert.equal(canAccessPath({ role: "Reviewer", permissions: ["questions.generate"] }, "/sinh-cau-hoi"), true);
  assert.equal(landingPathForRole("Reviewer"), "/sinh-cau-hoi");
});

test("anonymous users only access public routes", () => {
  assert.equal(canAccessPath(null, "/trang-chu"), true);
  assert.equal(canAccessPath(null, "/gioi-thieu"), true);
  assert.equal(canAccessPath(null, "/sinh-cau-hoi"), false);
  assert.equal(canAccessPath(null, "/quan-ly"), false);
});

test("direct URL permission and landing path use the same route map", () => {
  assert.deepEqual(rolesForPath("/lam-de-thi/abc123"), ["Teacher", "Admin"]);
  assert.equal(landingPathForRole("Admin"), "/tong-quan");
  assert.equal(landingPathForRole("Admin", "/kiem-duyet?status=PENDING"), "/kiem-duyet?status=PENDING");
  assert.equal(landingPathForRole("Admin", "/sinh-cau-hoi"), "/tong-quan");
  assert.equal(landingPathForRole("Admin", "/lam-de-thi"), "/lam-de-thi");
  assert.equal(landingPathForRole("Teacher", "/duyet-ai"), "/sinh-cau-hoi");
});

test("protected app routes are declared in the central permission map", () => {
  assert.deepEqual(Object.keys(PROTECTED_ROUTE_ROLES), PROTECTED_APP_ROUTES);
});

test('teacher defaults and user editor only use backend assignable permissions', () => {
  assert.ok(ROLE_DEFAULT_PERMISSIONS.Teacher.every((key) => ASSIGNABLE_PERMISSIONS.includes(key)));
  assert.equal(ROLE_DEFAULT_PERMISSIONS.Reviewer, undefined);
  assert.deepEqual(
    assignablePermissions(['reviews.manage', 'admin.users', 'questions.comment', 'catalog.subjects.manage_own']),
    ['questions.review_subject', 'catalog.subjects.propose'],
  );
});

test('effective permissions respect revokes and legacy codes', () => {
  assert.equal(hasEffectivePermission({ role: 'Admin', permissions: [] }, 'questions.review_subject'), false);
  assert.equal(hasEffectivePermission({ role: 'Admin' }, 'admin.users'), true);
  assert.equal(hasEffectivePermission({ role: 'Teacher', permissions: [] }, 'questions.review_subject'), false);
  assert.equal(hasEffectivePermission({ role: 'Teacher', permissions: ['reviews.manage'] }, 'questions.review_subject'), true);
  assert.equal(hasEffectivePermission({ role: 'Teacher' }, 'questions.review_subject'), true);
  assert.equal(hasEffectivePermission(null, 'questions.review_subject'), false);
  assert.deepEqual(permissionsForUser({ role: 'Admin', permissions: ['questions.generate'] }), [...ROLE_DEFAULT_PERMISSIONS.Admin]);
});

test('revoked permissions hide routes and move the landing page', () => {
  const teacherWithoutGenerate = { role: 'Teacher', permissions: ['questions.manage_own', 'exams.manage_own'] };
  assert.equal(canAccessPath(teacherWithoutGenerate, '/sinh-cau-hoi'), false);
  assert.equal(canAccessPath(teacherWithoutGenerate, '/kiem-duyet'), false);
  assert.equal(canAccessPath(teacherWithoutGenerate, '/quan-ly'), true);
  assert.equal(landingPathForRole(teacherWithoutGenerate), '/quan-ly');
  assert.equal(landingPathForRole({ role: 'Teacher', permissions: [] }), '/ho-so');
  assert.equal(landingPathForRole({ role: 'Admin', permissions: [] }), '/tong-quan');
});

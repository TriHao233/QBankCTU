"""Idempotent V3 Final Bootstrap & Seed Runner (executed by one-shot `QBankCTU-migrate` container).

Runs Alembic `upgrade head` and idempotently seeds:
- Active QQAF-V1.0.0 rubric version (71 canonical criteria, weights 25/20/15/15/15/5/5, thresholds 90/75).
- Distributed GPU lease row `gpu:ollama:0`.
- Default CTU organizational hierarchy, 2 active subjects (CS + Economics) for cross-subject IDOR tests,
  official CLOs, and seeded user accounts + external OIDC identities + subject memberships.
"""
from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import select

from v3_platform.config import get_v3_settings
from v3_platform.db import unit_of_work
from v3_platform.models import (
    V3Chapter,
    V3CLO,
    V3ExternalIdentity,
    V3GpuLease,
    V3OrgUnit,
    V3PLO,
    V3Program,
    V3RubricVersion,
    V3Subject,
    V3SubjectMembership,
    V3User,
)


def run_alembic_upgrade() -> None:
    backend_root = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_root / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_root / "v3_alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", get_v3_settings().sqlalchemy_dsn)
    command.upgrade(alembic_cfg, "head")


def seed_reference_data() -> None:
    cfg = get_v3_settings()
    issuer = cfg.oidc_public_issuer

    with unit_of_work() as db:
        from modules.evaluation.qqaf_catalog import RUBRIC_HASH, RUBRIC_ID
        active = db.get(V3RubricVersion, RUBRIC_ID)
        if not active or not active.is_active or active.rubric_hash != RUBRIC_HASH:
            raise RuntimeError("V1.1 rubric migration required")

        # 2. GPU Distributed Lease Row
        if not db.get(V3GpuLease, "gpu:ollama:0"):
            db.add(V3GpuLease(resource_name="gpu:ollama:0", fencing_token=0))

        # 3. Org Units & Programs
        if not db.get(V3OrgUnit, "org-ctu-cict"):
            db.add(V3OrgUnit(id="org-ctu-cict", code="CICT", name="Trường Công nghệ Thông tin & Truyền thông (ĐHCT)", unit_type="SCHOOL"))
        if not db.get(V3OrgUnit, "org-ctu-econ"):
            db.add(V3OrgUnit(id="org-ctu-econ", code="ECON", name="Trường Kinh tế (ĐHCT)", unit_type="SCHOOL"))
        db.flush()
        if not db.get(V3Program, "prog-cs"):
            db.add(V3Program(id="prog-cs", code="7480101", name="Khoa học Máy tính", org_unit_id="org-ctu-cict"))
        if not db.get(V3Program, "prog-econ"):
            db.add(V3Program(id="prog-econ", code="7310101", name="Kinh tế học", org_unit_id="org-ctu-econ"))
        db.flush()
        if not db.get(V3PLO, "plo-cs-1"):
            db.add(V3PLO(id="plo-cs-1", program_id="prog-cs", code="PLO1", description="Vận dụng kiến thức khoa học máy tính và cấu trúc dữ liệu"))
        if not db.get(V3PLO, "plo-econ-1"):
            db.add(V3PLO(id="plo-econ-1", program_id="prog-econ", code="PLO1", description="Phân tích nguyên lý kinh tế vi mô và thị trường"))

        # 4. Two Distinct Active Subjects (proving cross-subject isolation & IDOR protection)
        if not db.get(V3Subject, "subj-ct177"):
            db.add(V3Subject(id="subj-ct177", code="CT177", name="Cấu trúc dữ liệu & Giải thuật", program_id="prog-cs", org_unit_id="org-ctu-cict", status="HOAT_DONG"))
        if not db.get(V3Subject, "subj-kt101"):
            db.add(V3Subject(id="subj-kt101", code="KT101", name="Kinh tế vi mô", program_id="prog-econ", org_unit_id="org-ctu-econ", status="HOAT_DONG"))
        db.flush()

        # Chapters & Official CLOs
        for ch_id, sid, idx, title in [
            ("ch-ct177-1", "subj-ct177", 1, "Ngăn xếp, Hàng đợi và Danh sách"),
            ("ch-ct177-2", "subj-ct177", 2, "Cây tìm kiếm nhị phân và Sắp xếp"),
            ("ch-ct177-3", "subj-ct177", 3, "Truy xuất thông tin, BM25 và CSDL"),
            ("ch-kt101-1", "subj-kt101", 1, "Quy luật cầu và Độ co giãn"),
        ]:
            if not db.get(V3Chapter, ch_id):
                db.add(V3Chapter(id=ch_id, subject_id=sid, order_index=idx, title=title))

        for cid, sid, code, desc, bmin, bmax, kws in [
            ("clo-ct177-1", "subj-ct177", "CLO1", "Giải thích và áp dụng cấu trúc dữ liệu tuyến tính (Stack, Queue) và cây tìm kiếm", 1, 4, ["stack", "queue", "lifo", "fifo", "bst", "ngăn xếp", "hàng đợi"]),
            ("clo-ct177-2", "subj-ct177", "CLO2", "Phân tích thuật toán sắp xếp, truy xuất BM25/RRF và đồng thời cơ sở dữ liệu", 2, 5, ["sort", "bm25", "rrf", "postgresql", "fencing", "skip locked"]),
            ("clo-kt101-1", "subj-kt101", "CLO1", "Phân tích độ co giãn của cầu theo giá và tác động tới tổng doanh thu", 1, 4, ["cầu", "co giãn", "doanh thu", "elasticity"]),
        ]:
            if not db.get(V3CLO, cid):
                db.add(V3CLO(id=cid, subject_id=sid, code=code, description=desc, bloom_target_min=bmin, bloom_target_max=bmax, keywords_json=kws, is_official=True))

        # 5. Users + OIDC Identities + Authoritative Subject Memberships
        users = [
            ("user-admin-001", "admin@ctu.edu.vn", "Quản trị viên CTU", "ADMIN", "CB0001", "org-ctu-cict", "sub-admin-001"),
            ("user-lead-001", "lead.cs@ctu.edu.vn", "TS. Nguyễn Văn Phụ Trách (CNTT)", "TEACHER", "CB1001", "org-ctu-cict", "sub-lead-001"),
            ("user-teacher-001", "teacher.cs@ctu.edu.vn", "ThS. Trần Thị Giảng Viên (CNTT)", "TEACHER", "CB1002", "org-ctu-cict", "sub-teacher-001"),
            ("user-teacher-002", "teacher.econ@ctu.edu.vn", "ThS. Lê Văn Kinh Tế (Kinh tế)", "TEACHER", "CB2001", "org-ctu-econ", "sub-teacher-002"),
        ]
        for uid, email, name, role, staff_code, org_id, sub in users:
            if not db.get(V3User, uid):
                db.add(V3User(id=uid, email=email, full_name=name, role=role, staff_code=staff_code, org_unit_id=org_id, is_active=True))
        db.flush()
        for uid, email, name, role, staff_code, org_id, sub in users:
            ext = db.execute(
                select(V3ExternalIdentity).where(V3ExternalIdentity.issuer == issuer, V3ExternalIdentity.subject_claim == sub)
            ).scalar_one_or_none()
            if ext is None:
                db.add(V3ExternalIdentity(id=f"ext-{uid}", user_id=uid, issuer=issuer, subject_claim=sub))
        db.flush()

        memberships = [
            ("mem-ct177-lead", "subj-ct177", "user-lead-001", "PHU_TRACH"),
            ("mem-ct177-teacher", "subj-ct177", "user-teacher-001", "THAM_GIA"),
            ("mem-kt101-lead", "subj-kt101", "user-teacher-002", "PHU_TRACH"),
        ]
        for mid, sid, uid, mrole in memberships:
            if not db.get(V3SubjectMembership, mid):
                db.add(V3SubjectMembership(id=mid, subject_id=sid, user_id=uid, member_role=mrole, is_active=True))


def main() -> None:
    print("Running Alembic migrations (upgrade head)...")
    run_alembic_upgrade()
    if os.environ.get("V3_SKIP_SEED", "false").lower() != "true":
        print("Seeding V3 reference data & OIDC identities...")
        seed_reference_data()
    print("QBankCTU V3 migration and bootstrap completed cleanly (exit 0).")


if __name__ == "__main__":
    main()

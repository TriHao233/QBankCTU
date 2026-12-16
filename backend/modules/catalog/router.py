from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status

from core.config import settings
from core.limiter import limiter
from core.dependencies import (
    CurrentUser,
    require_any_permission,
    require_authenticated,
    require_permissions,
)
from modules.catalog.evaluator_versions import (
    EvaluatorActivationPayload,
    EvaluatorBenchmarkPayload,
    EvaluatorVersionConflict,
    EvaluatorVersionPayload,
    EvaluatorVersionService,
    get_evaluator_version_service,
)
from modules.catalog.membership import LastSubjectLeadError
from modules.catalog.schemas import (
    AiModelActivationPayload,
    AiModelVersionActivationPayload,
    AiModelHealthCheckPayload,
    AiModelPayload,
    ChapterPayload,
    ChapterUpdatePayload,
    CloStatusPayload,
    EvaluationPolicyActivationPayload,
    EvaluationPolicyPayload,
    LearningOutcomePayload,
    LearningOutcomeUpdatePayload,
    OrgUnitPayload,
    OrgUnitUpdatePayload,
    ProgramPayload,
    ProgramUpdatePayload,
    PromptTemplateActivationPayload,
    PromptTemplatePayload,
    PromptTemplateTestPayload,
    SubjectMemberPayload,
    SubjectPayload,
    SubjectResponse,
    SubjectStatusPayload,
    SubjectUpdatePayload,
    SyllabusImportApplyPayload,
    SyllabusImportApplyResponse,
    SyllabusImportPreviewResponse,
)
from modules.catalog.organization import (
    OrganizationConflictError,
    OrganizationService,
    get_organization_service,
)
from modules.catalog.service import CatalogConflictError, CatalogService, get_catalog_service

router = APIRouter(prefix=f"{settings.api_prefix}/catalog", tags=["Catalog"])


def _translate(exc: Exception):
    if isinstance(exc, (CatalogConflictError, LastSubjectLeadError, OrganizationConflictError,
                        EvaluatorVersionConflict)):
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if isinstance(exc, LookupError):
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if isinstance(exc, PermissionError):
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    raise exc


# Admin quản trị danh mục; giảng viên phụ trách (PHU_TRACH) chỉnh chương và đề xuất CLO —
# quyền thành viên được kiểm tra trong service.
require_subject_manager = require_any_permission(
    "admin.catalog",
    "questions.review_subject",
)
require_catalog_admin = require_permissions("admin.catalog")
require_ai_config = require_any_permission("admin.ai_config", "admin.catalog")

require_subject_reader = require_any_permission(
    "admin.catalog",
    "catalog.subjects.propose",
    "questions.generate",
    "questions.manage_own",
    "questions.review_subject",
    "exams.manage_own",
)


@router.get("/overview")
def catalog_overview(
    user: CurrentUser = Depends(require_authenticated),
    service: CatalogService = Depends(get_catalog_service),
):
    return service.overview(user)


@router.get("/org-units/public")
@limiter.limit("30/minute")
def list_public_org_units(request: Request, service: OrganizationService = Depends(get_organization_service)):
    """Active units for the public registration form (names only, no member data)."""
    return {"items": [
        {key: item.get(key) for key in ("id", "code", "name", "unit_type", "parent_id")}
        for item in service.list_units(include_inactive=False)
    ]}


@router.get("/org-units")
def list_org_units(
    _user: CurrentUser = Depends(require_authenticated),
    service: OrganizationService = Depends(get_organization_service),
):
    return {"items": service.list_units()}


@router.post("/org-units", status_code=status.HTTP_201_CREATED)
def create_org_unit(
    payload: OrgUnitPayload,
    admin: CurrentUser = Depends(require_catalog_admin),
    service: OrganizationService = Depends(get_organization_service),
):
    try:
        return service.create_unit(payload, admin)
    except Exception as exc:
        _translate(exc)


@router.patch("/org-units/{unit_id}")
def update_org_unit(
    unit_id: str,
    payload: OrgUnitUpdatePayload,
    admin: CurrentUser = Depends(require_catalog_admin),
    service: OrganizationService = Depends(get_organization_service),
):
    try:
        return service.update_unit(unit_id, payload, admin)
    except Exception as exc:
        _translate(exc)


@router.get("/programs")
def list_programs(
    _user: CurrentUser = Depends(require_subject_reader),
    service: OrganizationService = Depends(get_organization_service),
):
    return {"items": service.list_programs()}


@router.post("/programs", status_code=status.HTTP_201_CREATED)
def create_program(
    payload: ProgramPayload,
    admin: CurrentUser = Depends(require_catalog_admin),
    service: OrganizationService = Depends(get_organization_service),
):
    try:
        return service.create_program(payload, admin)
    except Exception as exc:
        _translate(exc)


@router.patch("/programs/{program_id}")
def update_program(
    program_id: str,
    payload: ProgramUpdatePayload,
    admin: CurrentUser = Depends(require_catalog_admin),
    service: OrganizationService = Depends(get_organization_service),
):
    try:
        return service.update_program(program_id, payload, admin)
    except Exception as exc:
        _translate(exc)


@router.get("/runtime-config")
def runtime_config(
    _admin: CurrentUser = Depends(require_permissions("admin.catalog")),
    service: CatalogService = Depends(get_catalog_service),
):
    return service.runtime_config()


@router.get("/subjects", response_model=list[SubjectResponse])
def list_subjects(
    user: CurrentUser = Depends(require_subject_reader),
    service: CatalogService = Depends(get_catalog_service),
):
    return service.list_subjects(user)


@router.post("/subjects", response_model=SubjectResponse, status_code=status.HTTP_201_CREATED)
def create_subject(
    payload: SubjectPayload,
    user: CurrentUser = Depends(require_catalog_admin),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.create_subject(payload, user)
    except Exception as exc:
        _translate(exc)


@router.post("/subjects/proposals", response_model=SubjectResponse, status_code=status.HTTP_201_CREATED)
def propose_subject(
    payload: SubjectPayload,
    user: CurrentUser = Depends(require_permissions("catalog.subjects.propose")),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.propose_subject(payload, user)
    except Exception as exc:
        _translate(exc)


@router.post("/subjects/{subject_id}/status", response_model=SubjectResponse)
def set_subject_status(
    subject_id: str,
    payload: SubjectStatusPayload,
    user: CurrentUser = Depends(require_catalog_admin),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.set_subject_status(subject_id, payload.status, payload.reason or "", user)
    except Exception as exc:
        _translate(exc)


@router.get("/subjects/{subject_id}/members")
def list_subject_members(
    subject_id: str,
    user: CurrentUser = Depends(require_subject_reader),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return {"items": service.list_members(subject_id, user)}
    except Exception as exc:
        _translate(exc)


@router.put("/subjects/{subject_id}/members")
def set_subject_member(
    subject_id: str,
    payload: SubjectMemberPayload,
    user: CurrentUser = Depends(require_catalog_admin),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return {"items": service.set_member(subject_id, payload.user_id, payload.member_role, user)}
    except Exception as exc:
        _translate(exc)


@router.delete("/subjects/{subject_id}/members/{user_id}")
def remove_subject_member(
    subject_id: str,
    user_id: str,
    user: CurrentUser = Depends(require_catalog_admin),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return {"items": service.remove_member(subject_id, user_id, user)}
    except Exception as exc:
        _translate(exc)


@router.patch("/subjects/{subject_id}", response_model=SubjectResponse)
def update_subject(
    subject_id: str,
    payload: SubjectUpdatePayload,
    user: CurrentUser = Depends(require_catalog_admin),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.update_subject(subject_id, payload, user)
    except Exception as exc:
        _translate(exc)


@router.delete("/subjects/{subject_id}", response_model=SubjectResponse)
def deactivate_subject(
    subject_id: str,
    user: CurrentUser = Depends(require_catalog_admin),
    service: CatalogService = Depends(get_catalog_service),
):
    """Xoá mềm: học phần bị ẩn khỏi danh sách chọn nhưng dữ liệu liên quan vẫn giữ nguyên."""
    try:
        return service.deactivate_subject(subject_id, user)
    except Exception as exc:
        _translate(exc)


@router.post("/subjects/{subject_id}/chapters", response_model=SubjectResponse, status_code=status.HTTP_201_CREATED)
def add_chapter(
    subject_id: str,
    payload: ChapterPayload,
    user: CurrentUser = Depends(require_subject_manager),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.add_chapter(subject_id, payload, user)
    except Exception as exc:
        _translate(exc)


@router.patch("/subjects/{subject_id}/chapters/{chapter_id}", response_model=SubjectResponse)
def update_chapter(
    subject_id: str,
    chapter_id: str,
    payload: ChapterUpdatePayload,
    user: CurrentUser = Depends(require_subject_manager),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.update_chapter(subject_id, chapter_id, payload, user)
    except Exception as exc:
        _translate(exc)


@router.post("/subjects/{subject_id}/learning-outcomes", response_model=SubjectResponse, status_code=status.HTTP_201_CREATED)
def add_learning_outcome(
    subject_id: str,
    payload: LearningOutcomePayload,
    user: CurrentUser = Depends(require_subject_manager),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.add_learning_outcome(subject_id, payload, user)
    except Exception as exc:
        _translate(exc)


@router.patch("/subjects/{subject_id}/learning-outcomes/{clo_id}", response_model=SubjectResponse)
def update_learning_outcome(
    subject_id: str,
    clo_id: str,
    payload: LearningOutcomeUpdatePayload,
    user: CurrentUser = Depends(require_catalog_admin),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.update_learning_outcome(subject_id, clo_id, payload, user)
    except Exception as exc:
        _translate(exc)


@router.post("/subjects/{subject_id}/learning-outcomes/{clo_id}/status", response_model=SubjectResponse)
def set_learning_outcome_status(
    subject_id: str,
    clo_id: str,
    payload: CloStatusPayload,
    user: CurrentUser = Depends(require_catalog_admin),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.set_clo_status(subject_id, clo_id, payload.status, payload.reason or "", user)
    except Exception as exc:
        _translate(exc)


@router.post(
    "/subjects/{subject_id}/syllabus-import/preview",
    response_model=SyllabusImportPreviewResponse,
)
async def preview_syllabus_import(
    subject_id: str,
    file: UploadFile = File(...),
    user: CurrentUser = Depends(require_subject_manager),
    service: CatalogService = Depends(get_catalog_service),
):
    """Parse a CTU English course-outline PDF into editable chapter/CLO drafts."""
    filename = (file.filename or "").strip()
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Chỉ nhận file PDF đề cương")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="File đề cương trống")
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File đề cương vượt quá 15 MB")
    try:
        return service.preview_syllabus_import(
            subject_id,
            data,
            filename=filename,
            viewer=user,
        )
    except Exception as exc:
        _translate(exc)


@router.post(
    "/subjects/{subject_id}/syllabus-import/apply",
    response_model=SyllabusImportApplyResponse,
)
def apply_syllabus_import(
    subject_id: str,
    payload: SyllabusImportApplyPayload,
    user: CurrentUser = Depends(require_subject_manager),
    service: CatalogService = Depends(get_catalog_service),
):
    """Create missing chapters/CLOs on the subject from a reviewed syllabus draft."""
    try:
        return service.apply_syllabus_import(subject_id, payload, user)
    except Exception as exc:
        _translate(exc)


@router.get("/ai-models")
def list_ai_models(
    _admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    return {"items": service.list_ai_models()}


@router.get("/ai-models/available")
def list_available_ai_models(
    capability: str = "QUESTION_GENERATION",
    _user: CurrentUser = Depends(require_authenticated),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.available_ai_models(capability)
    except Exception as exc:
        _translate(exc)


@router.post("/ai-models", status_code=status.HTTP_201_CREATED)
def create_ai_model(
    payload: AiModelPayload,
    admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.save_ai_model(payload, create=True, viewer=admin)
    except Exception as exc:
        _translate(exc)


@router.put("/ai-models/{model_code}")
def update_ai_model(
    model_code: str,
    payload: AiModelPayload,
    admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    if model_code.strip().lower() != payload.model_code:
        raise HTTPException(status_code=400, detail="Mã mô hình không khớp")
    try:
        return service.save_ai_model(payload, create=False, viewer=admin)
    except Exception as exc:
        _translate(exc)


@router.post("/ai-models/active")
def set_ai_model_active(
    payload: AiModelActivationPayload,
    admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.set_ai_model_active(payload, viewer=admin)
    except Exception as exc:
        _translate(exc)


@router.get("/ai-models/{model_code}/versions")
def list_ai_model_versions(
    model_code: str,
    _admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return {"items": service.list_ai_model_versions(model_code)}
    except Exception as exc:
        _translate(exc)


@router.post("/ai-models/version/active")
def activate_ai_model_version(
    payload: AiModelVersionActivationPayload,
    _admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.activate_ai_model_version(payload, actor_id=_admin.id)
    except Exception as exc:
        _translate(exc)


@router.post("/ai-models/health-check")
async def check_ai_model_health(
    payload: AiModelHealthCheckPayload,
    _admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    return await service.check_ai_model_health(payload)


@router.get("/prompt-templates")
def list_prompt_templates(
    _admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    return {"items": service.list_prompt_templates()}


@router.post("/prompt-templates", status_code=status.HTTP_201_CREATED)
def save_prompt_template(
    payload: PromptTemplatePayload,
    admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    return service.save_prompt_template(payload, viewer=admin)


@router.post("/prompt-templates/active")
def activate_prompt_template(
    payload: PromptTemplateActivationPayload,
    admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.activate_prompt_template(payload, viewer=admin)
    except Exception as exc:
        _translate(exc)


@router.post("/prompt-templates/test-build")
def test_prompt_template(
    payload: PromptTemplateTestPayload,
    _admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.test_prompt_template(payload)
    except Exception as exc:
        _translate(exc)


@router.get("/evaluation-policies")
def list_evaluation_policies(
    _admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    return {"items": service.list_evaluation_policies()}


@router.post("/evaluation-policies", status_code=status.HTTP_201_CREATED)
def save_evaluation_policy(
    payload: EvaluationPolicyPayload,
    admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    return service.save_evaluation_policy(payload, viewer=admin)


@router.post("/evaluation-policies/active")
def activate_evaluation_policy(
    payload: EvaluationPolicyActivationPayload,
    admin: CurrentUser = Depends(require_ai_config),
    service: CatalogService = Depends(get_catalog_service),
):
    try:
        return service.activate_evaluation_policy(payload, viewer=admin)
    except Exception as exc:
        _translate(exc)


@router.get("/evaluator-versions")
def list_evaluator_versions(
    _admin: CurrentUser = Depends(require_ai_config),
    service: EvaluatorVersionService = Depends(get_evaluator_version_service),
):
    return {"items": service.list()}


@router.post("/evaluator-versions", status_code=status.HTTP_201_CREATED)
def create_evaluator_version(
    payload: EvaluatorVersionPayload,
    admin: CurrentUser = Depends(require_ai_config),
    service: EvaluatorVersionService = Depends(get_evaluator_version_service),
):
    try:
        return service.create(payload, admin)
    except Exception as exc:
        _translate(exc)


@router.put("/evaluator-versions/{code}/benchmark")
def attach_evaluator_benchmark(
    code: str,
    payload: EvaluatorBenchmarkPayload,
    admin: CurrentUser = Depends(require_ai_config),
    service: EvaluatorVersionService = Depends(get_evaluator_version_service),
):
    try:
        return service.attach_benchmark(code, payload, admin)
    except Exception as exc:
        _translate(exc)


@router.post("/evaluator-versions/{code}/activate")
def activate_evaluator_version(
    code: str,
    payload: EvaluatorActivationPayload,
    admin: CurrentUser = Depends(require_ai_config),
    service: EvaluatorVersionService = Depends(get_evaluator_version_service),
):
    try:
        return service.activate(code, payload, admin)
    except Exception as exc:
        _translate(exc)

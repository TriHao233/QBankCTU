"""Server-Side OIDC RS256 JWKS Authentication & Database-Authoritative RBAC/Membership (FIX-01).

Security Invariants:
- Verifies RS256 JWT signature, `iss`, `aud`, `exp`, and JTI revocation against `QBankCTU-auth`.
- Handles JWKS key rotation cleanly when a new `kid` appears.
- Loads `V3User` and `V3SubjectMembership` strictly from PostgreSQL — NEVER trusts any
  client-supplied role, subject_role, authorized_subject_ids, or sole-lecturer flags.
- Admin role can administer catalog/users/audit/jobs but NEVER approve/review questions (BR-010).
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

import httpx
import jwt
from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from v3_platform.config import get_v3_settings
from v3_platform.db import get_db_session
from v3_platform.models import V3ExternalIdentity, V3SubjectMembership, V3User

_JWKS_CACHE: dict[str, Any] = {"keys_by_kid": {}, "fetched_at": 0.0}


def _fetch_jwks(force: bool = False) -> dict[str, Any]:
    now = time.monotonic()
    if not force and _JWKS_CACHE["keys_by_kid"] and (now - _JWKS_CACHE["fetched_at"]) < 120.0:
        return _JWKS_CACHE["keys_by_kid"]
    cfg = get_v3_settings()
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(f"{cfg.oidc_internal_url}/jwks.json")
            resp.raise_for_status()
            keys = resp.json().get("keys", [])
            mapping = {k["kid"]: jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(k)) for k in keys if "kid" in k}
            _JWKS_CACHE["keys_by_kid"] = mapping
            _JWKS_CACHE["fetched_at"] = now
            return mapping
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"OIDC JWKS unavailable: {exc}") from exc


def _check_jti_revoked(jti: str) -> bool:
    if not jti:
        return True
    cfg = get_v3_settings()
    try:
        with httpx.Client(timeout=3.0) as client:
            resp = client.get(f"{cfg.oidc_internal_url}/introspect-revoked/{jti}")
            if resp.status_code == 200:
                return resp.json().get("revoked") is not False
    except Exception:
        pass
    raise HTTPException(503, "Cannot verify revocation status")


def verify_oidc_token(token: str) -> dict[str, Any]:
    cfg = get_v3_settings()
    try:
        header = jwt.get_unverified_header(token)
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Malformed JWT header") from exc

    kid = header.get("kid")
    if not isinstance(kid, str):
        raise HTTPException(401, "Missing key identifier")
    keys = _fetch_jwks(force=False)
    if kid not in keys:
        keys = _fetch_jwks(force=True)
    if kid not in keys:
        raise HTTPException(status_code=401, detail="Unknown JWT signing key (kid)")

    try:
        claims = jwt.decode(
            token,
            keys[kid],
            algorithms=["RS256"],
            audience=cfg.oidc_client_id,
            issuer=cfg.oidc_public_issuer,
            options={"require": ["exp", "iat", "sub", "iss", "aud", "jti"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=401, detail="Access token expired") from exc
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid OIDC token") from exc

    if claims.get("token_use") != "access":
        raise HTTPException(status_code=401, detail="Expected OIDC access token")
    if _check_jti_revoked(str(claims.get("jti") or "")):
        raise HTTPException(status_code=401, detail="Access token revoked")
    return claims


@dataclass(frozen=True)
class AuthenticatedActor:
    user_id: str
    email: str
    full_name: str
    role: str  # 'ADMIN' | 'TEACHER'
    subject_memberships: dict[str, str]  # subject_id -> 'PHU_TRACH' | 'THAM_GIA'

    @property
    def is_admin(self) -> bool:
        return self.role == "ADMIN"

    @property
    def authorized_subject_ids(self) -> set[str]:
        return set(self.subject_memberships.keys())

    def require_subject_access(self, subject_id: str, *, allow_admin_read: bool = False) -> str:
        """Server-side subject authorization (FIX-01). Never reads client payload claims."""
        if self.is_admin:
            if allow_admin_read:
                return "ADMIN"
            raise HTTPException(status_code=403, detail="Admin cannot perform lecturer academic mutations")
        member_role = self.subject_memberships.get(subject_id)
        if not member_role:
            raise HTTPException(status_code=403, detail="Forbidden: user is not an active member of this subject")
        return member_role

    def require_teacher(self) -> None:
        if self.is_admin or self.role != "TEACHER":
            raise HTTPException(status_code=403, detail="Forbidden: lecturer role required (Admin prohibited)")

    def require_admin(self) -> None:
        if not self.is_admin:
            raise HTTPException(status_code=403, detail="Forbidden: Admin role required")


def _resolve_actor_from_token(token: str, db: Session) -> AuthenticatedActor:
    claims = verify_oidc_token(token)
    iss = str(claims["iss"])
    sub = str(claims["sub"])

    ext = db.execute(
        select(V3ExternalIdentity).where(
            V3ExternalIdentity.issuer == iss,
            V3ExternalIdentity.subject_claim == sub,
        )
    ).scalar_one_or_none()
    if ext is None:
        raise HTTPException(status_code=403, detail="External identity is not linked")
    else:
        user = db.get(V3User, ext.user_id)
        if user is None or not user.is_active:
            raise HTTPException(status_code=403, detail="Account inactive in QBankCTU")

    memberships = db.execute(
        select(V3SubjectMembership).where(
            V3SubjectMembership.user_id == user.id,
            V3SubjectMembership.is_active.is_(True),
        )
    ).scalars().all()
    membership_map = {m.subject_id: m.member_role for m in memberships}
    return AuthenticatedActor(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        subject_memberships=membership_map,
    )


def get_current_actor(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db_session),
) -> AuthenticatedActor:
    """Authenticate request via Authorization Bearer header."""
    token = ""
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required (OIDC Bearer token)")
    return _resolve_actor_from_token(token, db)

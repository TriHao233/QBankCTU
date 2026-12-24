"""QBankCTU V3 Local OIDC Identity Provider (OpenID Connect Core 1.0 + RFC 7636 PKCE + RS256 JWKS).

Provides standard OIDC Discovery, RS256 JWKS with key rotation, Authorization Code + PKCE (S256),
Refresh Token rotation, Token Revocation, UserInfo, and PostgreSQL-backed account lifecycle
inside its own isolated `auth_oidc` schema (~45 MiB RAM footprint for 7.65 GiB WSL2 Demo budget).

Security Invariants:
- Issues ONLY identity claims (iss, sub, aud, exp, iat, jti, email, name, nonce).
- NEVER embeds authoritative subject_membership or RBAC bypass flags in tokens (FIX-01).
- Verifies PKCE S256 code_verifier cryptographically on /token exchange.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import html
import re
import json
import os
import secrets
import time
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import urlencode

import bcrypt
import jwt
import psycopg
import structlog
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI, Form, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, EmailStr, Field

logger = structlog.get_logger("qbankctu.auth")

POSTGRES_DSN = os.environ.get("AUTH_POSTGRES_DSN", os.environ.get("POSTGRES_DSN", "postgresql://qbankctu:qbankctu_dev_pass@postgres:5432/qbankctu"))
PUBLIC_ISSUER = os.environ.get("OIDC_PUBLIC_ISSUER", "http://localhost:8085").rstrip("/")
CLIENT_ID = os.environ.get("OIDC_CLIENT_ID", "qbankctu-web")
ALLOWED_REDIRECTS = {
    u.strip()
    for u in os.environ.get(
        "OIDC_ALLOWED_REDIRECTS",
        "http://localhost:8080/auth/callback,http://localhost:5173/auth/callback,http://localhost/auth/callback,http://127.0.0.1:8080/auth/callback",
    ).split(",")
    if u.strip()
}
ALLOWED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "OIDC_ALLOWED_ORIGINS",
        "http://localhost:8080,http://127.0.0.1:8080,http://localhost:5173",
    ).split(",")
    if o.strip()
]
ACCESS_TOKEN_TTL_SEC = int(os.environ.get("OIDC_ACCESS_TTL_SEC", "3600"))
REFRESH_TOKEN_TTL_SEC = int(os.environ.get("OIDC_REFRESH_TTL_SEC", "86400"))
ADMIN_BOOTSTRAP_SECRET = os.environ.get("OIDC_ADMIN_SECRET", "qbankctu-oidc-internal-admin")
RATE_LIMIT_PER_MIN = int(os.environ.get("OIDC_RATE_LIMIT_PER_MIN", "60"))

# Lightweight per-IP sliding-window rate limiter protecting /authorize & /token
_RATE_BUCKETS: dict[str, list[float]] = {}


def _enforce_rate_limit(request: Request, bucket: str) -> None:
    ip = (request.client.host if request.client else "unknown") or "unknown"
    key = f"{bucket}:{ip}"
    now = time.monotonic()
    window_start = now - 60.0
    hits = [ts for ts in _RATE_BUCKETS.get(key, []) if ts >= window_start]
    if len(hits) >= RATE_LIMIT_PER_MIN:
        logger.warning("oidc_rate_limited", bucket=bucket, ip=ip, limit=RATE_LIMIT_PER_MIN)
        raise HTTPException(status_code=429, detail="Too many authentication requests; retry later")
    hits.append(now)
    _RATE_BUCKETS[key] = hits


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _generate_rsa_keypair() -> tuple[str, str, dict[str, str]]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("ascii")
    pub_nums = private_key.public_key().public_numbers()
    n_bytes = pub_nums.n.to_bytes((pub_nums.n.bit_length() + 7) // 8, "big")
    e_bytes = pub_nums.e.to_bytes((pub_nums.e.bit_length() + 7) // 8, "big")
    kid = f"qbankctu-{secrets.token_hex(8)}"
    jwk = {
        "kty": "RSA",
        "use": "sig",
        "alg": "RS256",
        "kid": kid,
        "n": _b64url(n_bytes),
        "e": _b64url(e_bytes),
    }
    return kid, pem, jwk


def _conn() -> psycopg.Connection:
    return psycopg.connect(POSTGRES_DSN, autocommit=False)


def _init_schema() -> None:
    with _conn() as conn:
        conn.execute("CREATE SCHEMA IF NOT EXISTS auth_oidc;")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS auth_oidc.signing_keys (
                kid TEXT PRIMARY KEY,
                private_pem TEXT NOT NULL,
                public_jwk JSONB NOT NULL,
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            CREATE TABLE IF NOT EXISTS auth_oidc.accounts (
                sub TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            CREATE TABLE IF NOT EXISTS auth_oidc.auth_codes (
                code TEXT PRIMARY KEY,
                sub TEXT NOT NULL REFERENCES auth_oidc.accounts(sub),
                client_id TEXT NOT NULL,
                redirect_uri TEXT NOT NULL,
                code_challenge TEXT NOT NULL,
                code_challenge_method TEXT NOT NULL,
                nonce TEXT,
                scope TEXT NOT NULL,
                expires_at BIGINT NOT NULL,
                consumed BOOLEAN NOT NULL DEFAULT FALSE
            );
            CREATE TABLE IF NOT EXISTS auth_oidc.refresh_tokens (
                token_hash TEXT PRIMARY KEY,
                sub TEXT NOT NULL REFERENCES auth_oidc.accounts(sub),
                client_id TEXT NOT NULL,
                family_id TEXT,
                expires_at BIGINT NOT NULL,
                revoked BOOLEAN NOT NULL DEFAULT FALSE
            );
            ALTER TABLE auth_oidc.refresh_tokens ADD COLUMN IF NOT EXISTS family_id TEXT;
            CREATE TABLE IF NOT EXISTS auth_oidc.revoked_jtis (
                jti TEXT PRIMARY KEY,
                expires_at BIGINT NOT NULL
            );
            """
        )
        row = conn.execute("SELECT kid FROM auth_oidc.signing_keys WHERE is_active = TRUE LIMIT 1").fetchone()
        if row is None:
            kid, pem, jwk = _generate_rsa_keypair()
            conn.execute(
                "INSERT INTO auth_oidc.signing_keys (kid, private_pem, public_jwk, is_active) VALUES (%s, %s, %s::jsonb, TRUE)",
                (kid, pem, json.dumps(jwk)),
            )
            logger.info("oidc_signing_key_initialized", kid=kid)

        # Seed default demo/test accounts cleanly if accounts table is empty (idempotent)
        cnt = conn.execute("SELECT count(*) FROM auth_oidc.accounts").fetchone()[0]
        if cnt == 0:
            default_pw = os.environ.get("OIDC_SEED_PASSWORD", "QBankCTU@2026!")
            seed_users = [
                ("sub-admin-001", "admin@ctu.edu.vn", "Quản trị viên CTU"),
                ("sub-lead-001", "lead.cs@ctu.edu.vn", "TS. Nguyễn Văn Phụ Trách (CNTT)"),
                ("sub-teacher-001", "teacher.cs@ctu.edu.vn", "ThS. Trần Thị Giảng Viên (CNTT)"),
                ("sub-teacher-002", "teacher.econ@ctu.edu.vn", "ThS. Lê Văn Kinh Tế (Kinh tế)"),
            ]
            pw_hash = bcrypt.hashpw(default_pw.encode("utf-8"), bcrypt.gensalt()).decode("ascii")
            for sub, email, name in seed_users:
                conn.execute(
                    """
                    INSERT INTO auth_oidc.accounts (sub, email, full_name, password_hash, is_active)
                    VALUES (%s, %s, %s, %s, TRUE)
                    ON CONFLICT (email) DO NOTHING
                    """,
                    (sub, email, name, pw_hash),
                )
            logger.info("oidc_seed_accounts_created", count=len(seed_users))
        conn.commit()


def _get_active_signing_key(conn: psycopg.Connection) -> tuple[str, str]:
    row = conn.execute(
        "SELECT kid, private_pem FROM auth_oidc.signing_keys WHERE is_active = TRUE ORDER BY created_at DESC LIMIT 1"
    ).fetchone()
    if not row:
        raise HTTPException(status_code=500, detail="No active OIDC signing key")
    return str(row[0]), str(row[1])


def _issue_tokens(
    conn: psycopg.Connection,
    *,
    sub: str,
    email: str,
    full_name: str,
    client_id: str,
    nonce: str | None = None,
    family_id: str | None = None,
) -> dict[str, Any]:
    kid, pem = _get_active_signing_key(conn)
    now = int(time.time())
    jti = secrets.token_hex(16)
    base_claims: dict[str, Any] = {
        "iss": PUBLIC_ISSUER,
        "sub": sub,
        "aud": client_id,
        "iat": now,
        "exp": now + ACCESS_TOKEN_TTL_SEC,
        "jti": jti,
        "email": email,
        "name": full_name,
    }
    access_token = jwt.encode({**base_claims, "token_use": "access"}, pem, algorithm="RS256", headers={"kid": kid})
    id_claims = {**base_claims, "token_use": "id"}
    if nonce:
        id_claims["nonce"] = nonce
    id_token = jwt.encode(id_claims, pem, algorithm="RS256", headers={"kid": kid})

    raw_refresh = secrets.token_urlsafe(40)
    refresh_hash = hashlib.sha256(raw_refresh.encode("utf-8")).hexdigest()
    fam = family_id or secrets.token_hex(16)
    conn.execute(
        "INSERT INTO auth_oidc.refresh_tokens (token_hash, sub, client_id, family_id, expires_at) VALUES (%s, %s, %s, %s, %s)",
        (refresh_hash, sub, client_id, fam, now + REFRESH_TOKEN_TTL_SEC),
    )
    return {
        "token_type": "Bearer",
        "expires_in": ACCESS_TOKEN_TTL_SEC,
        "access_token": access_token,
        "id_token": id_token,
        "refresh_token": raw_refresh,
        "scope": "openid profile email",
    }


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Retry schema init on container startup while Postgres becomes ready
    for attempt in range(20):
        try:
            _init_schema()
            break
        except (psycopg.Error, OSError) as exc:
            logger.warning("oidc_db_wait", attempt=attempt + 1, error=str(exc))
            await asyncio.sleep(1.5)
    yield


app = FastAPI(title="QBankCTU V3 OIDC Provider", version="3.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
def health() -> dict[str, Any]:
    with _conn() as conn:
        conn.execute("SELECT 1")
    return {"status": "healthy", "issuer": PUBLIC_ISSUER}


@app.get("/.well-known/openid-configuration")
def discovery() -> dict[str, Any]:
    return {
        "issuer": PUBLIC_ISSUER,
        "authorization_endpoint": f"{PUBLIC_ISSUER}/authorize",
        "token_endpoint": f"{PUBLIC_ISSUER}/token",
        "userinfo_endpoint": f"{PUBLIC_ISSUER}/userinfo",
        "jwks_uri": f"{PUBLIC_ISSUER}/jwks.json",
        "revocation_endpoint": f"{PUBLIC_ISSUER}/revoke",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "subject_types_supported": ["public"],
        "id_token_signing_alg_values_supported": ["RS256"],
        "scopes_supported": ["openid", "profile", "email"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none", "client_secret_post"],
    }


@app.get("/jwks.json")
def jwks() -> dict[str, Any]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT public_jwk FROM auth_oidc.signing_keys ORDER BY created_at DESC LIMIT 3"
        ).fetchall()
    return {"keys": [r[0] for r in rows]}


@app.get("/authorize", response_class=HTMLResponse)
def authorize_form(
    response_type: str = Query(...),
    client_id: str = Query(...),
    redirect_uri: str = Query(...),
    code_challenge: str = Query(...),
    code_challenge_method: str = Query("S256"),
    scope: str = Query("openid profile email"),
    state: str = Query(""),
    nonce: str = Query(""),
) -> HTMLResponse:
    if response_type != "code" or client_id != CLIENT_ID:
        raise HTTPException(status_code=400, detail="Invalid OIDC response_type or client_id")
    if redirect_uri not in ALLOWED_REDIRECTS:
        raise HTTPException(status_code=400, detail="Untrusted redirect_uri")
    if code_challenge_method != "S256" or not re.fullmatch(r"[A-Za-z0-9_-]{43}", code_challenge) or not state or not nonce:
        raise HTTPException(status_code=400, detail="PKCE S256 code_challenge is mandatory")

    return _login_page(client_id, redirect_uri, code_challenge, scope, state, nonce)


def _login_page(client_id: str, redirect_uri: str, code_challenge: str, scope: str,
                state: str, nonce: str, *, denied: bool = False) -> HTMLResponse:
    notice = ('<p class="auth-notice auth-notice--error" role="alert">'
              'Đăng nhập chưa thành công. Hãy kiểm tra email, mật khẩu và tình trạng tài khoản.</p>'
              if denied else "")
    e = html.escape
    web = e(redirect_uri.rsplit("/auth/callback", 1)[0])
    page = f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><title>Đăng nhập QBankCTU</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="strict-origin">
<link rel="stylesheet" href="{web}/login.css">
<style>*{{box-sizing:border-box}}body,h1,h2,p{{margin:0}}a{{text-decoration:none}}
.login-page .field-input{{padding-left:14px}}.login-page .btn-submit{{background:#006eb5}}
</style></head><body><div class="login-page">
<header class="topbar"><a href="{web}/trang-chu" class="topbar-brand">
<img class="topbar-logo" src="{web}/images/qbankctu-logo.png" alt="QBankCTU">
<div><span class="topbar-title">QBankCTU</span><span class="topbar-sub">Đại Học Cần Thơ</span></div></a>
<a class="topbar-back" href="{web}/trang-chu">← Trang chủ</a></header>
<main class="auth-wrapper"><div class="auth-card"><div class="auth-panel auth-panel--left" tabindex="0">
<div class="panel-content"><div class="panel-badge">Ngân hàng câu hỏi AI</div>
<h2 class="panel-heading">Chào mừng bạn<br>trở lại QBankCTU</h2>
<p class="panel-desc">Đăng nhập để truy cập hệ thống sinh và quản lý ngân hàng câu hỏi thông minh của Đại học Cần Thơ.</p>
<div class="panel-stats"><div class="ps-item"><span class="ps-num">Multi-LLM</span>
<span class="ps-label">Đánh giá AI đa mô hình</span></div><div class="ps-divider"></div>
<div class="ps-item"><span class="ps-num">Bloom</span><span class="ps-label">Phân loại tư duy</span></div></div></div>
<div class="panel-deco" aria-hidden="true"><div class="deco-circle deco-circle--1"></div>
<div class="deco-circle deco-circle--2"></div></div></div>
<div class="auth-panel auth-panel--right"><div class="form-wrap"><div class="form-header">
<h1 class="form-title">Đăng nhập</h1><p class="form-subtitle">Cổng xác thực QBankCTU · OIDC</p></div>
{notice}<form method="post" action="/authorize" class="auth-form">
<input type="hidden" name="client_id" value="{e(client_id)}"/>
<input type="hidden" name="redirect_uri" value="{e(redirect_uri)}"/>
<input type="hidden" name="code_challenge" value="{e(code_challenge)}"/>
<input type="hidden" name="code_challenge_method" value="S256"/>
<input type="hidden" name="scope" value="{e(scope)}"/>
<input type="hidden" name="state" value="{e(state)}"/>
<input type="hidden" name="nonce" value="{e(nonce)}"/>
<div class="field-group"><label class="field-label" for="email">Email</label>
<input class="field-input" id="email" type="email" name="email" autocomplete="username" required/></div>
<div class="field-group"><label class="field-label" for="password">Mật khẩu</label>
<input class="field-input" id="password" type="password" name="password" autocomplete="current-password" required/></div>
<button type="submit" class="btn-submit">Đăng nhập OIDC (PKCE S256)</button>
</form></div></div></div></main></div></body></html>"""
    return HTMLResponse(page, status_code=401 if denied else 200, headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"})


@app.post("/authorize")
def authorize_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    client_id: str = Form(...),
    redirect_uri: str = Form(...),
    code_challenge: str = Form(...),
    code_challenge_method: str = Form("S256"),
    scope: str = Form("openid profile email"),
    state: str = Form(""),
    nonce: str = Form(""),
):
    _enforce_rate_limit(request, "authorize")
    if (not state or not nonce or not re.fullmatch(r"[A-Za-z0-9_-]{43}", code_challenge)
            or request.headers.get("origin") != PUBLIC_ISSUER):
        raise HTTPException(400, "Invalid authorization request")
    if client_id != CLIENT_ID or redirect_uri not in ALLOWED_REDIRECTS or code_challenge_method != "S256":
        raise HTTPException(status_code=400, detail="Invalid OIDC authorization request")

    with _conn() as conn:
        row = conn.execute(
            "SELECT sub, password_hash, is_active FROM auth_oidc.accounts WHERE lower(email) = lower(%s)",
            (email.strip(),),
        ).fetchone()
        if len(password.encode()) > 72 or not row or not row[2] or not bcrypt.checkpw(password.encode("utf-8"), str(row[1]).encode("utf-8")):
            if "text/html" in request.headers.get("accept", ""):
                return _login_page(client_id, redirect_uri, code_challenge, scope, state, nonce, denied=True)
            raise HTTPException(status_code=401, detail="Invalid credentials or inactive account")
        code = secrets.token_urlsafe(32)
        conn.execute(
            """
            INSERT INTO auth_oidc.auth_codes
                (code, sub, client_id, redirect_uri, code_challenge, code_challenge_method, nonce, scope, expires_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (code, str(row[0]), client_id, redirect_uri, code_challenge, "S256", nonce or None, scope, int(time.time()) + 300),
        )
        conn.commit()

    qs = urlencode({"code": code, "state": state})
    return RedirectResponse(url=f"{redirect_uri}?{qs}", status_code=302)


def _check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin not in ALLOWED_ORIGINS:
        raise HTTPException(403, "Untrusted origin")


@app.post("/token")
async def token_endpoint(request: Request) -> JSONResponse:
    _enforce_rate_limit(request, "token")
    _check_origin(request)
    ctype = request.headers.get("content-type", "")
    if "application/json" in ctype:
        body = await request.json()
    else:
        form = await request.form()
        body = dict(form)

    grant_type = str(body.get("grant_type") or "")
    client_id = str(body.get("client_id") or CLIENT_ID)
    if client_id != CLIENT_ID:
        raise HTTPException(status_code=400, detail="Unknown client_id")

    with _conn() as conn:
        if grant_type == "authorization_code":
            code = str(body.get("code") or "")
            redirect_uri = str(body.get("redirect_uri") or "")
            code_verifier = str(body.get("code_verifier") or "")
            row = conn.execute(
                """
                SELECT ac.sub, ac.redirect_uri, ac.code_challenge, ac.nonce, ac.expires_at, ac.consumed,
                       u.email, u.full_name, u.is_active
                FROM auth_oidc.auth_codes ac
                JOIN auth_oidc.accounts u ON u.sub = ac.sub
                WHERE ac.code = %s AND ac.client_id = %s
                FOR UPDATE
                """,
                (code, client_id),
            ).fetchone()
            if not row or row[5] or int(row[4]) < int(time.time()) or not row[8]:
                raise HTTPException(status_code=400, detail="Invalid, expired, or consumed authorization code")
            if str(row[1]) != redirect_uri:
                raise HTTPException(status_code=400, detail="redirect_uri mismatch")
            if not re.fullmatch(r"[a-zA-Z0-9._~-]{43,128}", code_verifier):
                raise HTTPException(400, "Invalid PKCE verifier")
            expected_challenge = _b64url(hashlib.sha256(code_verifier.encode("ascii")).digest())
            if not secrets.compare_digest(expected_challenge, str(row[2])):
                raise HTTPException(status_code=400, detail="PKCE S256 verification failed")
            conn.execute("UPDATE auth_oidc.auth_codes SET consumed = TRUE WHERE code = %s", (code,))
            tokens = _issue_tokens(
                conn,
                sub=str(row[0]),
                email=str(row[6]),
                full_name=str(row[7]),
                client_id=client_id,
                nonce=row[3],
            )
            conn.commit()
            return JSONResponse(tokens)

        if grant_type == "refresh_token":
            raw_rt = str(body.get("refresh_token") or "")
            rt_hash = hashlib.sha256(raw_rt.encode("utf-8")).hexdigest()
            row = conn.execute(
                """
                SELECT rt.sub, rt.expires_at, rt.revoked, rt.family_id, u.email, u.full_name, u.is_active
                FROM auth_oidc.refresh_tokens rt
                JOIN auth_oidc.accounts u ON u.sub = rt.sub
                WHERE rt.token_hash = %s AND rt.client_id = %s
                FOR UPDATE
                """,
                (rt_hash, client_id),
            ).fetchone()
            if not row:
                raise HTTPException(status_code=401, detail="Invalid refresh token")
            if row[2]:
                # Refresh token REUSE DETECTION (OAuth 2.1): revoke entire token family immediately!
                fam_id = row[3]
                if fam_id:
                    conn.execute(
                        "UPDATE auth_oidc.refresh_tokens SET revoked = TRUE WHERE family_id = %s",
                        (fam_id,),
                    )
                else:
                    conn.execute(
                        "UPDATE auth_oidc.refresh_tokens SET revoked = TRUE WHERE sub = %s",
                        (str(row[0]),),
                    )
                conn.commit()
                logger.warning("oidc_refresh_token_reuse_detected")
                raise HTTPException(status_code=401, detail="Refresh token reuse detected; token family revoked")
            if int(row[1]) < int(time.time()) or not row[6]:
                raise HTTPException(status_code=401, detail="Expired refresh token or inactive account")
            # Rotate refresh token within same family
            conn.execute("UPDATE auth_oidc.refresh_tokens SET revoked = TRUE WHERE token_hash = %s", (rt_hash,))
            tokens = _issue_tokens(
                conn,
                sub=str(row[0]),
                email=str(row[4]),
                full_name=str(row[5]),
                client_id=client_id,
                family_id=str(row[3]) if row[3] else None,
            )
            conn.commit()
            return JSONResponse(tokens)

    raise HTTPException(status_code=400, detail=f"Unsupported grant_type (only authorization_code PKCE S256 & refresh_token allowed): {grant_type}")


def _verify_bearer(authorization: str | None) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    token = authorization.split(" ", 1)[1].strip()
    try:
        kid = jwt.get_unverified_header(token).get("kid")
        if not isinstance(kid, str):
            raise HTTPException(401, "Invalid key identifier")
    except jwt.PyJWTError as exc:
        raise HTTPException(401, "Malformed token") from exc
    with _conn() as conn:
        row = conn.execute("SELECT public_jwk FROM auth_oidc.signing_keys WHERE kid = %s", (kid,)).fetchone()
        if not row:
            raise HTTPException(status_code=401, detail="Unknown signing key id")
        pub_key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(row[0]))
        try:
            claims = jwt.decode(token, pub_key, algorithms=["RS256"], audience=CLIENT_ID, issuer=PUBLIC_ISSUER,
                                options={"require": ["exp", "iat", "jti", "sub"]})
            if claims.get("token_use") != "access":
                raise HTTPException(401, "Access token required")
        except Exception as exc:
            raise HTTPException(status_code=401, detail="Invalid token") from exc
        rev = conn.execute("SELECT 1 FROM auth_oidc.revoked_jtis WHERE jti = %s", (claims.get("jti"),)).fetchone()
        if rev:
            raise HTTPException(status_code=401, detail="Token has been revoked")
        return claims


@app.get("/userinfo")
def userinfo(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    claims = _verify_bearer(authorization)
    return {
        "sub": claims["sub"],
        "email": claims["email"],
        "name": claims["name"],
    }


@app.post("/revoke")
async def revoke(request: Request) -> dict[str, Any]:
    _enforce_rate_limit(request, "revoke")
    _check_origin(request)
    body = await request.json() if "application/json" in request.headers.get("content-type", "") else dict(await request.form())
    token = str(body.get("token") or "")
    if not token:
        raise HTTPException(status_code=400, detail="Missing token")
    with _conn() as conn:
        # Opaque refresh tokens are stored by digest.
        rt_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        conn.execute("UPDATE auth_oidc.refresh_tokens SET revoked = TRUE WHERE token_hash = %s", (rt_hash,))
        # Reject arbitrary unsigned identifiers. Invalid revocations are idempotent.
        if token.count(".") == 2:
            try:
                claims = _verify_bearer("Bearer " + token)
            except HTTPException:
                claims = {}
            if claims:
                conn.execute(
                    "INSERT INTO auth_oidc.revoked_jtis (jti, expires_at) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (claims["jti"], claims["exp"]),
                )
        conn.commit()
    return {"revoked": True}


@app.get("/introspect-revoked/{jti}")
def is_jti_revoked(jti: str) -> dict[str, Any]:
    with _conn() as conn:
        rev = conn.execute("SELECT 1 FROM auth_oidc.revoked_jtis WHERE jti = %s", (jti,)).fetchone()
    return {"jti": jti, "revoked": bool(rev)}


class CreateAccountPayload(BaseModel):
    sub: str = Field(min_length=3)
    email: EmailStr
    full_name: str = Field(min_length=2)
    password: str = Field(min_length=8)


@app.post("/admin/users")
def create_account(payload: CreateAccountPayload, x_oidc_admin_secret: str = Header(default="")) -> dict[str, Any]:
    if not secrets.compare_digest(x_oidc_admin_secret, ADMIN_BOOTSTRAP_SECRET):
        raise HTTPException(status_code=403, detail="Forbidden")
    pw_hash = bcrypt.hashpw(payload.password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")
    with _conn() as conn:
        conn.execute(
            """
            INSERT INTO auth_oidc.accounts (sub, email, full_name, password_hash, is_active)
            VALUES (%s, %s, %s, %s, TRUE)
            ON CONFLICT (email) DO UPDATE SET full_name = EXCLUDED.full_name, is_active = TRUE
            """,
            (payload.sub, str(payload.email), payload.full_name, pw_hash),
        )
        conn.commit()
    return {"sub": payload.sub, "email": str(payload.email), "is_active": True}


@app.post("/admin/rotate-keys")
def rotate_keys(x_oidc_admin_secret: str = Header(default="")) -> dict[str, Any]:
    if not secrets.compare_digest(x_oidc_admin_secret, ADMIN_BOOTSTRAP_SECRET):
        raise HTTPException(status_code=403, detail="Forbidden")
    kid, pem, jwk = _generate_rsa_keypair()
    with _conn() as conn:
        conn.execute("UPDATE auth_oidc.signing_keys SET is_active = FALSE WHERE is_active = TRUE")
        conn.execute(
            "INSERT INTO auth_oidc.signing_keys (kid, private_pem, public_jwk, is_active) VALUES (%s, %s, %s::jsonb, TRUE)",
            (kid, pem, json.dumps(jwk)),
        )
        conn.commit()
    return {"rotated": True, "new_kid": kid}

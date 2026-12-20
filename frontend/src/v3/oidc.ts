/**
 * Standard OIDC Core 1.0 + RFC 7636 PKCE (S256) Browser Client for QBankCTU-auth.
 * Zero client-forged roles or subject membership claims (FIX-01).
 */

import { createRemoteJWKSet, jwtVerify } from 'jose';

export const OIDC_ISSUER = (import.meta.env.VITE_OIDC_ISSUER || 'http://localhost:8085').replace(/\/+$/, '');
export const OIDC_CLIENT_ID = import.meta.env.VITE_OIDC_CLIENT_ID || 'qbankctu-web';

const TOKEN_STORAGE_KEY = 'qbankctu_v3_oidc_session';
const PKCE_VERIFIER_KEY = 'qbankctu_v3_pkce_verifier';
const PKCE_NONCE_KEY = 'qbankctu_v3_nonce';
const PKCE_STATE_KEY = 'qbankctu_v3_pkce_state';

export interface OidcTokenSession {
  access_token: string;
  id_token: string;
  refresh_token: string;
  expires_at: number;
}

function toBase64Url(bytes: Uint8Array): string {
  let binary = '';
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '');
}

export function generateRandomUrlSafe(lengthBytes = 32): string {
  const arr = new Uint8Array(lengthBytes);
  crypto.getRandomValues(arr);
  return toBase64Url(arr);
}

export async function computePkceS256Challenge(verifier: string): Promise<string> {
  const enc = new TextEncoder().encode(verifier);
  const digest = await crypto.subtle.digest('SHA-256', enc);
  return toBase64Url(new Uint8Array(digest));
}

export function loadStoredSession(): OidcTokenSession | null {
  try {
    const raw = sessionStorage.getItem(TOKEN_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as OidcTokenSession;
    if (!parsed.access_token || Date.now() > parsed.expires_at) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function saveStoredSession(tokens: { access_token: string; id_token: string; refresh_token: string; expires_in: number }): OidcTokenSession {
  const session: OidcTokenSession = {
    access_token: tokens.access_token,
    id_token: tokens.id_token,
    refresh_token: tokens.refresh_token,
    expires_at: Date.now() + Math.max(60, tokens.expires_in - 30) * 1000,
  };
  sessionStorage.setItem(TOKEN_STORAGE_KEY, JSON.stringify(session));
  return session;
}

export function clearStoredSession(): void {
  sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  sessionStorage.removeItem(PKCE_VERIFIER_KEY);
  sessionStorage.removeItem(PKCE_STATE_KEY);
  sessionStorage.removeItem(PKCE_NONCE_KEY);
}

export async function startOidcPkceRedirect(): Promise<void> {
  const verifier = generateRandomUrlSafe(48);
  const challenge = await computePkceS256Challenge(verifier);
  const state = generateRandomUrlSafe(24);
  const nonce = generateRandomUrlSafe(16);
  sessionStorage.setItem(PKCE_VERIFIER_KEY, verifier);
  sessionStorage.setItem(PKCE_STATE_KEY, state);
  sessionStorage.setItem(PKCE_NONCE_KEY, nonce);

  const redirectUri = `${window.location.origin}/auth/callback`;
  const params = new URLSearchParams({
    response_type: 'code',
    client_id: OIDC_CLIENT_ID,
    redirect_uri: redirectUri,
    code_challenge: challenge,
    code_challenge_method: 'S256',
    scope: 'openid profile email',
    state,
    nonce,
  });
  window.location.assign(`${OIDC_ISSUER}/authorize?${params.toString()}`);
}

export async function exchangeAuthorizationCode(code: string, state: string): Promise<OidcTokenSession> {
  const expectedState = sessionStorage.getItem(PKCE_STATE_KEY);
  const verifier = sessionStorage.getItem(PKCE_VERIFIER_KEY);
  if (!verifier || !expectedState || state !== expectedState) {
    throw new Error('OIDC PKCE state verification failed');
  }
  const resp = await fetch(`${OIDC_ISSUER}/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      grant_type: 'authorization_code',
      client_id: OIDC_CLIENT_ID,
      code,
      redirect_uri: `${window.location.origin}/auth/callback`,
      code_verifier: verifier,
    }),
  });
  if (!resp.ok) {
    throw new Error(`OIDC code exchange failed (${resp.status})`);
  }
  const data = await resp.json();
  const nonce = sessionStorage.getItem(PKCE_NONCE_KEY);
  const keys = createRemoteJWKSet(new URL(OIDC_ISSUER + '/jwks.json'));
  const { payload } = await jwtVerify(data.id_token, keys, {
    algorithms: ['RS256'], issuer: OIDC_ISSUER, audience: OIDC_CLIENT_ID, requiredClaims: ['sub', 'exp', 'iat'],
  });
  if (!nonce || payload.nonce !== nonce) throw new Error('OIDC nonce verification failed');
  sessionStorage.removeItem(PKCE_VERIFIER_KEY);
  sessionStorage.removeItem(PKCE_STATE_KEY);
  sessionStorage.removeItem(PKCE_NONCE_KEY);
  return saveStoredSession(data);
}

export async function revokeAndLogout(): Promise<void> {
  const current = loadStoredSession();
  if (current) {
    for (const token of [current.refresh_token, current.access_token]) await fetch(`${OIDC_ISSUER}/revoke`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token }),
    }).catch(() => undefined);
  }
  clearStoredSession();
}

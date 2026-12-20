# V3 SECURITY AUDIT · V3.1

[15_SECURITY_TESTING_AND_SCORECARD](../review-package/15_SECURITY_TESTING_AND_SCORECARD.md) · [17_RUNTIME_EVIDENCE](../review-package/17_RUNTIME_EVIDENCE.json)

Phạm vi kiểm tra gồm PKCE S256, redirect URI, nonce, state, origin, loại token, refresh rotation, chống phát lại, revoke, scope và PDF không hợp lệ. Các kiểm tra HTTP dùng demo tách biệt trên loopback. Không có bằng chứng kiểm thử xâm nhập production, IdP trường hoặc TLS. Bộ test unit có fake và fixture. Chỉ PG thật trong suite được đánh dấu và các lượt trực tiếp mới chứng minh tích hợp tương ứng.

~~~~json
{
  "rotation": 200,
  "revoke": 200,
  "negative": {
    "redirect_uri": 400,
    "state": 400,
    "nonce": 400,
    "code_challenge_method": 400,
    "code_challenge": 400,
    "no_bearer": 401,
    "id_token": 401,
    "malformed": 401,
    "ropc": 400,
    "foreign_origin": 403,
    "wrong_scope": 403,
    "bad_pdf": 422,
    "refresh_reuse": 401,
    "reused_family": 401,
    "revoked_access": 401
  }
}
~~~~



~~~~json
{
  "kind": "AUTOMATED_WORKFLOW_TEST",
  "subject": "3FAD7E9A",
  "passed": true,
  "utc": "2026-12-18T18:41:38.657364+00:00",
  "actions": [
    {
      "control": "Thêm bộ môn",
      "code": 201,
      "path": "/organizations"
    },
    {
      "control": "Thêm chương trình",
      "code": 201,
      "path": "/programs"
    },
    {
      "control": "Thêm PLO",
      "code": 201,
      "path": "/programs/prog_f76cf1ad/plos"
    },
    {
      "control": "Thêm học phần",
      "code": 201,
      "path": "/subjects"
    },
    {
      "control": "Thêm CLO",
      "code": 201,
      "path": "/subjects/subj_f80a5a99/clos"
    },
    {
      "control": "Lưu phân công",
      "code": 201,
      "path": "/subjects/subj_f80a5a99/members"
    },
    {
      "control": "Lưu phân công",
      "code": 409,
      "path": "/subjects/subj_f80a5a99/members"
    },
    {
      "control": "Xác nhận gỡ",
      "code": 409,
      "path": "/subjects/subj_f80a5a99/members/user-lead-001"
    }
  ],
  "admin_claim": 403,
  "invalid_range_blocked": true,
  "last_lead_retained": true
}
~~~~

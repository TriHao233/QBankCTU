"""Centralized security controls for QBankCTU V3 (OWASP ASVS / API / LLM defense)."""

from __future__ import annotations

import html
import io
import ipaddress
import re
import socket
import zipfile
from urllib.parse import urlparse

__all__ = [
    "MAX_ZIP_UNCOMPRESSED_BYTES",
    "MAX_ZIP_COMPRESSION_RATIO",
    "MOODLE_TOKEN_ENV_PATTERN",
    "escape_mongo_regex",
    "escape_prompt_delimiter",
    "sanitize_moodle_html",
    "validate_moodle_token_env_var",
    "validate_outbound_url",
    "validate_upload_magic_bytes",
]

MOODLE_TOKEN_ENV_PATTERN = re.compile(r"^MOODLE_TOKEN_[A-Z0-9_]{1,80}$")
MAX_ZIP_UNCOMPRESSED_BYTES = 200 * 1024 * 1024  # 200 MB uncompressed ceiling
MAX_ZIP_COMPRESSION_RATIO = 100.0
MAX_ZIP_ENTRIES = 5000

_ALLOWED_INLINE_TAGS = {"p", "br", "b", "strong", "i", "em", "u", "sub", "sup", "code", "pre", "ul", "ol", "li"}
_DANGEROUS_TAG_BLOCK = re.compile(
    r"<\s*(script|iframe|object|embed|style|svg|math|form|input|button|textarea|select|meta|link|base)\b[^>]*>.*?</\s*\1\s*>",
    flags=re.IGNORECASE | re.DOTALL,
)
_SELF_CLOSING_DANGEROUS = re.compile(
    r"<\s*(script|iframe|object|embed|style|svg|img|meta|link|base|input)\b[^>]*/?>",
    flags=re.IGNORECASE,
)
_EVENT_HANDLER_ATTR = re.compile(r"\bon[a-z]+\s*=", flags=re.IGNORECASE)
_JS_URI = re.compile(r"(javascript|vbscript|data)\s*:", flags=re.IGNORECASE)

# Cloud metadata IPv4/IPv6 ranges that must ALWAYS be blocked even when localhost is allowed.
_CLOUD_METADATA_HOSTS = {"169.254.169.254", "metadata.google.internal", "metadata.goog", "100.100.100.200"}


def escape_mongo_regex(search: str | None) -> str:
    """Escape untrusted search text before passing to MongoDB $regex (SEC-10)."""
    return re.escape((search or "").strip())


def escape_prompt_delimiter(text: str, tag: str = "CONTEXT") -> str:
    """Neutralize XML-like delimiter tags inside untrusted document/user text (SEC-06)."""
    if not text:
        return ""
    pattern = re.compile(rf"<\s*(/?)\s*{re.escape(tag)}\b([^>]*)>", flags=re.IGNORECASE)
    return pattern.sub(lambda m: f"&lt;{m.group(1)}{tag}{m.group(2)}&gt;", text)


def validate_moodle_token_env_var(name: str) -> str:
    """Enforce strict MOODLE_TOKEN_* whitelist to block env var exfiltration (SEC-01)."""
    cleaned = (name or "").strip()
    if not cleaned:
        return ""
    if not MOODLE_TOKEN_ENV_PATTERN.match(cleaned):
        raise ValueError(
            "token_env_var phải tuân theo mẫu MOODLE_TOKEN_<TEN> (chỉ gồm chữ hoa, số, dấu gạch dưới)"
        )
    return cleaned


def _is_blocked_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address, *, allow_localhost: bool) -> bool:
    if str(ip_obj) in _CLOUD_METADATA_HOSTS:
        return True
    if ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_unspecified or ip_obj.is_reserved:
        return True
    if ip_obj.is_loopback:
        return not allow_localhost
    if ip_obj.is_private:
        return not allow_localhost
    return False


def validate_outbound_url(
    url: str,
    *,
    allow_localhost: bool = False,
    allowed_hosts: set[str] | None = None,
) -> str:
    """Validate an outbound HTTP(S) URL against SSRF targets (SEC-01, SEC-02)."""
    cleaned = (url or "").strip()
    if not cleaned:
        raise ValueError("URL không được để trống")
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("URL phải sử dụng giao thức http:// hoặc https://")
    if parsed.username or parsed.password:
        raise ValueError("URL không được chứa thông tin đăng nhập nhúng")
    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise ValueError("URL thiếu hostname hợp lệ")
    if hostname in _CLOUD_METADATA_HOSTS:
        raise ValueError("URL trỏ tới địa chỉ metadata nội bộ bị cấm")

    explicit_allowed = {h.strip().lower() for h in (allowed_hosts or set()) if h and h.strip()}
    if hostname in explicit_allowed:
        return cleaned

    if hostname in {"localhost", "host.docker.internal"}:
        if not allow_localhost:
            raise ValueError("URL không được trỏ tới localhost hoặc mạng nội bộ")
        return cleaned

    # Check literal IP first.
    try:
        ip_obj = ipaddress.ip_address(hostname)
    except ValueError:
        ip_obj = None

    if ip_obj is not None:
        if _is_blocked_ip(ip_obj, allow_localhost=allow_localhost):
            raise ValueError("URL trỏ tới địa chỉ IP nội bộ hoặc bị hạn chế")
        return cleaned

    # Best-effort DNS resolution to catch domains pointing at private/metadata IPs.
    try:
        addr_infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror:
        # DNS may be unavailable in offline unit tests; reject obvious internal suffixes.
        if hostname.endswith((".local", ".internal", ".localhost")):
            if not allow_localhost:
                raise ValueError("URL trỏ tới tên miền nội bộ bị cấm") from None
        return cleaned

    for _family, _type, _proto, _canon, sockaddr in addr_infos:
        resolved_ip = ipaddress.ip_address(sockaddr[0])
        if _is_blocked_ip(resolved_ip, allow_localhost=allow_localhost):
            raise ValueError("Hostname phân giải tới địa chỉ IP nội bộ hoặc bị hạn chế")

    return cleaned


def sanitize_moodle_html(value: str, *, allow_trusted_simple_p: bool = False) -> str:
    """Escape/sanitize content for Moodle XML CDATA HTML blocks to prevent XSS (SEC-09).

    Untrusted user/LLM text is ALWAYS HTML-escaped and wrapped in <p>...</p>.
    Only internal static system feedback strings may set allow_trusted_simple_p=True.
    """
    text = str(value or "").strip()
    if not text:
        return "<p></p>"
    text = text.replace("]]>", "]]]]><![CDATA[>")
    if allow_trusted_simple_p:
        # Still guard against dangerous tags/events even on trusted templates.
        stripped = _DANGEROUS_TAG_BLOCK.sub("", text)
        stripped = _SELF_CLOSING_DANGEROUS.sub("", stripped)
        if not _EVENT_HANDLER_ATTR.search(stripped) and not _JS_URI.search(stripped):
            return stripped
    escaped = html.escape(text, quote=True).replace("\n", "<br/>")
    return f"<p>{escaped}</p>"


def validate_upload_magic_bytes(filename: str, content: bytes) -> None:
    """Validate file magic bytes and ZIP-bomb bounds by extension (SEC-11, Section 26)."""
    if not content:
        raise ValueError("Tệp tải lên rỗng (0 byte)")
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    if ext == ".pdf":
        # Allow leading whitespace/BOM before %PDF-
        if b"%PDF-" not in content[:1024]:
            raise ValueError("Tệp .pdf không có chữ ký PDF hợp lệ (%PDF-)")
        return
    if ext == ".docx":
        if not content.startswith(b"PK\x03\x04"):
            raise ValueError("Tệp .docx không có chữ ký ZIP/OOXML hợp lệ")
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                infos = zf.infolist()
                if len(infos) > MAX_ZIP_ENTRIES:
                    raise ValueError("Tệp .docx chứa quá nhiều mục nén bất thường")
                total_uncompressed = sum(info.file_size for info in infos)
                if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                    raise ValueError("Tệp .docx vượt quá giới hạn dung lượng giải nén an toàn")
                if len(content) > 0 and (total_uncompressed / len(content)) > MAX_ZIP_COMPRESSION_RATIO:
                    raise ValueError("Phát hiện tỷ lệ nén bất thường (nguy cơ ZIP bomb)")
                names = set(zf.namelist())
                if "[Content_Types].xml" not in names:
                    raise ValueError("Tệp .docx thiếu cấu trúc OOXML [Content_Types].xml")
        except zipfile.BadZipFile as exc:
            raise ValueError("Tệp .docx bị hỏng cấu trúc nén") from exc
        return
    if ext == ".doc":
        is_ole = content.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
        is_rtf = content.lstrip().startswith(b"{\\rtf")
        is_docx_renamed = content.startswith(b"PK\x03\x04")
        if not (is_ole or is_rtf or is_docx_renamed):
            raise ValueError("Tệp .doc không có chữ ký OLE/RTF hợp lệ")
        return
    if ext in {".md", ".markdown", ".txt"}:
        # Reject binary blobs disguised as plain text/markdown (allow UTF-16 BOM).
        has_utf16_bom = content.startswith((b"\xff\xfe", b"\xfe\xff"))
        if not has_utf16_bom and b"\x00" in content[:8192]:
            raise ValueError(f"Tệp {ext} chứa dữ liệu nhị phân không hợp lệ")
        return
    raise ValueError(f"Định dạng tệp không được hỗ trợ: {ext or '(không có đuôi)'}")

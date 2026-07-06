"""Input guardrails and secret redaction."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

SECRET_QUERY_KEYS = {"key", "api_key", "apikey", "token", "access_token", "password"}
ALLOWED_URL_SCHEMES = {"http", "https"}
ALLOWED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


class SecurityError(ValueError):
    """Raised when an input would violate local tool guardrails."""


def redact_url_secrets(value: str) -> tuple[str, list[str]]:
    parsed = urlparse(value)
    if not parsed.scheme:
        return value, []

    query = []
    warnings: list[str] = []
    for key, item_value in parse_qsl(parsed.query, keep_blank_values=True):
        if key.lower() in SECRET_QUERY_KEYS:
            query.append((key, "[REDACTED]"))
            warnings.append(f"{key.lower()}_redacted_from_url")
        else:
            query.append((key, item_value))

    safe = urlunparse(parsed._replace(query=urlencode(query)))
    return safe, warnings


def validate_image_reference(value: str, root: Path) -> tuple[str, str, str | None, list[str]]:
    if not value or not value.strip():
        raise SecurityError("image_url_or_path is required.")

    raw = value.strip()
    parsed = urlparse(raw)
    if parsed.scheme:
        if parsed.scheme.lower() not in ALLOWED_URL_SCHEMES:
            raise SecurityError(f"Unsupported URL scheme: {parsed.scheme}.")
        safe, warnings = redact_url_secrets(raw)
        return safe, "url", None, warnings

    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    resolved_root = root.resolve()

    try:
        resolved.relative_to(resolved_root)
    except ValueError as exc:
        raise SecurityError("Local image paths must stay inside the project directory.") from exc

    if not resolved.exists():
        raise SecurityError(f"Local image path does not exist: {raw}.")
    if resolved.suffix.lower() not in ALLOWED_IMAGE_SUFFIXES:
        raise SecurityError(f"Unsupported image extension: {resolved.suffix}.")

    return str(resolved.relative_to(resolved_root)), "local_file", str(resolved), []

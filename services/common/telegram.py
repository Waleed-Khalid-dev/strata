"""Telegram Bot API helper using Python stdlib HTTP client (HTML formatting, edits, photos, docs)."""

import html
import json
import re
import urllib.error
import urllib.request
import uuid
from typing import Any, Optional

TELEGRAM_MAX_LEN = 4096

_RE_BOLD_URL = re.compile(r"\*\*+(https?://[^\s*]+)\*\*+")
_RE_ITALIC_URL = re.compile(r"(?<!\*)\*(https?://[^\s*]+)\*(?!\*)")
_RE_CODE_BLOCK = re.compile(r"```(?:[a-zA-Z0-9_+-]+)?\n?(.*?)```", re.DOTALL)
_RE_INLINE_CODE = re.compile(r"`([^`\n]+)`")
_RE_MD_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")
_RE_HEADING = re.compile(r"(?m)^#{1,6}\s+(.+)$")
_RE_BOLD = re.compile(r"\*\*(.+?)\*\*")
_RE_ITALIC = re.compile(r"(?<!\w)\*([^*\n]+?)\*(?!\w)")


def markdown_to_telegram_html(text: str) -> str:
    """Convert common LLM Markdown into safe Telegram HTML without breaking URLs."""
    if not text:
        return "(empty response)"

    # Strip bold/italic markers wrapping bare URLs before anything else
    cleaned = _RE_BOLD_URL.sub(r"\1", text)
    cleaned = _RE_ITALIC_URL.sub(r"\1", cleaned)

    # Protect fenced code blocks and inline code with placeholders
    placeholders: dict[str, str] = {}

    def _stash(html_fragment: str) -> str:
        key = f"\x00PH{len(placeholders)}\x00"
        placeholders[key] = html_fragment
        return key

    cleaned = _RE_CODE_BLOCK.sub(
        lambda m: _stash(f"<pre>{html.escape(m.group(1).strip())}</pre>"),
        cleaned,
    )
    cleaned = _RE_INLINE_CODE.sub(
        lambda m: _stash(f"<code>{html.escape(m.group(1))}</code>"),
        cleaned,
    )
    cleaned = _RE_MD_LINK.sub(
        lambda m: _stash(
            f'<a href="{html.escape(m.group(2), quote=True)}">{html.escape(m.group(1))}</a>'
        ),
        cleaned,
    )

    escaped = html.escape(cleaned)
    escaped = _RE_HEADING.sub(r"<b>\1</b>", escaped)
    escaped = _RE_BOLD.sub(r"<b>\1</b>", escaped)
    escaped = _RE_ITALIC.sub(r"<i>\1</i>", escaped)

    for key, val in placeholders.items():
        escaped = escaped.replace(key, val)
    return escaped


def chunk_text(text: str, limit: int = TELEGRAM_MAX_LEN) -> list[str]:
    """Split text into chunks of at most `limit` characters."""
    if not text:
        return ["(empty response)"]
    if len(text) <= limit:
        return [text]

    chunks: list[str] = []
    remaining = text
    while remaining:
        if len(remaining) <= limit:
            chunks.append(remaining)
            break
        split_at = remaining.rfind("\n", 0, limit)
        if split_at <= 0:
            split_at = limit
        chunks.append(remaining[:split_at])
        remaining = remaining[split_at:].lstrip("\n")
    return chunks


def _post_json(url: str, payload: dict[str, Any], timeout: int = 8) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status >= 400:
            raise RuntimeError(f"Telegram API failed with HTTP {resp.status}")
        raw = resp.read().decode("utf-8", errors="replace")
        try:
            return json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            return {}


def send_message(
    bot_token: str,
    chat_id: str | int,
    text: str,
    timeout: int = 8,
    parse_mode: Optional[str] = None,
    reply_markup: Optional[dict[str, Any]] = None,
    disable_web_page_preview: bool = True,
) -> Optional[int]:
    """Send a Telegram message (chunked <= 4096 chars). Returns first message_id if available."""
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    chunks = chunk_text(text)
    first_msg_id: Optional[int] = None

    for idx, part in enumerate(chunks):
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": part,
            "disable_web_page_preview": disable_web_page_preview,
        }
        if parse_mode:
            payload["parse_mode"] = parse_mode
        if reply_markup and idx == len(chunks) - 1:
            payload["reply_markup"] = reply_markup

        try:
            data = _post_json(url, payload, timeout=timeout)
        except urllib.error.HTTPError as exc:
            if parse_mode and exc.code == 400:
                payload.pop("parse_mode", None)
                data = _post_json(url, payload, timeout=timeout)
            else:
                raise
        if first_msg_id is None:
            first_msg_id = (data.get("result") or {}).get("message_id")
    return first_msg_id


def edit_message(
    bot_token: str,
    chat_id: str | int,
    message_id: int,
    text: str,
    parse_mode: Optional[str] = "HTML",
    timeout: int = 5,
) -> bool:
    """Best-effort edit of an existing Telegram status message."""
    url = f"https://api.telegram.org/bot{bot_token}/editMessageText"
    payload: dict[str, Any] = {
        "chat_id": chat_id,
        "message_id": int(message_id),
        "text": text[:TELEGRAM_MAX_LEN],
    }
    if parse_mode:
        payload["parse_mode"] = parse_mode
    try:
        _post_json(url, payload, timeout=timeout)
        return True
    except Exception:
        return False


def _post_multipart(
    url: str,
    fields: dict[str, str],
    file_field: str,
    filename: str,
    file_bytes: bytes,
    content_type: str = "application/octet-stream",
    timeout: int = 20,
) -> bool:
    boundary = f"----StrataBoundary{uuid.uuid4().hex}"
    parts: list[bytes] = []
    for key, val in fields.items():
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{key}"\r\n\r\n'
            f"{val}\r\n".encode("utf-8")
        )
    parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
        + file_bytes
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)

    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status < 400


def send_photo(
    bot_token: str,
    chat_id: str | int,
    photo_bytes: bytes,
    filename: str = "screenshot.png",
    caption: str = "",
    timeout: int = 15,
) -> bool:
    """Upload and send an image directly in Telegram chat."""
    url = f"https://api.telegram.org/bot{bot_token}/sendPhoto"
    fields = {"chat_id": str(chat_id)}
    if caption:
        fields["caption"] = caption[:1024]
    return _post_multipart(
        url,
        fields=fields,
        file_field="photo",
        filename=filename,
        file_bytes=photo_bytes,
        content_type="image/png",
        timeout=timeout,
    )


def send_document(
    bot_token: str,
    chat_id: str | int,
    file_bytes: bytes,
    filename: str,
    caption: str = "",
    timeout: int = 20,
) -> bool:
    """Upload and send a file attachment (e.g. .xlsx, .csv) directly in Telegram chat."""
    url = f"https://api.telegram.org/bot{bot_token}/sendDocument"
    fields = {"chat_id": str(chat_id)}
    if caption:
        fields["caption"] = caption[:1024]
    return _post_multipart(
        url,
        fields=fields,
        file_field="document",
        filename=filename,
        file_bytes=file_bytes,
        content_type="application/octet-stream",
        timeout=timeout,
    )

"""Turning a user's description into a validated static site via one Mistral chat call.

The model answers one JSON document: a title and the files of a static site. This module builds
the prompts, calls the model, and parses and validates the answer; the router stores what survives.
"""

import json
import re
from dataclasses import dataclass
from typing import Any

from utils.mistral import mistral_client

MODEL = "mistral-large-latest"
MAX_PROMPT_CHARS = 4000
MAX_STYLE_CHARS = 200
MAX_FILE_BYTES = 300_000
MAX_TOTAL_BYTES = 600_000

ALLOWED_PATHS = ("index.html", "style.css", "script.js")

SYSTEM_PROMPT = """You are a senior front-end engineer who builds complete, production-quality \
static websites. You answer with one JSON document and nothing else.

The JSON document has this exact shape:
{"title": "<short site title>", "files": [{"path": "index.html", "content": "<full HTML>"}, \
{"path": "style.css", "content": "<full CSS>"}, {"path": "script.js", "content": "<full JS>"}]}

Rules:
- Write every visible text in the same language the user's request is written in; Persian \
requests get Persian text, laid out right-to-left with `dir="rtl" lang="fa"` on <html>.
- index.html is a complete standalone document: doctype, meta viewport, and it links \
`style.css` and `script.js` by relative path. It must not embed the CSS or JS inline.
- style.css and script.js must exist and be non-empty, even when minimal.
- Modern, polished, responsive design: a coherent palette, generous spacing, hover and focus \
states, smooth transitions, and a tasteful entrance animation. No external assets: no CDN \
links, no fonts or images fetched from the network; use system font stacks, CSS gradients, \
inline SVG and emoji.
- script.js adds real, working interactivity the site's content calls for (menus, filtering, \
forms with inline validation, tabs, sliders): no placeholder alert() calls, no dead buttons.
- Realistic content everywhere: no lorem ipsum, no TODO comments.

Return only the JSON document."""

_HTML_SKELETON = re.compile(r"<html[\s>]", re.IGNORECASE)
_SCRIPT_SRC = re.compile(r"<script\b[^>]*\bsrc\s*=", re.IGNORECASE)
_REMOTE_RESOURCE = re.compile(r"""(?:src|href)\s*=\s*["']\s*(?:https?:)?//""", re.IGNORECASE)


class GenerationError(ValueError):
    """The model's answer was missing, unreadable, or failed validation."""


@dataclass(frozen=True)
class SiteFiles:
    """A validated site: its title and the files kept, in ALLOWED_PATHS order."""

    title: str
    files: list[tuple[str, str]]


def validate_site(payload: Any) -> SiteFiles:
    """Check one parsed model answer: a title, an index.html that stands alone, size caps.

    Raises :class:`GenerationError` with a message worth showing the user when the answer is not a
    usable site; every file that is not one of the allowed paths, or is empty, is dropped.
    """
    if not isinstance(payload, dict):
        raise GenerationError("پاسخ مدل یک شیء JSON نبود.")
    title = payload.get("title")
    if not isinstance(title, str) or not title.strip():
        raise GenerationError("مدل عنوانی برای سایت برنگرداند.")
    files = payload.get("files")
    if not isinstance(files, list) or not files:
        raise GenerationError("مدل هیچ فایلی برای سایت برنگرداند.")

    kept: dict[str, str] = {}
    for file in files:
        if not isinstance(file, dict):
            continue
        path, content = file.get("path"), file.get("content")
        if path not in ALLOWED_PATHS or not isinstance(content, str) or not content.strip():
            continue
        if len(content.encode("utf-8")) > MAX_FILE_BYTES:
            raise GenerationError(f"فایل {path} از حد مجاز حجم بزرگ‌تر است.")
        kept[path] = content

    html = kept.get("index.html")
    if html is None:
        raise GenerationError("مدل فایل index.html را برنگرداند.")
    if not _HTML_SKELETON.search(html):
        raise GenerationError("index.html تولیدشده یک سند HTML کامل نبود.")
    if _SCRIPT_SRC.search(html) or _REMOTE_RESOURCE.search(html):
        raise GenerationError("index.html تولیدشده به منابع بیرونی ارجاع می‌داد؛ پذیرفته نشد.")

    total = sum(len(content.encode("utf-8")) for content in kept.values())
    if total > MAX_TOTAL_BYTES:
        raise GenerationError("حجم کل سایت تولیدشده از حد مجاز بیشتر است.")
    return SiteFiles(title=title.strip(), files=[(path, kept[path]) for path in ALLOWED_PATHS if path in kept])


def _user_prompt(prompt: str, style: str) -> str:
    parts = [f"Build the static site this request describes:\n\n{prompt}"]
    if style.strip():
        parts.append(f"\nVisual style to follow: {style.strip()}")
    return "\n".join(parts)


def parse_site(raw: str) -> SiteFiles:
    """Parse one raw model answer into a validated site, tolerating a fenced code block."""
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z0-9]*\n", "", text)
        text = re.sub(r"\n```\s*$", "", text)
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        raise GenerationError("پاسخ مدل JSON معتبر نبود.") from error
    return validate_site(payload)


async def generate_site(prompt: str, style: str) -> SiteFiles:
    """One chat call with JSON mode; a structured refusal from the model raises GenerationError."""
    client = mistral_client()
    try:
        response = await client.chat.complete_async(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _user_prompt(prompt, style)},
            ],
            response_format={"type": "json_object"},
            temperature=0.6,
        )
    except Exception as error:
        raise GenerationError("فراخوانی مدل Mistral ناموفق بود؛ دوباره تلاش کنید.") from error

    choice = response.choices[0] if response.choices else None
    raw = choice.message.content if choice is not None and choice.message else None
    if not isinstance(raw, str) or not raw.strip():
        raise GenerationError("مدل پاسخی برنگرداند.")
    return parse_site(raw)

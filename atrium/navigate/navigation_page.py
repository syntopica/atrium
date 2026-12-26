"""Extract a bounded synopsis and numbered Markdown sections from a redacted page."""

import re
from typing import Any

from atrium.session.redact_sensitive_text import redact_sensitive_text


def navigation_page(title: str, body: str, digest: str) -> dict[str, Any]:
    """Redact the whole page before selecting summaries, headings or excerpts."""
    text = redact_sensitive_text(body).removeprefix("\ufeff").replace("\r\n", "\n")
    front = re.match(r"\A---\s*\n(.*?)\n---(?:\n|$)", text, re.DOTALL)
    metadata = front[1] if front else ""
    if front:
        text = text[front.end() :]
    summary = re.search(r"^summary:[ \t]*(.*(?:\n[ \t]+.*)*)", metadata, re.MULTILINE)
    label = re.search(r"^title:[ \t]*(.+)$", metadata, re.MULTILINE)
    if label:
        title = label[1].strip().strip("'\"")
    synopsis = summary[1].strip(" >|\n'\"") if summary else text
    parts = re.split(r"^(#{2,3}[ \t]+[^\n]+)$", text, flags=re.MULTILINE)
    sections = [
        {"heading": heading[:200], "text": (heading + "\n" + excerpt.strip())[:1600]}
        for heading, excerpt in zip(parts[1::2], parts[2::2], strict=True)
    ][:80]
    return {
        "title": redact_sensitive_text(title)[:200],
        "summary": " ".join(synopsis.split())[: 200 if summary else 160],
        "source_sha256": digest,
        "sections": sections or [{"heading": "", "text": text.strip()[:1600]}],
    }

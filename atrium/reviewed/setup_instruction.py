"""Find direct instructions to use a linked setup guide."""

import re

from atrium.reviewed.citation_prefix import citation_prefix


def setup_instruction(text: str, start: int, end: int) -> dict[str, int | str] | None:
    """Require a setup label and a nearby imperative before the link."""
    label = re.match(r"\[([^\]]+)\]\(", text[start:end])
    if not label or not re.search(
        r"\b(setup|installation|configuración|instalación)\b", label[1], re.I
    ):
        return None
    tail = text[end:].split("\n", 1)[0]
    if re.search(r"\?|\b(?:if|unless|optional|si|opcional)\b", label[1] + " " + tail, re.I):
        return None
    prefix = citation_prefix(text, start)
    cue = re.search(
        r"(?:^| - )_?(?P<action>(?:follow|complete|siga|sigue|completa)"
        r" (?:the |la |los pasos de |las instrucciones de )?"
        r"|(?:from [^,]*, |desde [^,]*, )?(?:create|activate|crea|cree|activa|active) "
        r"[^.?!\[\]]{1,100} (?:using the|usando las?))\s*$",
        prefix,
        re.I,
    )
    if not cue or re.search(r"\b(?:if|si|not|no|never|unless|optional|opcional)\b", prefix, re.I):
        return None
    return {
        "start": start - len(prefix) + cue.start("action"),
        "end": end,
        "reason": "setup_instruction",
    }

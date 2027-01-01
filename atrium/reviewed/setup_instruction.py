"""Find direct instructions to use a linked setup guide."""

import re

from atrium.reviewed.citation_prefix import citation_prefix
from atrium.reviewed.installation_step import installation_step


def setup_instruction(text: str, start: int, end: int) -> dict[str, int | str] | None:
    """Require a setup label and a nearby imperative before the link."""
    label = re.match(r"\[([^\]]+)\]\(", text[start:end])
    if not label:
        return None
    tail = text[end:].split("\n", 1)[0]
    if re.search(
        r"\?|\b(?:if|unless|optional|si|opcional(?:es)?|only when|solo cuando)\b",
        label[1] + " " + tail,
        re.I,
    ):
        return None
    prefix = citation_prefix(text, start)
    if installation_step(prefix, label[1], tail):
        return {"start": start - len(prefix), "end": end, "reason": "setup_instruction"}
    if not re.search(r"\b(setup|installation|configuración|instalación)\b", label[1], re.I):
        return None
    cue = re.search(
        r"(?:^(?:(?:before|for|to run|antes de|para) [^,\n?!]{1,200}, +)?| - )"
        r"_?(?P<action>(?:follow|complete|siga|sigue|completa)"
        r" (?:the |las? |los pasos de |las instrucciones de )?"
        r"|(?:from [^,]*, |desde [^,]*, )?(?:create|activate|install|crea|cree|activa|active|instala) "
        r"[^.?!\[\]]{1,150}\s(?:using the|usando las?|siguiendo las?))\s*$",
        prefix,
        re.I,
    )
    if not cue or re.search(
        r"\b(?:if|si|not|no|never|unless|optional|opcional(?:es)?)\b", prefix, re.I
    ):
        return None
    return {
        "start": start - len(prefix) + cue.start("action"),
        "end": end,
        "reason": "setup_instruction",
    }

"""Recognize narrow bilingual wording adjacent to a verified link."""

import re

from atrium.reviewed.citation_prefix import citation_prefix
from atrium.reviewed.parenthetical_citation import parenthetical_citation
from atrium.reviewed.reported_finding import reported_finding
from atrium.reviewed.setup_instruction import setup_instruction


def dependency_span(text: str, start: int, end: int) -> dict[str, int | str] | None:
    """Return a review position without copying source text or asserting support."""
    left = text.rfind("\n", 0, start) + 1
    right = text.find("\n", end)
    if right == -1:
        right = len(text)
    if "\n" in text[start:end]:
        return None
    if instruction := setup_instruction(text, start, end):
        return instruction
    if text[end:right].strip() not in ("", "."):
        return parenthetical_citation(text, start, end) or reported_finding(text, start, end)
    prefix = text[left:start]
    if re.match(r"^\s*(?:needs?|necesitan?|requires?|requieren?)\s", prefix, re.I):
        prefix = citation_prefix(text, start)
        left = start - len(prefix)
    match = re.fullmatch(
        r" {0,3}(?:[-*+]\s+)?(?P<subject>\w[\w \t-]{0,119}?)\s+"
        r"(?:(?P<requires>(?:requires?|needs?)(?: (?:a|an|the))?|"
        r"(?:requieren?|necesitan?)(?: (?:un|una|el|la))?)|"
        r"(?P<depends_on>depends? on|relies on|rely on|dependen? de)|"
        r"(?P<based_on>is based on|are based on|se basan? en))\s+",
        prefix,
        re.IGNORECASE,
    )
    if not match or re.search(
        r"\b(no|not|never|neither|without|may|might|could|if|unless|does|do|"
        r"cannot|would|should|can|will|possibly|sin|nunca|ni|tampoco|"
        r"quizás|si|puede|podría|example|ejemplo)\b",
        match["subject"],
        re.IGNORECASE,
    ):
        return None
    return {"start": left + match.start("subject"), "end": right, "reason": match.lastgroup or ""}

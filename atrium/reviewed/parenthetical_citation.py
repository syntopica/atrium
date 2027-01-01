"""Locate evidence labels and measurement tables in parentheses."""

import re

from atrium.reviewed.citation_prefix import citation_prefix


def parenthetical_citation(text: str, start: int, end: int) -> dict[str, int | str] | None:
    """Include the closing parenthesis in a reviewable source range."""
    if not text.startswith(")", end) or text[end + 1 :].lstrip().startswith("?"):
        return None
    label = re.match(r"\[([^\]]+)\]\(", text[start:end])
    if not label:
        return None
    prefix = citation_prefix(text, start)
    claim, opening, detail = prefix.rpartition("(")
    min_words = 2
    if (
        not opening
        or len(claim.split()) < min_words
        or re.search(
            r"[\[\]?!¿¡]|\b(?:see|example|ejemplo|véase|ver|if|may|might|could|quizás|"
            r"more details|más detalles|no evidence|sin evidencia)\b",
            prefix,
            re.I,
        )
    ):
        return None
    name = label[1].casefold()
    if name in {"evidence", "evidencia", "pruebas"} and not detail.strip():
        reason = "evidence_citation"
    elif (
        re.match(r"^(?:full )?(?:tables?|tablas?)\b", name)
        and (not detail.strip() or (detail.rstrip().endswith(",") and ")" not in detail))
        and re.search(
            r"\b(?:mean|median|measured|media|mediana|medid[oa]s?)\b|\d\s*(?:[kmg]b|ms)\b",
            prefix,
            re.I,
        )
    ):
        reason = "measurement_source"
    else:
        return None
    return {"start": start - len(prefix), "end": end + 1, "reason": reason}

"""Locate an attributed finding whose grammatical subject is a resolved link."""

import re


def reported_finding(text: str, start: int, end: int) -> dict[str, int | str] | None:
    """Keep only short declarative statements with explicit reporting verbs."""
    line = text.rfind("\n", 0, start) + 1
    before = text[line:start]
    subject = re.search(
        r"(?:^ {0,3}(?:[-*+] +)?|[.!]\s+)(?P<article>(?:(?:the|el|la|los|las) +)?)$",
        before,
        re.IGNORECASE,
    )
    if not subject or "\n" in text[start:end]:
        return None
    left = line + subject.start("article")
    tail = text[end:].split("\n", 1)[0].rstrip()
    sentence = re.search(r"[.!?](?=\s|$)", tail)
    if sentence:
        tail = tail[: sentence.end()]
    if not re.fullmatch(
        r" +(?:found|measured|reported|reproduced|verified|confirmed|showed|"
        r"encontró|midió|informó|reprodujo|verificó|confirmó|mostró) +"
        r"[^\[\]?!¿¡]+",
        tail,
        re.IGNORECASE,
    ):
        return None
    return {"start": left, "end": end + len(tail), "reason": "reported_finding"}

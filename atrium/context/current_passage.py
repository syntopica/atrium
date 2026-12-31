"""Locate an independent passage in the same redacted text used for citations."""

from atrium.context.excerpt_match import excerpt_match
from atrium.context.is_outdated_mention import is_outdated_mention
from atrium.context.names_retirement import names_retirement
from atrium.context.retirement import Retirement
from atrium.retrieve.hit import Hit
from atrium.session.redact_sensitive_text import redact_sensitive_text


def current_passage(hit: Hit, query: str, retirements: list[Retirement]) -> tuple[int, int] | None:
    """Keep the original ranking only for a matched line free of retired terms."""
    if hit.role not in ("assistant", "user", "synthesis") or "\n" not in hit.text:
        return None
    named = [one for one in retirements if names_retirement(hit.text, one)]
    if not any(is_outdated_mention(hit, one) for one in named) or any(
        names_retirement(query, one) for one in named
    ):
        return None
    text = redact_sensitive_text(hit.text)
    match = excerpt_match(text, query)
    if match is None:
        return None
    start = text.rfind("\n", 0, match[0]) + 1
    end = text.find("\n", match[1])
    if end == -1:
        end = len(text)
    if any(names_retirement(text[start:end], one) for one in retirements):
        return None
    return start, end

"""Recognize linked installation actions that introduce a prerequisite."""

import re


def installation_step(prefix: str, label: str, tail: str) -> bool:
    """Require a follow-up action for temporal clauses or an explicit install directive."""
    if re.search(
        r"\b(?:not|no|never|sin|if|si|optional(?:ly)?|opcional(?:es|mente)?)\b",
        prefix + label + " " + tail,
        re.I,
    ):
        return False
    if re.match(r",\s+\w", tail):
        if re.fullmatch(r"after\s+", prefix, re.I):
            return bool(re.match(r"installing\s+\S", label, re.I))
        if re.fullmatch(r"after you(?:['\u2019]ve| have)\s+", prefix, re.I):
            return bool(re.match(r"installed\s+\S", label, re.I))
        if re.fullmatch(r"después de\s+", prefix, re.I):
            return bool(re.match(r"instalar\s+\S", label, re.I))
    return bool(
        re.fullmatch(r"(?:(?:create|activate) [\w -]{1,80} and )?perform an?\s+", prefix, re.I)
        and re.fullmatch(r"(?:editable|local|clean) install", label, re.I)
    )

"""Recognize automated mail classification without encoding an installation name."""

import re


def is_mail_classifier_job(opening: str) -> bool:
    """Match the full template sentence at the start of a normalized prompt."""
    return (
        re.match(
            r"You are an email classifier for [\w.-]+, a personal email intelligence tool\.",
            opening,
        )
        is not None
    )

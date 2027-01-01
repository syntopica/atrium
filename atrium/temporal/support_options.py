"""Optional views of a correction preview."""

from typing import TypedDict


class SupportOptions(TypedDict, total=False):
    """Keep the original report unchanged unless a view is requested."""

    explain: str | None
    timeline: str | None
    review_plan: bool

"""One moving clock bounded by the requested snapshot."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class TimelineWindow:
    """Keep the other clock fixed throughout replay."""

    axis: str
    known: datetime
    effective: datetime

"""A synthetic, reviewed procedure trial."""

from dataclasses import dataclass

from benchmarks.inspector.passage import Passage


@dataclass(frozen=True)
class Attempt:
    """Bind the action to the original passage and the independently checked result."""

    citation: Passage
    project: str
    condition: str
    action: str
    check: str
    passed: bool
    reviewed: bool
    origin: str

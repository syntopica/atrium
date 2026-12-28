"""One group of exactly matching assertions retaining every source pointer."""

from dataclasses import dataclass

from atrium.curate.temporal_assertion import TemporalAssertion


@dataclass(frozen=True)
class TemporalFinding:
    """A review status shared by a set of matching citations."""

    status: str
    assertions: frozenset[TemporalAssertion]

    @property
    def corroborated(self) -> bool:
        """Count distinct supported event records, regardless of competing values."""
        return (
            self.status in {"active", "conflict"}
            and len({row.record_id for row in self.assertions}) > 1
        )

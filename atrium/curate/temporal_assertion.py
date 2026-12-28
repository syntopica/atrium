"""A reviewer-supplied validity window attached to an original event span."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime

from atrium.context.supersession import Supersession


@dataclass(frozen=True, kw_only=True)
class TemporalAssertion:
    """One explicit value of a single-valued property, with its source citation."""

    scope: str
    subject: str
    property_name: str
    conditions: str
    value: str
    valid_from: datetime
    expires_at: datetime | None
    record_id: str
    revision_sha256: str
    span: tuple[int, int]
    observed_at: str | None
    supersession: Supersession | None = None

    @property
    def key(self) -> tuple[str, str, str, str]:
        """Only values under this exact key are mutually exclusive."""
        return self.scope, self.subject, self.property_name, self.conditions

    def __post_init__(self) -> None:
        """Reject missing identifiers, ambiguous instants and empty intervals."""
        if any(not field.strip() for field in (*self.key, self.value)):
            raise ValueError("specify scope, subject, property, conditions and value")
        for digest in (self.record_id, self.revision_sha256):
            if not re.fullmatch("[0-9a-f]{64}", digest):
                raise ValueError("expected an event record ID and revision digest")
        if self.supersession is not None:
            target = self.supersession.superseded_by
            if target == self.record_id or not re.fullmatch("[0-9a-f]{64}", target):
                raise ValueError("a correction must reference a different record ID")
        if not isinstance(self.span, tuple) or any(type(offset) is not int for offset in self.span):
            raise ValueError("expected an immutable pair of integer offsets")
        start, end = self.span
        if not 0 <= start < end:
            raise ValueError("expected a nonempty half-open source span")
        if self.valid_from.utcoffset() is None:
            raise ValueError("validity requires a UTC offset")
        if self.expires_at is not None and (
            self.expires_at.utcoffset() is None
            or self.expires_at.astimezone(UTC) <= self.valid_from.astimezone(UTC)
        ):
            raise ValueError("expiry requires a UTC offset and must follow the start")

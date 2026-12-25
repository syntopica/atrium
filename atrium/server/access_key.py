"""One active access key, as the server knows it: never the key itself."""

from dataclasses import dataclass


@dataclass(frozen=True)
class AccessKey:
    """Who a key belongs to and what it may do."""

    key_id: str
    name: str
    permissions: frozenset[str]
    source: bool
    created: str

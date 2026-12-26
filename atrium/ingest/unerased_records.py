"""The registry records that may still be served."""

from collections.abc import Mapping
from typing import Any

from atrium.erase.read_erased import read_erased
from atrium.state.state_directory import state_directory


def unerased_records(chosen: Mapping[str, Any]) -> dict[str, Any]:
    """Return ``chosen`` without any record of an erased conversation."""
    erased = read_erased(state_directory())
    return {
        key: record for key, record in chosen.items() if record["conversation_id"] not in erased
    }

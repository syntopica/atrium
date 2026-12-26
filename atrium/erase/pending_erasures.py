"""Say whether an erasure is unfinished, and for which conversations."""

from pathlib import Path

from atrium.erase.read_journal import read_journal


def pending_erasures(state: Path) -> dict[str, frozenset[str]]:
    """Return {target generation: conversation ids} of every unfinished erasure.

    Empty when nothing is pending. The permanent ``read_erased`` list cannot
    answer this: it keeps completed erasures too.
    """
    return {
        journal.name.removeprefix("erase-").removesuffix(".journal.json"): frozenset(
            read_journal(journal)[0]
        )
        for journal in sorted(state.glob("erase-*.journal.json"))
    }

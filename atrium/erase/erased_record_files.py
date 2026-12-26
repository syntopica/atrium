"""The registry files, backups included, synthesized from erased conversations."""

import json
from collections.abc import Collection
from pathlib import Path


def erased_record_files(
    registry: Path, conversation_ids: Collection[str]
) -> tuple[list[Path], list[Path]]:
    """Return the record files to erase, and the paths that could not be judged.

    The backups a rekey or a reset left beside ``records`` (``records.bak-*``,
    ``records.empty-*``) hold the same model output, so an erasure that skipped
    them would leave the text on disk. A file or directory that cannot be read
    may hold it too, so it is returned rather than skipped. The scratch file of
    a killed write goes even when its JSON is cut short: nothing will finish it.
    A readable file that is not a record is left alone.
    """
    found: list[Path] = []
    unreadable: list[Path] = []
    if not registry.exists():
        return found, unreadable
    try:
        directories = [p for p in registry.iterdir() if p.name.startswith("records") and p.is_dir()]
    except OSError:
        return found, [registry]
    for directory in sorted(directories):
        try:
            paths = sorted(directory.iterdir())
        except OSError:
            unreadable.append(directory)
            continue
        for path in paths:
            scratch = path.suffix.startswith(".tmp-")
            if path.suffix != ".json" and not scratch:
                continue
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                (found if scratch else unreadable).append(path)
                continue
            if isinstance(record, dict) and record.get("conversation_id") in conversation_ids:
                found.append(path)
    return found, unreadable

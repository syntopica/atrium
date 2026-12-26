"""Map router choices to indexed sections without trusting any returned text."""

from typing import Any


def select_sections(pages: dict[str, dict[str, Any]], matches: list[Any]) -> list[dict[str, Any]]:
    """Keep one valid section per listed page and fall back to the first ranking."""
    selected: dict[str, int] = {}
    for match in matches:
        if not isinstance(match, dict):
            continue
        path, section = match.get("path"), match.get("section")
        if not isinstance(path, str) or path not in pages or type(section) is not int:
            continue
        if 1 <= section <= len(pages[path]["sections"]):
            selected.setdefault(path, section - 1)
    if not selected:
        selected = dict.fromkeys(pages, 0)
    return [
        {
            "note_path": path,
            "title": pages[path]["title"],
            "source_sha256": pages[path]["source_sha256"],
            "trust": "curated",
            "role": "note",
            **pages[path]["sections"][section],
        }
        for path, section in selected.items()
    ]

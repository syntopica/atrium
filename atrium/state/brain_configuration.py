"""Load the machine's overrides after the instance's tracked page configuration."""

import json
from pathlib import Path
from typing import Any


def brain_configuration(data: Path) -> dict[str, Any]:
    """Merge by key so a local array replaces the entire tracked array."""
    result: dict[str, Any] = {}
    for filename in ("syntopica.config.json", "syntopica.local.json"):
        try:
            document = json.loads((data / filename).read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        if not isinstance(document, dict) or not isinstance(document.get("brain", {}), dict):
            raise ValueError(f"{filename} must contain an object with a brain section")
        result.update(document.get("brain", {}))
    if "pages" not in result:
        raise ValueError("brain.pages is not declared")
    return result

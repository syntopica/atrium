"""The source files that decide what a record looks like when it leaves."""

import ast
import importlib.util
from pathlib import Path


def redaction_sources() -> list[Path]:
    """Follow the imports of the redaction and the digest through ``atrium``."""
    pending = ["atrium.sync.redact_output", "atrium.sync.record_digest"]
    found: dict[str, Path] = {}
    while pending:
        name = pending.pop()
        if name in found:
            continue
        spec = importlib.util.find_spec(name)
        if spec is None or spec.origin is None:
            raise ImportError(f"no source for {name}")
        found[name] = Path(spec.origin)
        pending.extend(
            node.module
            for node in ast.walk(ast.parse(found[name].read_bytes()))
            if isinstance(node, ast.ImportFrom)
            and node.module
            and node.module.startswith("atrium.")
        )
    return [found[name] for name in sorted(found)]

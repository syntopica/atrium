"""Load only independent verified decisions."""

import json
from pathlib import Path

from benchmarks.feedback.reviewed_case import ReviewedCase
from benchmarks.feedback.unique_fields import unique_fields
from benchmarks.feedback.validate_case import validate_case


def read_cases(path: Path) -> tuple[list[ReviewedCase], int]:
    """Suppress sensitive values in diagnostics."""
    rows = []
    ignored = 0
    with path.open(encoding="utf-8") as stream:
        for index, line in enumerate(stream, 1):
            try:
                case = json.loads(line, object_pairs_hook=unique_fields)
                if case.get("verified") is not True or case.get("independent") is not True:
                    ignored += 1
                    continue
                validate_case(case)
                rows.append(case)
            except (TypeError, KeyError, AttributeError, ValueError, OverflowError):
                raise ValueError(f"Invalid reviewed input on line {index}") from None
    return rows, ignored

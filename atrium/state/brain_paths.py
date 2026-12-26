"""Validate the configured paths before a page refresh can sweep existing rows."""

from pathlib import Path


def brain_paths(data: Path, key: str, values: object) -> tuple[Path, ...]:
    """Accept instance-relative directories only, excluding indirect paths."""
    if not isinstance(values, list):
        raise ValueError(f"brain.{key} must name directories")
    result = []
    for value in values:
        if not isinstance(value, str) or not value.strip() or Path(value).is_absolute():
            raise ValueError(f"brain.{key} requires nonempty relative paths")
        path = data / value
        if ".." in Path(value).parts or path.resolve() != path:
            raise ValueError(f"brain.{key} must stay inside the instance without symlinks")
        result.append(path)
    return tuple(dict.fromkeys(result))

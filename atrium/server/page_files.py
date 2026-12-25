"""The pages a server folder holds."""

from pathlib import Path


def page_files(data: Path) -> dict[str, list[Path]]:
    """Map ``provider/path`` to its files, one for each role it is stored under."""
    held: dict[str, list[Path]] = {}
    for file in sorted((data / "pages").glob("*/*/**/*.md")):
        provider, _role, *parts = file.relative_to(data / "pages").parts
        held.setdefault("/".join((provider, *parts)), []).append(file)
    return held

"""Read the machine's instance pointer independently of the shell environment."""

from pathlib import Path

from atrium.state.find_data_directory import CONFIG_NAME


def read_default_instance(home: Path | None = None) -> Path | None:
    """Accept one absolute or home-relative directory with an instance config."""
    base = Path.home() if home is None else home
    pointer = base / ".config" / "atrium" / "instance"
    try:
        if not pointer.is_file():
            return None
        name = pointer.read_text(encoding="utf-8-sig").strip()
        if len(name.splitlines()) != 1:
            return None
        path = Path(name)
        if path.parts and path.parts[0] == "~":
            path = base.joinpath(*path.parts[1:])
        if not path.is_absolute():
            return None
        data = path.resolve()
        return data if (data / CONFIG_NAME).is_file() else None
    except (OSError, RuntimeError, ValueError):
        return None

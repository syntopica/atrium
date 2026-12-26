"""Check which instance a caller in an unrelated repository will reach."""

from pathlib import Path

from atrium.doctor.finding import Finding
from atrium.state.instance_directory import instance_directory
from atrium.state.read_default_instance import read_default_instance


def instance_resolution() -> Finding:
    """Check the file directly so local discovery cannot mask a missing default."""
    default = read_default_instance()
    selected = instance_directory()
    if default is None:
        return Finding(
            "instance",
            "broken" if selected else "warn",
            "No valid default instance. Set the directory containing syntopica.config.json "
            "in ~/.config/atrium/instance.",
            {},
            "instance_unresolved",
        )
    if (Path.home() / ".atrium" / "index.sqlite3").is_file():
        return Finding(
            "instance",
            "warn",
            "A legacy index exists alongside the default instance. Check callers before removal.",
            {},
            "legacy_state_present",
        )
    if selected != default:
        return Finding(
            "instance",
            "ok",
            "This invocation selected an instance other than the machine default.",
            {},
            "instance_differs",
        )
    return Finding(
        "instance", "ok", "The machine default resolves to this instance.", {}, "instance_resolved"
    )

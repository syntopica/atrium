"""Prevent remembered statements from silently landing in the legacy registry."""

from pathlib import Path

from atrium.context.context_configuration import context_configuration


def require_selected_registry(registry: Path) -> None:
    """Allow an intentional standalone store, including an explicit legacy path."""
    if context_configuration(registry.parent)["status"] == "legacy_default":
        raise ValueError(
            "no instance selected; refusing the implicit ~/.atrium/synthesis registry. "
            "Set SYNTOPICA_DATA to the instance or ATRIUM_STATE to a standalone state directory."
        )

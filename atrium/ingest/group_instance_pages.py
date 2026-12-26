"""Partition page roots by the innermost shared Git repository."""

from pathlib import Path

from atrium.ingest.page_group import PageGroup
from atrium.state.brain_configuration import brain_configuration
from atrium.state.brain_paths import brain_paths


def group_instance_pages(data: Path) -> list[PageGroup]:
    """Assign each page directory to one provider and exclude nested mounts and sources."""
    config = brain_configuration(data)
    pages = brain_paths(data, "pages", config["pages"])
    mounts = brain_paths(data, "shared", config.get("shared", []))
    sources = brain_paths(data, "sources", [config.get("sources", "sources")])
    if data in mounts or len({mount.name for mount in mounts}) != len(mounts):
        raise ValueError("brain.shared requires distinct named mounts below the instance")
    groups: list[PageGroup] = []
    for repo in (data, *mounts):
        nested = tuple(other for other in mounts if other != repo and other.is_relative_to(repo))
        owned = tuple(
            page
            for page in pages
            if page.is_relative_to(repo) and not any(page.is_relative_to(child) for child in nested)
        )
        if not owned:
            continue
        if any(page.is_relative_to(sources[0]) for page in owned):
            raise ValueError("brain.pages cannot include a directory inside brain.sources")
        provider = "brain" if repo == data else f"brain-{repo.name}"
        groups.append(PageGroup(provider, repo, owned, sources + nested))
    return groups

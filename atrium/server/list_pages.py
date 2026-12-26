"""Compare the source's full list of pages with the ones the server holds."""

import sqlite3
from pathlib import Path
from typing import Any

from atrium.server.hold_data_lock import hold_data_lock
from atrium.server.index_pending import index_pending
from atrium.server.inside_folder import inside_folder
from atrium.server.mark_pending import mark_pending
from atrium.server.page_files import page_files
from atrium.server.removable_pages import removable_pages
from atrium.server.valid_page_path import valid_page_path
from atrium.server.valid_provider_name import valid_provider_name
from atrium.sync.page_digest import page_digest


def list_pages(
    data: Path,
    connection: sqlite3.Connection,
    listed: dict[str, str],
    confirm_removal: bool,
    providers: list[str] | None = None,
) -> dict[str, Any]:
    """Remove the pages absent from ``listed`` and return what to send.

    Without ``confirm_removal``, a list that would remove more than a tenth of
    the held pages of one provider changes nothing and returns ``would_remove``
    alone. ``held`` counts omitted pages kept because no inventory covered them.
    """
    with hold_data_lock(data):
        held = page_files(data)
        removed, would_remove = removable_pages(set(held), set(listed), providers, confirm_removal)
        if would_remove:
            return {"would_remove": would_remove}
        kept = len(held.keys() - listed.keys()) - len(removed)
        mark_pending(data, pages=[name.split("/", 1)[1] for name in removed])
        for name in removed:
            for file in held[name]:
                inside_folder(data, file).unlink()
        index_pending(data, connection)
        wanted = [
            name
            for name, digest in listed.items()
            if valid_provider_name(name.partition("/")[0])
            and valid_page_path(name.partition("/")[2])
            and (
                len(held.get(name, [])) != 1
                or digest
                != page_digest(
                    held[name][0].relative_to(data / "pages").parts[1],
                    held[name][0].read_bytes(),
                )
            )
        ]
    return {"wanted": wanted, "removed": removed, **({"held": kept} if kept else {})}

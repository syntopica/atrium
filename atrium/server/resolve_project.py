"""The stored project a hosted session means by a name."""

import re
import sqlite3

from atrium.server.hosted_refusal_error import HostedRefusalError
from atrium.sql.load_sql import load_sql

# A client knows its project by the folder it works in, on a disk that is not this one.
_HOME_DIRECTORY = re.compile(r"^(?:~|/Users/[^/]+|/home/[^/]+)(?=/)")


def resolve_project(connection: sqlite3.Connection, name: str) -> str:
    """Return ``name`` when stored, else the only project whose last part it is.

    A name in the stored form of a path under a home directory is taken as given:
    a computer sends its own project, which may hold no record yet or only
    records of its subdirectories. A full path under a home directory is read in
    that form, unless a project is stored under the path itself.

    Raises:
        HostedRefusalError: several projects end in ``name``, or none does.
    """
    if name.startswith("[HOME]/"):
        return name
    projects = {row[0] for row in connection.execute(load_sql("server/projects"))}
    if name in projects:
        return name
    matches: list[str] = sorted(p for p in projects if p.rstrip("/").rsplit("/", 1)[-1] == name)
    if len(matches) == 1:
        return matches[0]
    stored_form = _HOME_DIRECTORY.sub("[HOME]", name).rstrip("/")
    if stored_form.startswith("[HOME]/"):
        return stored_form
    if matches:
        raise HostedRefusalError(f"several projects have that name: {', '.join(matches)}")
    raise HostedRefusalError("no project has that name: give its folder name or full path")

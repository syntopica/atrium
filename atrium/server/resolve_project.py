"""The stored project a hosted session means by a name."""

import sqlite3

from atrium.server.hosted_refusal_error import HostedRefusalError
from atrium.sql.load_sql import load_sql


def resolve_project(connection: sqlite3.Connection, name: str) -> str:
    """Return ``name`` when stored, else the only project whose last part it is.

    Raises:
        HostedRefusalError: several projects end in ``name``, or none does.
    """
    projects = {row[0] for row in connection.execute(load_sql("server/projects"))}
    if name in projects:
        return name
    matches: list[str] = sorted(p for p in projects if p.rstrip("/").rsplit("/", 1)[-1] == name)
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise HostedRefusalError(f"several projects have that name: {', '.join(matches)}")
    raise HostedRefusalError("no project has that name")

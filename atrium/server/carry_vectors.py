"""Keep the vectors of unchanged text across a rebuild."""

import json
import logging
import sqlite3
from pathlib import Path

from atrium.embed.semantic_roles import SEMANTIC_ROLES
from atrium.sql.load_sql import load_sql


def carry_vectors(rebuilt: sqlite3.Connection, old: Path) -> None:
    """Copy from ``old``; an index too damaged to read only costs a new embedding."""
    try:
        rebuilt.execute(load_sql("server/attach_old"), (str(old),))
        try:
            with rebuilt:
                rebuilt.execute(load_sql("server/carry_vectors"), (json.dumps(SEMANTIC_ROLES),))
                rebuilt.execute(load_sql("server/carry_dense_generation"))
        finally:
            rebuilt.execute(load_sql("server/detach_old"))
    except sqlite3.Error as error:
        logging.getLogger(__name__).warning("vectors not carried: %s", type(error).__name__)

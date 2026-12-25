"""Invented records and server folders shared by the server tests."""

import hashlib
import json

from load_test_sql import load_test_sql

from atrium.server.access_key import AccessKey
from atrium.server.import_records import import_records
from atrium.store.open_store import open_store
from atrium.sync.exported_record import ExportedRecord

PROJECT = "[HOME]/p/demo"


def access_key(key_id="source-key", *, source=True):
    return AccessKey(key_id, key_id, frozenset({"sync"}), source, "2026-10-01T00:00:00Z")


def job_key(name):
    return hashlib.sha256(name.encode()).hexdigest()[:32]


def exported(conversation_id, episode="ep-1", project=PROJECT, model="codex-cli-default", **output):
    key = job_key(f"{conversation_id}-{episode}-{model}")
    record = {
        "job_key": key,
        "conversation_id": conversation_id,
        "episode_id": f"{conversation_id}-{episode}",
        "model_requested": model,
        "authored_at": "2026-10-01T00:00:00Z",
        "output": {
            "title": "Title",
            "summary": f"the durable decision of {conversation_id} {episode}",
            "facts": [],
            "open_ends": [],
            **output,
        },
    }
    return ExportedRecord(key, record, project)


def send(data, records, key=None):
    connection = open_store(data / "index.sqlite3")
    try:
        return import_records(data, connection, records, key or access_key())
    finally:
        connection.close()


def rows(index):
    """Role, text, workspace, title and record id of every indexed row."""
    connection = open_store(index)
    try:
        query = load_test_sql("server/indexed_rows")
        return sorted(connection.execute(query).fetchall(), key=json.dumps)
    finally:
        connection.close()


def marks(index):
    """The supersession table."""
    connection = open_store(index)
    try:
        return connection.execute(load_test_sql("server/supersessions")).fetchall()
    finally:
        connection.close()


def found(index, word):
    return [row for row in rows(index) if word in row[1]]

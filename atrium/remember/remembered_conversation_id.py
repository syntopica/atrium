"""The conversation id of one remembered statement."""

import hashlib


def remembered_conversation_id(
    workspace: str | None, output_json: str, supersedes: list[str], writer_id: str | None = None
) -> str:
    """Hash the project, the exact statement and what it replaces.

    The same statement remembered twice for the same project is one record, so
    an agent that retries a call does not double what it said. A hosted writer
    is part of the id, so its statement never becomes the owner's own record.
    """
    head = ["remember"] if writer_id is None else ["remember-writer", writer_id]
    payload = "\x00".join([*head, workspace or "", output_json, *supersedes])
    return hashlib.sha256(payload.encode()).hexdigest()

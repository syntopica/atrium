"""Replace one of the four files the source sends whole."""

from pathlib import Path

from atrium.erase.erased_conversations_file import erased_conversations_file
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.review.review_ledger_file import review_ledger_file
from atrium.server.extends_ledger import extends_ledger
from atrium.server.hold_data_lock import hold_data_lock
from atrium.server.invalid_request_error import InvalidRequestError
from atrium.server.keep_erasure_marks import keep_erasure_marks
from atrium.server.publish_bytes_atomically import publish_bytes_atomically
from atrium.server.valid_source_file import valid_source_file


def import_source_file(data: Path, name: str, content: bytes) -> bool:
    """Store ``content``; ``False`` keeps a ledger whose history differs.

    An erasure marked in the stored excluded list survives a list without it.

    Raises:
        InvalidRequestError: the name is unknown or the content could not be applied.
    """
    if not valid_source_file(name, content):
        raise InvalidRequestError("not a source file")
    environ = {"ATRIUM_STATE": str(data)}
    target = {
        "forget": forget_ledger_file(environ),
        "review": review_ledger_file(environ),
        "excluded": erased_conversations_file(data),
        "recipes": data / "synthesis" / "active-recipe.json",
    }[name]
    with hold_data_lock(data, "files"):
        ledger = name in ("forget", "review") and target.exists()
        if ledger and not extends_ledger(target, content):
            return False
        if name == "excluded" and target.exists():
            content = keep_erasure_marks(target.read_bytes(), content)
        publish_bytes_atomically(data, target, content)
    return True

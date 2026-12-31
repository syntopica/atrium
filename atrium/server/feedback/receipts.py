"""Bound the lifetime and count of caller-bound context receipts."""

from collections import OrderedDict
from threading import Lock
from time import monotonic
from typing import Any
from uuid import uuid4

from atrium.server.access_key import AccessKey
from atrium.server.feedback.receipt_payload import receipt_payload


class Receipts:
    """One cache per hosted application, cleared on restart."""

    def __init__(self, capacity: int = 1024) -> None:
        self.capacity = capacity
        self.entries: OrderedDict[str, tuple[float, AccessKey, dict[str, Any]]] = OrderedDict()
        self.lock = Lock()

    def issue(self, caller: AccessKey, answer: dict[str, Any]) -> str | None:
        """Bind the final result order to a new request."""
        payload = receipt_payload(answer)
        if payload is None:
            return None
        request_id = uuid4().hex
        payload["request_id"] = request_id
        with self.lock:
            now = monotonic()
            while self.entries and next(iter(self.entries.values()))[0] <= now:
                self.entries.popitem(last=False)
            self.entries[request_id] = (now + 1800, caller, payload)
            if len(self.entries) > self.capacity:
                self.entries.popitem(last=False)
        return request_id

    def lookup(self, caller: AccessKey, request_id: str) -> dict[str, Any]:
        """Do not reveal whether a receipt belongs to a different key."""
        with self.lock:
            entry = self.entries.get(request_id)
            if entry is not None and monotonic() >= entry[0]:
                del self.entries[request_id]
                entry = None
            if entry is None or entry[1] != caller:
                raise ValueError("Invalid receipt")
            return entry[2]

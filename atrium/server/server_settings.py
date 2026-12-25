"""What `server.json` holds, validated wherever it is built."""

import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


@dataclass(frozen=True)
class ServerSettings:
    """The settings of one server folder."""

    server_id: str
    url: str
    port: int | None
    socket: str | None
    threads: int = 4
    words_only: bool = False
    max_requests: int = 8

    def __post_init__(self) -> None:
        """Refuse settings no server could run with.

        Raises:
            ValueError: the listener, the URL or a limit is not usable.
        """
        if (self.port is None) == (self.socket is None):
            raise ValueError("set exactly one of port and socket")
        if self.port is not None and not 1 <= self.port <= 65535:  # noqa: PLR2004 -- TCP range
            raise ValueError("port must be between 1 and 65535")
        if self.socket == "":
            raise ValueError("socket must be a path")
        url = urlsplit(self.url)
        _ = url.port  # raises ValueError on a port that is not a number in range
        local = url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1")
        if not url.hostname or not (url.scheme == "https" or local):
            raise ValueError("url must be https; http is allowed only for localhost and 127.0.0.1")
        if self.threads < 1 or self.max_requests < 1:
            raise ValueError("threads and max_requests must be at least 1")

    @classmethod
    def read(cls, data: Path) -> "ServerSettings":
        """Load the settings of the server folder ``data``."""
        return cls(**json.loads((data / "server.json").read_text(encoding="utf-8")))

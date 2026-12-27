"""The server this computer's agents ask, when the person chose one."""

import json
import os
import subprocess
from pathlib import Path

from atrium.state.state_directory import state_directory
from atrium.sync.check_server_url import check_server_url
from atrium.sync.connection import Connection
from atrium.sync.sync_error import SyncError


def hosted_connection(state: Path) -> Connection | None:
    """Return the server of ``~/.config/atrium/hosted.json``, or ``None`` without one.

    The file is ``{"url": ..., "headers_command": ...}``. It is read from the
    home directory only: an instance found around the working directory could
    otherwise run a command and receive the questions. It answers for the
    machine's default instance only; ``ATRIUM_STATE`` asks this computer.

    Raises:
        SyncError: the file is damaged, or its command gives no key.
    """
    path = Path.home() / ".config" / "atrium" / "hosted.json"
    if os.environ.get("ATRIUM_STATE") or not path.is_file():
        return None
    if state.resolve() != state_directory({}, Path("/")).resolve():
        return None
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        url = check_server_url(str(document["url"]))
        command = [str(Path(document["headers_command"]).expanduser())]
        answer = subprocess.run(command, capture_output=True, check=True, timeout=5)
        scheme, key = json.loads(answer.stdout)["Authorization"].split(" ", 1)
        if scheme != "Bearer":
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        # Nothing quoted: these errors can carry what the command printed.
        raise SyncError(f"{path} names no usable server or key") from None
    return Connection(url, key, {})

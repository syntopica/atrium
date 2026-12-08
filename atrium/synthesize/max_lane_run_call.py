"""One forced-tool call on the Max OAuth lane, through the shared max-lane-run command."""

import json
import os
import shlex
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from atrium.synthesize.max_lane_model import max_lane_model
from atrium.synthesize.quota_exhausted_error import QuotaExhaustedError

COMMAND_VARIABLE = "ATRIUM_MAX_LANE_RUN"


def max_lane_run_call(system_text: str, user_text: str, tool: dict[str, Any]) -> dict[str, Any]:
    """Return {"input": ..., "model": ..., "usage": ...} from one max-lane-run process.

    The command (``node <max-lane>/dist/bin/max-lane-run.js``) owns the Keychain
    read, the Claude Code handshake and token rotation. A 429 in its stderr means
    every account is spent, so the pass stops at the wall like the codex lane.
    """
    command = os.environ.get(COMMAND_VARIABLE, "").strip()
    if not command:
        raise RuntimeError(
            f"{COMMAND_VARIABLE} is not set; point it at the built max-lane-run entry "
            "point, e.g. 'node <max-lane checkout>/dist/bin/max-lane-run.js'"
        )
    with tempfile.TemporaryDirectory(prefix="atrium-max-") as scratch:
        system_path = Path(scratch) / "system.txt"
        tool_path = Path(scratch) / "tool.json"
        system_path.write_text(system_text)
        tool_path.write_text(json.dumps(tool))
        completed = subprocess.run(  # noqa: PLW1510 -- returncode handled below
            [
                *shlex.split(command),
                "--model",
                max_lane_model(),
                "--max-tokens",
                "4000",
                "--system",
                str(system_path),
                "--tool",
                str(tool_path),
            ],
            input=user_text,
            capture_output=True,
            text=True,
            timeout=900,
        )
    if completed.returncode != 0:
        failure = completed.stderr.strip()[-400:]
        if "HTTP status 429" in failure:
            raise QuotaExhaustedError(failure)
        raise RuntimeError(f"max-lane-run failed ({completed.returncode}): {failure}")
    envelope = json.loads(completed.stdout)
    return {"input": envelope["answer"], "model": envelope["model"], "usage": envelope["usage"]}

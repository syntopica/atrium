"""The scheduled refresh writes where the instance says, not at the schema defaults."""

import json
import os
import subprocess
from pathlib import Path


def test_custom_section_paths_reach_every_stage(tmp_path):
    (tmp_path / "syntopica.config.json").write_text(
        json.dumps({"conversations": {"path": "kept/chats"}, "atrium": {"path": "kept/index"}})
    )
    stub = tmp_path / "pnpm"
    stub.write_text(f'#!/bin/sh\necho "$*" >>"{tmp_path}/ran"\nexit 42\n')
    stub.chmod(0o700)
    env = {
        **os.environ,
        "PATH": f"{tmp_path}:/bin:/usr/bin",
        "SYNTOPICA_DATA": str(tmp_path),
        "SCRIBE_CHECKOUT": str(tmp_path),
        "MIN_INTERVAL": "0",
    }
    env.pop("ATRIUM_STATE", None)
    script = Path(__file__).parents[1] / "bin/atrium-refresh"
    subprocess.run(["sh", str(script)], env=env, check=False, timeout=20)

    state = tmp_path.resolve() / "kept/index"
    assert f"--output {state}/slice.jsonl" in (tmp_path / "ran").read_text()
    assert "stage export" in (state / "refresh.log").read_text()
    assert (tmp_path / "kept/chats").is_dir()
    assert not (tmp_path / "atrium").exists()

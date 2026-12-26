"""A broken clock file must not disable its own repair."""

import os
import subprocess
from pathlib import Path

import pytest

from atrium.doctor.refresh_health import refresh_health


@pytest.mark.parametrize("value", ["", "not a time", "nan", "inf", "01x.2"])
def test_invalid_stamp_allows_export(tmp_path, value):
    state = tmp_path / "atrium"
    state.mkdir()
    stamp = state / "last-refresh"
    stamp.write_text(value)
    assert refresh_health(stamp).severity == "broken"
    fake = tmp_path / "pnpm"
    fake.write_text("#!/bin/sh\nexit 42\n")
    fake.chmod(0o700)
    env = {
        **os.environ,
        "PATH": f"{tmp_path}:/bin:/usr/bin",
        "SYNTOPICA_DATA": str(tmp_path),
        "SCRIBE_CHECKOUT": str(tmp_path),
        "MIN_INTERVAL": "900",
    }
    result = subprocess.run(
        ["sh", str(Path(__file__).parents[1] / "bin/atrium-refresh")], env=env, check=False
    )
    assert result.returncode == 42
    assert "stage export" in (state / "refresh.log").read_text()

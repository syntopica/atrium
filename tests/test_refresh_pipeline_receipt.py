"""A later success must not hide an earlier failed stage."""

import json
import os
import subprocess
from pathlib import Path

import pytest
from fake_engine_python import fake_engine_python

from atrium.doctor.pipeline_health import pipeline_health


def _refresh(tmp_path, failing):
    state = tmp_path / "atrium"
    script = tmp_path / "engine/bin/atrium-refresh"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_bytes((Path(__file__).parents[1] / "bin/atrium-refresh").read_bytes())
    fake_engine_python(tmp_path / "engine")
    cli = tmp_path / "engine/.venv/bin/atrium"
    cli.parent.mkdir(parents=True, exist_ok=True)
    cli.write_text(
        f'#!/bin/sh\necho "$1" >>"{tmp_path}/ran"\n[ "$1" = "{failing}" ] && exit 7\nexit 0\n'
    )
    cli.chmod(0o700)
    stub = tmp_path / "pnpm"
    stub.write_text("#!/bin/sh\nexit 0\n")
    stub.chmod(0o700)
    env = {
        **os.environ,
        "PATH": f"{tmp_path}:/bin:/usr/bin",
        "SYNTOPICA_DATA": str(tmp_path),
        "SCRIBE_CHECKOUT": str(tmp_path),
        "MIN_INTERVAL": "0",
    }
    status = subprocess.run(["sh", str(script)], env=env, check=False, timeout=20).returncode
    return status, json.loads((state / "pipeline.json").read_text()), state


def test_a_complete_pass_leaves_one_complete_receipt(tmp_path):
    status, receipt, state = _refresh(tmp_path, "none")

    assert (status, receipt["complete"]) == (0, True)
    assert list(receipt["stages"]) == [
        "export", "import", "ingest", "ingest-synthesis", "ingest-pages", "embed",
    ]  # fmt: skip
    assert pipeline_health(state / "last-refresh").severity == "ok"


@pytest.mark.parametrize("failing", ["ingest-pages", "ingest-synthesis"])
def test_a_failed_stage_is_recorded_and_named(tmp_path, failing):
    status, receipt, state = _refresh(tmp_path, failing)

    assert (status, receipt["complete"], receipt["stages"][failing]) == (7, False, 7)
    assert not (state / "last-refresh").exists()
    finding = pipeline_health(state / "last-refresh")
    assert finding.severity == "warn"
    assert failing in finding.summary
    # A page failure does not keep the vectors back; a registry failure stops the pass.
    assert ("embed" in (tmp_path / "ran").read_text()) is (failing == "ingest-pages")


def test_an_old_complete_receipt_is_not_reported_healthy(tmp_path):
    _status, receipt, state = _refresh(tmp_path, "none")

    finding = pipeline_health(state / "last-refresh", now=receipt["finished_at"] + 90000)

    assert finding.severity == "warn"

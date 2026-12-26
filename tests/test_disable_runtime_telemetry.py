"""The model runtime reports nothing to its vendor."""

import os
import re
from pathlib import Path

from atrium.embed.disable_runtime_telemetry import disable_runtime_telemetry


def test_the_switch_the_runtime_reads_is_set(monkeypatch) -> None:
    monkeypatch.setenv("ORT_DISABLE_TELEMETRY", "")
    monkeypatch.delenv("ORT_DISABLE_TELEMETRY")
    disable_runtime_telemetry()
    assert os.environ["ORT_DISABLE_TELEMETRY"] == "1"


def test_every_import_of_the_runtime_comes_after_the_switch() -> None:
    package = Path(__file__).resolve().parents[1] / "atrium"
    imports = 0
    for path in package.rglob("*.py"):
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines):
            if re.fullmatch(r"\s*import onnxruntime", line):
                imports += 1
                assert lines[number - 1].strip() == "disable_runtime_telemetry()", path
    assert imports

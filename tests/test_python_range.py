"""An install must not pick an interpreter ONNX Runtime has no wheel for."""

import re
from pathlib import Path


def test_the_supported_range_stops_where_onnxruntime_wheels_stop():
    project = (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")

    assert re.search(r'^requires-python = ">=3\.11,<3\.15"$', project, re.MULTILINE)

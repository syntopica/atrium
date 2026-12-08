import json
import stat
import sys
from pathlib import Path

import pytest

from atrium.synthesize.max_lane_run_call import COMMAND_VARIABLE, max_lane_run_call
from atrium.synthesize.quota_exhausted_error import QuotaExhaustedError
from atrium.synthesize.synthesis_schema import SYNTHESIS_TOOL

_FAKE = """#!{python}
import json, sys
args = sys.argv[1:]
flag = lambda name: args[args.index(name) + 1]
if {fail!r}:
    sys.stderr.write({fail!r})
    sys.exit(1)
print(json.dumps({{"answer": {{"seen": [open(flag("--system")).read(),
    json.load(open(flag("--tool")))["name"], sys.stdin.read(), flag("--model")]}},
    "model": "resolved-id", "usage": {{"input_tokens": 3, "output_tokens": 4}}}}))
"""


def _install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fail: str = "") -> None:
    script = tmp_path / "fake-max-lane-run"
    script.write_text(_FAKE.format(python=sys.executable, fail=fail))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv(COMMAND_VARIABLE, str(script))


def test_envelope_maps_to_producer_result(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _install(tmp_path, monkeypatch)
    result = max_lane_run_call("sys text", "transcript", SYNTHESIS_TOOL)
    assert result == {
        "input": {"seen": ["sys text", SYNTHESIS_TOOL["name"], "transcript", "claude-sonnet-5"]},
        "model": "resolved-id",
        "usage": {"input_tokens": 3, "output_tokens": 4},
    }
    assert json.dumps(result)


def test_429_is_a_quota_wall(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _install(tmp_path, monkeypatch, "max-lane-run: HTTP status 429")
    with pytest.raises(QuotaExhaustedError):
        max_lane_run_call("s", "u", SYNTHESIS_TOOL)


def test_other_failures_stay_runtime_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _install(tmp_path, monkeypatch, "max-lane-run: no token")
    with pytest.raises(RuntimeError) as caught:
        max_lane_run_call("s", "u", SYNTHESIS_TOOL)
    assert not isinstance(caught.value, QuotaExhaustedError)


def test_missing_command_variable_fails_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(COMMAND_VARIABLE, raising=False)
    with pytest.raises(RuntimeError, match=COMMAND_VARIABLE):
        max_lane_run_call("s", "u", SYNTHESIS_TOOL)

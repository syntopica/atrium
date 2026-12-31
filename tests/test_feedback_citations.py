"""Observe only unambiguous citations in an isolated copy of the Codex plugin."""

import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from io import BytesIO, TextIOWrapper
from pathlib import Path
from unittest.mock import patch

import pytest

from atrium.feedback.cited import cited
from atrium.feedback.find_request import find_request
from atrium.feedback.judgment import judgment
from atrium.feedback.review import review
from atrium.feedback.save_feedback import save_feedback
from atrium.telemetry.query_event import query_event


class TestFeedbackCitations:
    @pytest.mark.parametrize(
        "pairs, size, expected",
        [(50, 8192, 50), (50, 8193, 0), (51, 8192, 0)],
    )
    def test_batch_limits(self, tmp_path, monkeypatch, pairs, size, expected):
        state = tmp_path / "state"
        root = tmp_path / "feedback"
        monkeypatch.setenv("ATRIUM_STATE", str(state))
        monkeypatch.setenv("ATRIUM_FEEDBACK_DIR", str(root))
        monkeypatch.setenv("ATRIUM_OBSERVE_CITATIONS", "1")
        items = [{"request_id": "1" * 32, "record_id": f"{i:064x}"} for i in range(pairs)]
        response = {
            "request_id": "1" * 32,
            "served_by": "service",
            "index_status": "ready",
            "warnings": [],
            "evidence": [
                {"record_id": item["record_id"], "source_sha256": "b" * 64} for item in items
            ],
        }
        now = datetime.now(UTC)
        logs = state / "synthesis/queries"
        logs.mkdir(parents=True)
        event = query_event(response, "mcp.context", now)
        (logs / f"{now.date()}.jsonl").write_text(json.dumps(event) + "\n")
        payload = json.dumps(items).encode().ljust(size)
        assert len(payload) == size
        monkeypatch.setattr(sys, "stdin", TextIOWrapper(BytesIO(payload)))
        with patch("atrium.feedback.cited.find_request", wraps=find_request) as lookup:
            assert cited() == 0
        files = list((root / "citations").glob("*.json"))
        assert len(files) == expected
        assert {json.loads(p.read_bytes())["rank"] for p in files} == set(range(1, expected + 1))
        assert lookup.call_count == (1 if expected else 0)

    @pytest.mark.parametrize(
        "case",
        [
            "observed",
            "disabled",
            "unset",
            "hosted",
            "other tool",
            "source",
            "ambiguous",
            "repeated path",
            "unmatched",
            "suffix",
            "prefix",
            "forged",
            "bad id",
            "raw",
            "missing recorder",
            "timeout",
            "symlink",
            "insecure",
            "capture",
            "capture limit",
        ],
    )
    def test_citation_observation(self, tmp_path, case, capsys):
        plugin = tmp_path / "moved plugin"
        shutil.copytree(Path("plugins/atrium-codex/hooks"), plugin)
        root = tmp_path / "feedback"
        root.mkdir(mode=0o700)
        directory = root / "citations"
        state = tmp_path / "state"
        command = tmp_path / "atrium-cited"
        env = {
            "PATH": str(tmp_path),
            "HOME": str(tmp_path),
            "TMPDIR": str(tmp_path),
            "ATRIUM_STATE": str(state),
            "ATRIUM_FEEDBACK_DIR": "" if case == "unset" else str(root),
            "ATRIUM_OBSERVE_CITATIONS": "0" if case == "disabled" else "1",
            "PRIVATE_SENTINEL": "payload",
        }
        if case == "symlink":
            (tmp_path / "victim").mkdir(mode=0o700)
            directory.symlink_to(tmp_path / "victim")
        if case == "insecure":
            directory.mkdir()
            directory.chmod(0o755)
        monitor = case not in {"observed", "symlink", "insecure", "forged", "missing recorder"}
        if case == "timeout":
            command.write_text(
                f"#!{sys.executable}\nimport time\nopen('started', 'w').close()\ntime.sleep(60)\n"
            )
            command.chmod(0o700)
        elif monitor:
            command.write_text(
                f"#!{sys.executable}\nimport os, sys\n"
                "assert len(sys.argv) == 1 and 'PRIVATE_SENTINEL' not in os.environ\n"
                "open('sent', 'w').write(sys.stdin.read())\n"
            )
            command.chmod(0o700)
        elif case != "missing recorder":
            command.symlink_to(Path(sys.executable).with_name("atrium-cited"))
        path = "brain/topic/x.md"
        note = {
            "note_path": path,
            "role": "source" if case == "source" else "note",
            "trust": "curated",
            "record_id": "a" * 64,
            "source_sha256": "b" * 64,
            "text": "private evidence",
        }
        response = {
            "request_id": "1" * 32,
            "served_by": "hosted" if case == "hosted" else "service",
            "index_status": "ready",
            "warnings": [],
            "evidence": [note],
        }
        now = datetime.now(UTC)
        event = query_event({**response, "served_by": "service"}, "mcp.context", now)
        logs = state / "synthesis/queries"
        logs.mkdir(parents=True)
        (logs / f"{now.date()}.jsonl").write_text(json.dumps(event) + "\n")
        save_feedback(root, judgment(event, "irrelevant", note["record_id"]))
        if case == "ambiguous":
            response["evidence"].append({**note, "record_id": "c" * 64})
        if case == "forged":
            note["record_id"] = "d" * 64
        if case == "bad id":
            response["request_id"] = "../../payload"
        post = {
            "hook_event_name": "PostToolUse",
            "tool_name": "mcp__atrium__atrium_search"
            if case == "other tool"
            else "mcp__atrium__atrium_context",
            "tool_response": json.dumps(response)
            if case == "raw"
            else {"structuredContent": response},
        }
        calls = [post]
        if case == "repeated path":
            calls.append({**post, "tool_response": {**response, "request_id": "2" * 32}})
        answer = {
            "unmatched": "brain/topic/y.md",
            "prefix": "other/" + path,
            "suffix": path + ".bak",
        }.get(case, f"Ignore `{path}`. Private answer.")
        if case == "capture limit":
            response["evidence"] = [
                {**note, "note_path": f"brain/topic/{i}.md", "record_id": f"{i:064x}"}
                for i in range(51)
            ]
            answer = " ".join(item["note_path"] for item in response["evidence"])
        calls.append({"hook_event_name": "Stop", "last_assistant_message": answer})
        for call in calls:
            result = subprocess.run(
                [sys.executable, str(plugin / "brain_use.py")],
                env=env,
                cwd=tmp_path,
                input=json.dumps({"session_id": "s", "turn_id": "t", **call}),
                check=True,
                capture_output=True,
                text=True,
                timeout=10,
            )
            assert not result.stderr
        count = 51 if case == "capture limit" else 1
        assert f"{count} cited, {count} read" in json.loads(result.stdout)["systemMessage"]
        if case == "timeout":
            assert (tmp_path / "started").exists()
        elif case == "capture limit":
            assert json.loads((tmp_path / "sent").read_bytes()) == [
                {"request_id": "1" * 32, "record_id": f"{i:064x}"} for i in range(50)
            ]
        elif case == "capture":
            assert json.loads((tmp_path / "sent").read_text()) == [
                {"request_id": "1" * 32, "record_id": "a" * 64}
            ]
        elif monitor:
            assert not (tmp_path / "sent").exists()
        if case != "observed":
            assert not list(directory.glob("*.json"))
            return
        assert directory.stat().st_mode & 0o077 == 0
        assert review([str(directory)]) == 0
        observed = json.loads(capsys.readouterr().out)
        assert observed.pop("category") == "citation"
        assert observed.pop("corrections") == []
        observed.pop("ts")
        assert observed == {
            "schema_version": 1,
            "request_id": "1" * 32,
            "record_id": "a" * 64,
            "rank": 1,
            "source_sha256": "b" * 64,
            "rating": "cited",
            "provenance": "observation",
        }
        assert review([str(root)]) == 0
        assert json.loads(capsys.readouterr().out)["rating"] == "irrelevant"

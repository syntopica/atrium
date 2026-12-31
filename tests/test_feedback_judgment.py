"""Only a completed local context request can supply feedback targets."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from atrium.feedback.find_request import find_request
from atrium.feedback.judgment import judgment
from atrium.telemetry.query_event import query_event


@pytest.mark.parametrize(
    ("case", "rating", "selected", "valid"),
    [
        ("synthesis", "helpful", "b" * 64, True),
        ("yesterday", "outdated", "b" * 64, True),
        ("second", "helpful", "b" * 64, True),
        ("second", "irrelevant", "b" * 64, True),
        ("empty", "missing", None, True),
        ("unknown", "helpful", "b" * 64, False),
        ("expired", "helpful", "b" * 64, False),
        ("cli", "helpful", "b" * 64, False),
        ("duplicate request", "helpful", "b" * 64, False),
        ("second", "helpful", "f" * 64, False),
        ("duplicate record", "helpful", "b" * 64, False),
        ("absent revision", "helpful", "b" * 64, False),
        ("invalid revision", "helpful", "b" * 64, False),
        ("uppercase revision", "helpful", "b" * 64, False),
        ("short revision", "helpful", "b" * 64, False),
        ("invalid record", "helpful", "untrusted", False),
        ("timeout", "missing", None, False),
        ("timeout warning", "missing", None, False),
        ("interrupted", "missing", None, False),
        ("unavailable", "missing", None, False),
        ("second", "private text", "b" * 64, False),
        ("second", "missing", "b" * 64, False),
        ("second", "helpful", None, False),
        ("malformed evidence", "helpful", "b" * 64, False),
    ],
)
def test_feedback_binds_to_returned_revision(tmp_path, case, rating, selected, valid):
    request_id = "1" * 32
    day = datetime.now(UTC) - timedelta(days={"yesterday": 1, "expired": 2}.get(case, 0))
    target = {"record_id": "b" * 64, "source_sha256": "c" * 64}
    if case == "synthesis":
        target["source_sha256"] = "c" * 32
    if case == "absent revision":
        del target["source_sha256"]
    malformed = {
        "invalid revision": "private text",
        "uppercase revision": "C" * 64,
        "short revision": "c" * 63,
    }
    if case in malformed:
        target["source_sha256"] = malformed[case]
    if case == "invalid record":
        target["record_id"] = "untrusted"
    evidence = [{"record_id": "a" * 64, "source_sha256": "d" * 64}, target]
    if case == "duplicate record":
        evidence.append(target)
    response = {
        "query": "private question",
        "scope": {"workspace": "private path"},
        "request_id": request_id,
        "served_by": "service_timeout" if case == "timeout" else "service",
        "warnings": {
            "timeout warning": ["context_service_timeout"],
            "interrupted": ["lexical_budget_exhausted"],
        }.get(case, []),
        "index_status": "unavailable" if case == "unavailable" else "ready",
        "evidence": [] if rating == "missing" and selected is None else evidence,
    }
    event = query_event(response, "cli.context" if case == "cli" else "mcp.context", day)
    if case == "malformed evidence":
        event["evidence"] = [None, target]
    directory = tmp_path / "synthesis" / "queries"
    directory.mkdir(parents=True)
    line = json.dumps(event) + "\n"
    if case in malformed:
        assert malformed[case] not in line
        assert "source_sha256" not in json.loads(line)["evidence"][1]
    (directory / f"{day.date()}.jsonl").write_text(line * (2 if case == "duplicate request" else 1))
    if not valid:
        with pytest.raises(ValueError):
            request = find_request(tmp_path, "2" * 32 if case == "unknown" else request_id)
            judgment(request, rating, selected)
        return
    result = judgment(find_request(tmp_path, request_id), rating, selected)
    assert datetime.fromisoformat(result.pop("ts")).utcoffset() == timedelta(0)
    assert result == {
        "schema_version": 1,
        "request_id": request_id,
        "provenance": "agent",
        "rating": rating,
        "record_id": selected,
        "source_sha256": target["source_sha256"] if selected else None,
        "rank": 2 if selected else None,
    }

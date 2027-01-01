"""Private event review never promotes an unverified vote."""

import json
from pathlib import Path

import pytest

from atrium.feedback.judgment import judgment
from atrium.feedback.review import review
from atrium.feedback.save_feedback import save_feedback
from atrium.server.feedback.hosted_judgment import hosted_judgment


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        "malformed",
        "rank",
        "extra",
        "ts",
        "found_verified",
        "over_record_id",
        "source_sha256",
        "start",
        "end",
        "unlinked",
        "rating",
        "verified_by",
        "replacement_record_id",
        "replacement_source_sha256",
        "effective_date",
        "withdraw",
        "wrong_withdrawal",
        "decision_extra",
        "duplicate_rating",
        "duplicate_action",
    ],
)
def test_feedback_review(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], invalid: str | None
) -> None:
    record = "a" * 64
    other = "b" * 64
    request = {
        "request_id": "1" * 32,
        "index_status": "ready",
        "served_by": "in_process",
        "warnings": [],
        "evidence": [
            {"record_id": record, "source_sha256": "c" * 32},
            {"record_id": other, "source_sha256": "d" * 64},
        ],
    }
    hosted = {**request, "served_by": "hosted", "incomplete": False, "request_id": "2" * 32}
    events = [
        judgment(request, "outdated", record),
        judgment(request, "helpful", other),
        judgment(request, "missing", None),
        hosted_judgment(hosted, {"rating": "outdated", "record_id": record}),
        hosted_judgment(
            hosted, {"rating": "preferred", "record_id": other, "over_record_id": record}
        ),
        hosted_judgment(
            hosted,
            {"rating": "missing", "found_record_id": "e" * 64, "found_source_sha256": "f" * 32},
        ),
    ]
    if invalid == "rank":
        events[0]["rank"] = True
    if invalid == "extra":
        events[1]["query"] = "PRIVATE"
    if invalid == "ts":
        events[0]["ts"] = "PRIVATE"
    if invalid == "found_verified":
        events[-1]["found_verified"] = True
    if invalid == "over_record_id":
        events[-2]["over_record_id"] = other
    for event in events:
        save_feedback(tmp_path, event)
    if invalid == "malformed":
        (tmp_path / "PRIVATE.json").write_text("PRIVATE")
    if invalid == "duplicate_rating":
        target = tmp_path / f"{request['request_id']}-{record}.json"
        target.write_text('{"rating":"helpful",' + target.read_text()[1:])
    decision = {
        "request_id": request["request_id"],
        "record_id": record,
        "source_sha256": "c" * 32,
        "start": 2,
        "end": 10,
        "replacement_record_id": other,
        "replacement_source_sha256": "d" * 64,
        "verified_by": "operator",
        "effective_date": "2026-02-01",
        "action": "replace",
    }
    if invalid in decision:
        decision[invalid] = {"start": -1, "end": 2, "source_sha256": "d" * 64}.get(
            invalid, "PRIVATE"
        )
    if invalid == "unlinked":
        decision["request_id"] = "3" * 32
    if invalid == "rating":
        decision.update(record_id=other, source_sha256="d" * 64, replacement_record_id=record)
    if invalid == "withdraw":
        decision["action"] = "withdraw"
    withdrawal = {**decision, "action": "withdraw", "effective_date": "2026-03-01"}
    if invalid == "wrong_withdrawal":
        withdrawal["replacement_source_sha256"] = "e" * 64
    if invalid == "decision_extra":
        withdrawal["comment"] = "PRIVATE"
    path = tmp_path / "reviews.jsonl"
    first = json.dumps(decision)
    if invalid == "duplicate_action":
        first = '{"action":"withdraw",' + first[1:]
    path.write_text(first + "\n" + json.dumps(withdrawal) + "\n")
    args = [str(tmp_path), "--decisions", str(path)]
    if invalid:
        assert review(args) != 0
        output = capsys.readouterr()
        assert "PRIVATE" not in output.out + output.err
        return
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    for date, active in [("2026-01-31", False), ("2026-02-01", True), ("2026-03-01", False)]:
        assert review([*args, "--as-of", date]) == 0
        rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
        assert sorted(row["category"] for row in rows) == [
            "discovery",
            "miss",
            "preference",
            "relevance",
            "staleness",
            "staleness",
        ]
        assert [c for row in rows for c in row["corrections"]] == ([decision] if active else [])
        assert review([*args, "--as-of", date, "--stale", "--revision", record, "c" * 32]) == 0
        group = json.loads(capsys.readouterr().out)
        assert group["ratings"] == {"outdated": 2}
        assert group["flags"] == [row for row in rows if row["rating"] == "outdated"]
    assert review([str(tmp_path)]) == 0
    assert all(not json.loads(line)["corrections"] for line in capsys.readouterr().out.splitlines())
    assert before == {p: p.read_bytes() for p in tmp_path.iterdir()}

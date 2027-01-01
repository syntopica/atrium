"""Review flags without conflating different evidence or inferring agreement."""

import json

from atrium.feedback.review import review
from atrium.feedback.save_feedback import save_feedback


def test_stale_revisions(tmp_path, capsys):
    for number, (record, revision, rating) in enumerate(
        [
            ("a", "c", "helpful"),
            ("a", "b", "outdated"),
            ("a", "c", "outdated"),
            ("a", "c", "irrelevant"),
            ("a", "c", "outdated"),
            ("d", "c", "helpful"),
            ("a", "c", "cited"),
        ]
    ):
        save_feedback(
            tmp_path,
            {
                "schema_version": 1,
                "ts": "2026-12-31T12:00:00Z",
                "request_id": str(number) * 32,
                "provenance": "observation" if rating == "cited" else "agent",
                "rating": rating,
                "record_id": record * 64,
                "source_sha256": revision * 64,
                "rank": number + 1,
            },
        )
    args = [str(tmp_path), "--stale"]
    assert review(args) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [row["source_sha256"] for row in rows] == ["c" * 64, "b" * 64]
    assert rows[0]["ratings"] == {"outdated": 2, "helpful": 1, "irrelevant": 1}
    assert [flag["rank"] for flag in rows[0]["flags"]] == [3, 5]
    assert rows[1]["ratings"] == {"outdated": 1}
    assert review([*args, "--revision", "a" * 64, "b" * 64]) == 0
    assert json.loads(capsys.readouterr().out) == rows[1]
    assert review([*args, "--revision", "a", "b"]) == 1
    assert not capsys.readouterr().out
    (tmp_path / "z.json").write_text("PRIVATE")
    assert review([*args, "--revision", "a" * 64, "b" * 64]) == 1
    output = capsys.readouterr()
    assert not output.out and "PRIVATE" not in output.err

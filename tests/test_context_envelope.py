"""The public JSON of `atrium context` keeps every field a consumer reads."""

import json

import pytest
from context_corpus import corpus as corpus  # noqa: PLC0414 -- explicit pytest fixture export

from atrium.cli import main
from atrium.context.sanitize_context_response import sanitize_context_response

_ENVELOPE = {
    "schemaVersion", "query", "scope", "route", "evidence", "retired", "steps", "freshness",
    "configuration", "index_status", "degraded", "warnings", "requires_live_verification",
    "limit", "max_chars", "text_chars", "deduplicated", "truncated", "request_id", "served_by",
    "elapsed_ms",
}  # fmt: skip
_ITEM = {
    "record_id", "text", "score", "lane", "conversation_id", "source_sha256", "authored_at",
    "provider", "role", "trust", "note_path", "date_status", "revision_kind", "truncated",
    "excerpt_basis", "excerpt_start", "excerpt_end", "excerpt_focus", "via", "parent_record_id",
}  # fmt: skip


def test_the_cli_envelope_keeps_its_key_set(corpus, monkeypatch, capsys):
    _, project, state, index = corpus
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    monkeypatch.setattr("atrium.context.run_context_cli.CrossEncoder", lambda: None)
    argv = ["--index", str(index), "context", "Server-a mail routing", "--project", str(project)]
    assert main([*argv, "--lane", "words", "--json"]) == 0
    answer = json.loads(capsys.readouterr().out)
    assert set(answer) == _ENVELOPE
    assert {item["role"] for item in answer["evidence"]} == {"note", "assistant"}
    assert all(set(item) == _ITEM for item in answer["evidence"])


def test_a_folder_outside_a_repository_is_refused_in_the_words_the_hook_reads(
    corpus, tmp_path, monkeypatch, capsys
):
    _, _, state, index = corpus
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    argv = ["--index", str(index), "context", "Server-a", "--project", str(tmp_path)]
    with pytest.raises(SystemExit) as refusal:
        main([*argv, "--lane", "words"])
    assert refusal.value.code == 2
    assert "names no project" in capsys.readouterr().err


def test_an_old_truncated_excerpt_is_withheld_not_rebuilt():
    old = {"evidence": [{"text": "half a line", "truncated": True, "excerpt_focus": 2}]}
    answer = sanitize_context_response({**old, "warnings": [], "degraded": False})
    (item,) = answer["evidence"]
    assert item["text"] == "[REDACTED:unverified-excerpt]"[: len("half a line")]
    assert "excerpt_focus" not in item
    assert (item["excerpt_start"], item["excerpt_end"]) == (None, None)
    assert answer["warnings"] == ["legacy_excerpt_withheld"]
    assert answer["degraded"] is True

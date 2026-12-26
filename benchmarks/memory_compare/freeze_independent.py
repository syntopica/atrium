"""Freeze an independently authored, unlabeled question set before retrieval."""

import hashlib
import json
from pathlib import Path

from atrium.gaps.normalized_question import normalized_question
from atrium.session.redact_sensitive_text import redact_sensitive_text


def freeze_independent(source: Path, evaluations: Path, directory: Path) -> list[dict]:
    """Reject labels, duplicates and questions already used in either historical split."""
    payload = json.loads(source.read_text())
    if not isinstance(payload, dict) or set(payload) != {"independent", "questions"}:
        raise ValueError("expected an independence declaration and questions only")
    texts = payload["questions"]
    if payload["independent"] is not True or not isinstance(texts, list) or not texts:
        raise ValueError("independence must be confirmed for a nonempty question set")
    known = set()
    hashes = {}
    for split in ("acceptance-2026-10-11", "holdout-2026-10-15"):
        old = (evaluations / split / "labeled.jsonl").read_bytes()
        hashes[split] = hashlib.sha256(old).hexdigest()
        if not old.strip():
            raise ValueError("empty historical split")
        known.update(normalized_question(json.loads(line)["question"]) for line in old.splitlines())
    questions = []
    for index, text in enumerate(texts):
        if not isinstance(text, str) or not text.strip() or redact_sensitive_text(text) != text:
            raise ValueError("expected nonempty redacted question strings without labels")
        key = normalized_question(text)
        if key in known:
            raise ValueError("question duplicates an earlier question or a historical split")
        known.add(key)
        questions.append({"id": str(index), "question": text, "split": "blind", "strata": []})
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    frozen = json.dumps(questions, ensure_ascii=False).encode()
    hashes["blind"] = hashlib.sha256(frozen).hexdigest()
    with (directory / "questions.json").open("xb") as handle:
        handle.write(frozen)
    with (directory / "question_hashes.json").open("x") as handle:
        json.dump(hashes, handle)
    return questions

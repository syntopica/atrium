"""Generate an unlinkable review sheet and a separate private scoring key."""

import hashlib
import json
import secrets
from collections import defaultdict
from pathlib import Path

from benchmarks.memory_compare.blind_inputs import blind_inputs
from benchmarks.memory_compare.source_identity import source_identity


def blind_pool(directory: Path) -> int:
    """Pool all top-eight passages by source and shuffle away retrieval order."""
    questions, calls, documents = blind_inputs(directory)
    wanted = {rid for row in calls for rid in row["record_ids"][:8]}
    texts = {key: pair[1] for row in calls for key, pair in row.get("excerpts", {}).items()}
    with (directory / "corpus.jsonl").open() as handle:
        for line in handle:
            record = json.loads(line)
            if record["record_id"] in wanted:
                texts[record["record_id"]] = record["text"]
    grouped = defaultdict(dict)
    for row in calls:
        for rid in row["record_ids"][:8]:
            source = source_identity(documents[rid])
            grouped[row["id"]].setdefault(source, {}).setdefault(texts[rid], set()).add(rid)
    random = secrets.SystemRandom()
    tickets = {}
    review = []
    for qid, question in questions.items():
        sources = []
        for passages in grouped[qid].values():
            items = []
            for text, ids in passages.items():
                ticket = secrets.token_hex(16)
                tickets[ticket] = [qid, sorted(ids)]
                items.append({"ticket": ticket, "text": text, "answer_bearing": None})
            random.shuffle(items)
            sources.append(items)
        random.shuffle(sources)
        review.append({"question": question, "sources": sources})
    random.shuffle(review)
    packet = json.dumps(review, ensure_ascii=False, indent=2).encode()
    key = {
        "tickets": tickets,
        "sheet_sha256": hashlib.sha256(packet).hexdigest(),
        "run_sha256": hashlib.sha256((directory / "manifest.json").read_bytes()).hexdigest(),
    }
    with (directory / "crosswalk.json").open("x") as handle:
        json.dump(key, handle)
    with (directory / "review.json").open("xb") as handle:
        handle.write(packet)
    return len(tickets)

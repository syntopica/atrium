"""Score independently judged passages and source identities separately."""

import json
from collections import defaultdict
from pathlib import Path

from benchmarks.memory_compare.blind_inputs import blind_inputs
from benchmarks.memory_compare.judged_passages import judged_passages
from benchmarks.memory_compare.paired_differences import paired_differences
from benchmarks.memory_compare.score_controls import score_controls
from benchmarks.memory_compare.source_identity import source_identity
from benchmarks.memory_compare.summarize import summarize


def score_blind(directory: Path, judgments: Path, *, verify: bool = False) -> dict:
    """Credit only judged hits at the passage level and retain errors as misses."""
    questions, calls, documents = blind_inputs(directory)
    good = judged_passages(directory, judgments)
    passages = defaultdict(list)
    sources = defaultdict(list)
    for row in calls:
        valid = good.get(row["id"], set())
        allowed = {source_identity(documents[rid]) for rid in valid}
        ids = row["record_ids"][:8]
        distinct = dict.fromkeys(source_identity(documents[rid]) for rid in ids)
        passage_rank = next((i for i, rid in enumerate(ids, 1) if rid in valid), None)
        source_rank = next((i for i, source in enumerate(distinct, 1) if source in allowed), None)
        passages[row["backend"]].append({**row, "answerable": bool(valid), "rank": passage_rank})
        sources[row["backend"]].append({**row, "answerable": bool(valid), "rank": source_rank})
    result = {
        "questions": len(questions),
        "pooled_answerable": len(good),
        "passage": {name: summarize(rows) for name, rows in passages.items()},
        "source": {name: summarize(rows) for name, rows in sources.items()},
        "paired_passage": paired_differences(passages),
        "paired_source": paired_differences(sources),
    }
    if "excerpts" in calls[0]:
        result["controls"], result["paired_positive"] = score_controls(
            directory, len(questions), passages, good
        )
    target = directory / "blind_summary.json"
    if verify:
        if result != json.loads(target.read_text()):
            raise ValueError("published metrics differ from the blind re-score")
    else:
        with target.open("x") as handle:
            json.dump(result, handle, indent=2)
    return result

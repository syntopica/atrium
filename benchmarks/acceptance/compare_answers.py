"""Compute source recall differences and nearest-rank server latency."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from math import ceil

from benchmarks.acceptance.answered import answered


def compare_answers(rows: list[dict], local: Callable, remote: Callable, parallel: int) -> dict:
    """Validate the local reference before timing one or two hosted calls at once."""
    counts = {
        "questions": len(rows),
        "service": 0,
        "in_process": 0,
        "local": 0,
        "server": 0,
        "lost": 0,
        "gained": 0,
        "degraded": 0,
        "truncated": 0,
        "errors": 0,
    }
    local_hits = []
    targets = []
    for row in rows:
        question = row["question"]
        if (
            not isinstance(question, str)
            or not question.strip()
            or not isinstance(row.get("also_answers", []), list)
        ):
            raise ValueError
        good = [row["answer_conversation_id"], *row.get("also_answers", [])]
        if not all(isinstance(item, str) and item for item in good):
            raise ValueError
        targets.append(good)
        origin, response = local(question)
        routes = response["route"]
        if (
            response.get("degraded")
            or response["index_status"] != "ready"
            or all(
                routes.get(name, "words") == "words" for name in ("history_lane", "curated_lane")
            )
            or not any(
                step.get("pass") == "rerank" and step["applied"] and step["scored"]
                for step in response["steps"]
            )
        ):
            raise ValueError
        counts[origin] += 1
        local_hits.append(any(answered(response["evidence"], target) for target in good))
    questions = [row["question"] for row in rows]
    remote(questions[0])
    times = []
    with ThreadPoolExecutor(max_workers=parallel) as pool:
        for local_hit, good, (elapsed, response) in zip(
            local_hits, targets, pool.map(remote, questions), strict=True
        ):
            times.append(elapsed)
            hit = any(answered(response["evidence"], target) for target in good)
            counts["local"] += local_hit
            counts["server"] += hit
            counts["lost"] += local_hit and not hit
            counts["gained"] += hit and not local_hit
            counts["errors"] += bool(response.get("error"))
            for key in ("degraded", "truncated"):
                counts[key] += bool(response.get(key))
    times.sort()
    return {**counts, **{f"p{p}_seconds": times[ceil(len(times) * p / 100) - 1] for p in (50, 95)}}

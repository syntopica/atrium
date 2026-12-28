"""Score candidates one at a time until the reranker's deadline passes."""

import math
import time
from typing import TYPE_CHECKING, Any

from atrium.retrieve.hit import Hit

if TYPE_CHECKING:
    from atrium.context.context_reranker import ContextReranker


def score_until_deadline(
    reranker: "ContextReranker",
    query: str,
    hits: list[Hit],
    deadline: float,
    *,
    step: dict[str, Any] | None = None,
) -> dict[str, float]:
    """Return the logit of every hit scored before the deadline, by record id.

    Stops at the first timeout or failure and keeps what was scored: under load
    the whole rerank never fits, and discarding the finished head left the
    fused order, acceptance MRR 0.090 against 0.245 for the first 16 scored
    (2026-11-06, ``partial-rerank-2026-11-06``).
    """
    # The model sees only the query and exact text. Assign successful scores
    # to every matching source, even beyond an interrupted pair.
    by_text: dict[str, float] = {}
    reason = "complete" if hits else "empty"
    for hit in hits:
        if hit.text in by_text:
            continue
        if time.monotonic() >= deadline:
            reason = "deadline"
            break
        try:
            answer = reranker.score(query, [hit.text], deadline)
        except TimeoutError:
            reason = "deadline"
            break
        except (RuntimeError, OSError, ValueError):
            reason = "model_error"
            break
        if (
            not isinstance(answer, list)
            or len(answer) != 1
            or type(answer[0]) not in (int, float)
            or not math.isfinite(answer[0])
        ):
            reason = "invalid_score"
            break
        by_text[hit.text] = answer[0]
    scores = {hit.record_id: by_text[hit.text] for hit in hits if hit.text in by_text}
    if step is not None:
        step.update(stop_reason=reason, reused=len(scores) - len(by_text))
    return scores

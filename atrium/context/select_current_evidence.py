"""Select evidence using the current retirement and supersession records."""

import sqlite3
from typing import TYPE_CHECKING, Any

from atrium.context.annotate_retired import annotate_retired
from atrium.context.annotate_superseded import annotate_superseded
from atrium.context.context_deadline_error import ContextDeadlineError
from atrium.context.context_policy import ContextPolicy
from atrium.context.current_first import current_first
from atrium.context.current_passage import current_passage
from atrium.context.read_retirements import read_retirements
from atrium.context.retired_mentions import retired_mentions
from atrium.context.select_evidence import select_evidence as select
from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.forgotten_by_term import forgotten_by_term
from atrium.forget.rank_retired import rank_retired
from atrium.retrieve.hit import Hit

if TYPE_CHECKING:
    from atrium.context.retirement_cache import RetirementCache


def select_current_evidence(  # noqa: PLR0913 -- link budget is independent of request size
    connection: sqlite3.Connection,
    response: dict[str, Any],
    candidates: list[tuple[Hit, str, str | None]],
    retirement_cache: "RetirementCache | None",
    deadline: float | None,
    *,
    policy: ContextPolicy,
) -> None:
    """Use one retirement snapshot for candidate ordering and annotations."""
    query = response["query"]
    retirements = (
        retirement_cache.read(connection)
        if retirement_cache is not None
        else read_retirements(connection)
    )
    ContextDeadlineError.check(deadline)
    mentions = retired_mentions(candidates, retirements)
    passages = {}
    for hit, _, _ in candidates if rank_retired(forget_ledger_file()) else ():
        if hit.record_id in mentions and (
            span := current_passage(hit, query, mentions[hit.record_id])
        ):
            passages[hit.record_id] = span
            del mentions[hit.record_id]
    ordered, excluded = current_first(connection, candidates, mentions, query)
    select(
        ordered,
        response,
        connection,
        policy=policy,
        passages=passages,
        reservation_exclusions=excluded if policy.reserve_history or policy.history_chars else None,
    )
    annotate_superseded(connection, response)
    annotate_retired(
        response, mentions, retirements, lambda: forgotten_by_term(forget_ledger_file())
    )

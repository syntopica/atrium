"""Experimental sharing of a single model worker across queued context calls."""

from atrium.context.finish_margin_s import FINISH_MARGIN_S


def queue_budget(start: float, deadline: float, waiting: tuple[float, ...]) -> float:
    """Cap this turn by the equal share available through each waiting client.

    Use absolute monotonic times. Keep the first scoring start fixed on every
    update. The caller supplies its already capped deadline and the remaining
    clients' unadjusted deadlines in FIFO order, excluding withdrawn tickets.
    """
    for position, expires in enumerate(waiting, start=2):
        available = max(0.0, expires - FINISH_MARGIN_S - start)
        deadline = min(deadline, start + available / position)
    return deadline

"""The registry records this computer's index serves."""

from collections.abc import Callable, Mapping
from functools import partial
from pathlib import Path
from typing import Any

from atrium.review.choose_reviewed_records import choose_reviewed_records
from atrium.synthesize.active_recipe_priority import active_recipe_priority
from atrium.synthesize.choose_served_records import choose_served_records
from atrium.synthesize.read_records import read_records


def read_chosen_records(
    registry: Path,
    reviews: Mapping[str, str],
    eligible: Callable[[dict[str, Any]], bool] | None = None,
) -> dict[str, dict[str, Any]]:
    """Return one record per episode by recipe priority, under the decisions of ``reviews``.

    ``eligible`` filters before the choice, so a record that cannot be served
    never hides one that can.
    """
    choose = partial(choose_served_records, priority=active_recipe_priority(registry))
    return choose_reviewed_records(filter(eligible, read_records(registry)), reviews, choose)

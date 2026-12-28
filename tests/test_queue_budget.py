"""Offline deadlines for a single FIFO model worker."""

import pytest

from benchmarks.memory_compare.queue_budget import queue_budget


class TestQueueBudget:
    @pytest.mark.parametrize(
        ("waiting", "expected"),
        [
            ((), 13.0),
            ((30.0,), 13.0),
            ((15.5,), 12.5),
            ((15.0, 15.0), 11.5),
            ((30.0, 15.0), 11.5),
            ((12.5, 30.0), 11.0),
            ((10.25,), 10.0),
        ],
    )
    def test_limit_by_every_fifo_prefix(self, waiting: tuple[float, ...], expected: float) -> None:
        assert queue_budget(10.0, 13.0, waiting) == expected

    def test_expired_request_stays_expired(self) -> None:
        assert queue_budget(10.0, 9.0, (15.0,)) == 9.0

    def test_late_arrival_does_not_restart_the_clock(self) -> None:
        assert queue_budget(10.0, 18.0, (16.5,)) == 13.0

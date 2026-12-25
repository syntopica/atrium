"""One background thread that does a job each time it is asked."""

import logging
import threading
from collections.abc import Callable


class BackgroundRuns:
    """Run ``job`` once more after every ``kick``; kicks during a run count as one."""

    def __init__(self, job: Callable[[], None]) -> None:
        """Start the thread; it dies with the process, so ``job`` must survive that."""
        self.job = job
        self.wanted = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def kick(self) -> None:
        """Ask for a run without waiting for it."""
        self.wanted.set()

    def _run(self) -> None:
        while True:
            self.wanted.wait()
            self.wanted.clear()
            try:
                self.job()
            except Exception as error:
                # The error text can quote a record, so only its kind is logged.
                logging.getLogger(__name__).error(
                    "background work failed: %s", type(error).__name__
                )

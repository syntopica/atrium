"""Run the public constructed controls without calling a model."""

import json

from benchmarks.capabilities.causal_trial import causal_trial
from benchmarks.capabilities.event_trial import event_trial
from benchmarks.capabilities.mistake_trial import mistake_trial
from benchmarks.capabilities.preference_trial import preference_trial
from benchmarks.capabilities.procedure_trial import procedure_trial


def controls() -> dict[str, object]:
    """Separate synthetic expectations from held-out performance."""
    return {
        "procedure": procedure_trial(),
        "preference": preference_trial(),
        "events": event_trial(),
        "mistakes": mistake_trial(),
        "causal": causal_trial(),
    }


if __name__ == "__main__":
    print(json.dumps(controls(), sort_keys=True, indent=2))

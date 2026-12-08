"""The Claude Max OAuth lane."""

from atrium.synthesis_pass.producer_lane import ProducerLane
from atrium.synthesize.max_lane_model import max_lane_model
from atrium.synthesize.max_lane_run_call import max_lane_run_call


def max_producer_lane() -> ProducerLane:
    """Each call shells out to max-lane-run, which owns the tokens."""
    return ProducerLane(max_lane_run_call, max_lane_model())

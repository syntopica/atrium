"""Frozen offline arms. Never change these settings within a judging round."""

from atrium.context.context_policy import ContextPolicy

TRIAL_POLICIES = {
    "atrium_reranked": ContextPolicy(),
    "reservation": ContextPolicy(reserve_history=True),
    "diversity": ContextPolicy(diverse_links=True),
    "abstention": ContextPolicy(minimum_peak=0.0),
    "budget": ContextPolicy(link_chars=400),
    "combined": ContextPolicy(diverse_links=True, minimum_peak=0.0, link_chars=400),
}

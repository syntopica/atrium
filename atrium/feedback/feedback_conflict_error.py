"""Signal an attempted revision of a published judgment."""


class FeedbackConflictError(ValueError):
    """This request and target already have a different judgment."""

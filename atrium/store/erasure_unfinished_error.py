"""The index still holds what an erasure removed."""


class ErasureUnfinishedError(RuntimeError):
    """Raised instead of serving an index that holds an erased conversation."""

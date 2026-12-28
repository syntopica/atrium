"""The stored build versions do not admit this reader."""


class IncompatibleIndexError(RuntimeError):
    """Raised when an index has missing or incompatible build metadata."""

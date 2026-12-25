"""A hosted memory the server refuses, with a reason its caller may read."""


class HostedRefusalError(ValueError):
    """Raised with a one-line reason that quotes nothing of the memory."""

"""What a computer sent cannot be used; anything else that fails is the server's."""


class InvalidRequestError(ValueError):
    """The request is at fault, so the answer is 400 and not 500."""

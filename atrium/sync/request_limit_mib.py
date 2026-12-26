"""The shared client and server upload limits."""


def request_limit_mib(method: str, path: str) -> int:
    """Only whole decision files need the larger allowance."""
    if method == "PUT" and path in {
        "/sync/files/excluded",
        "/sync/files/forget",
        "/sync/files/review",
        "/sync/files/recipes",
    }:
        return 32
    return 4

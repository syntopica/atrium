"""The Authorization header carrying a key."""


def bearer_header(key):
    return {"Authorization": f"Bearer {key}"}

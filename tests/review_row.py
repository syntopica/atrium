"""Local review integration fixture."""


def review_row(project):
    return {
        "project": str(project),
        "observed": "2020-01-01T00:00:00Z",
        "effective": "2020-01-01T00:00:00Z",
        "expires": None,
        "withdrawn": None,
        "reviewed": True,
        "choice": {"record_id": "history", "revision": "a" * 64, "start": 0, "end": 8},
    }

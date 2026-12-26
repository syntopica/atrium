"""Where a server folder keeps its index."""


def served_index_path(data):
    return data / "index.sqlite3"

"""State folder, index and archive paths of one test."""


def revision_paths(tmp_path, monkeypatch):
    state = tmp_path / "state"
    monkeypatch.setenv("ATRIUM_STATE", str(state))
    return state, state / "index.sqlite3", tmp_path / "archive.jsonl"

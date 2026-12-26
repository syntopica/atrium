"""A machine pointer cannot displace a deliberate project or environment choice."""

from atrium.state.state_directory import state_directory


def test_precedence_in_a_synthetic_home(tmp_path):
    pointer = tmp_path / ".config/atrium/instance"
    pointer.parent.mkdir(parents=True)
    pointer.write_text("~/machine")
    for name in ("machine", "local", "explicit"):
        instance = tmp_path / name
        instance.mkdir()
        (instance / "syntopica.config.json").write_text("{}")
    (tmp_path / ".git").mkdir()
    assert state_directory({}, tmp_path, tmp_path) == tmp_path / "machine/atrium"
    cwd = tmp_path / "local"
    assert state_directory({}, cwd, tmp_path) == cwd / "atrium"
    env = {"SYNTOPICA_DATA": str(tmp_path / "explicit")}
    assert state_directory(env, cwd, tmp_path) == tmp_path / "explicit/atrium"
    env["ATRIUM_STATE"] = str(tmp_path / "state")
    assert state_directory(env, cwd, tmp_path) == tmp_path / "state"

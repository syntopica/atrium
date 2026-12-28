"""Doctor checks the environment-free default even when the caller has an override."""

from atrium.doctor.instance_resolution import instance_resolution


def test_doctor_checks_the_machine_default_independently(isolated_home, monkeypatch):
    pointer = isolated_home / ".config/atrium/instance"
    pointer.parent.mkdir(parents=True)
    data = isolated_home / "data"
    data.mkdir()
    (data / "syntopica.config.json").write_text("{}")
    monkeypatch.setenv("SYNTOPICA_DATA", str(data))
    assert instance_resolution().code == "instance_unresolved"
    # A fresh machine: nothing was set up wrongly, and no other memory answers.
    assert instance_resolution().severity == "warn"
    legacy = isolated_home / ".atrium/index.sqlite3"
    legacy.parent.mkdir()
    legacy.touch()
    assert instance_resolution().severity == "broken"
    legacy.unlink()
    pointer.write_text("/nowhere")
    assert instance_resolution().severity == "broken"
    pointer.write_text(str(data))
    assert instance_resolution().code == "instance_resolved"
    monkeypatch.setenv("SYNTOPICA_DATA", str(isolated_home / "other"))
    assert instance_resolution().code == "instance_differs"
    assert instance_resolution().severity == "ok"
    legacy.touch()
    assert instance_resolution().code == "legacy_state_present"
    assert instance_resolution().severity == "warn"

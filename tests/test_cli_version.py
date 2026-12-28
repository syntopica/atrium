"""``atrium --version`` answers without a subcommand."""

from importlib.metadata import version

import pytest

from atrium.cli import main


def test_version_is_printed(capsys):
    with pytest.raises(SystemExit) as exit_:
        main(["--version"])

    assert exit_.value.code == 0
    assert capsys.readouterr().out == f"atrium {version('atrium')}\n"

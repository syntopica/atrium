"""The command list must not promise a lane that ``synthesize`` does not default to."""

import pytest

from atrium.cli import main


def test_the_command_list_names_the_default_producer(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])

    listed = " ".join(capsys.readouterr().out.split())
    assert "Synthesize archive episodes into the registry (agy by default)" in listed

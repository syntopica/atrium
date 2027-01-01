"""Local review integration fixture."""

import json

from atrium.cli import main


def local_read(index, capsys, *args, code=0):
    assert main(["--index", str(index), *args]) == code
    return json.loads(capsys.readouterr().out)

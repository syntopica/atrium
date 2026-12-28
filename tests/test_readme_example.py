"""The README's published example runs and prints what the page shows."""

import os
import re
import subprocess
import sys
from pathlib import Path


def test_the_readme_example_prints_the_documented_matches():
    repository = Path(__file__).parents[1]
    section = (
        (repository / "README.md").read_text(encoding="utf-8").split("## Find a past decision")
    )
    blocks = re.findall(r"^```(sh|text)\n(.*?)^```", section[1], re.MULTILINE | re.DOTALL)
    (command_kind, command), (output_kind, output) = blocks[:2]
    assert (command_kind, output_kind) == ("sh", "text")
    scripts = str(Path(sys.executable).parent)

    printed = subprocess.run(
        ["sh", "-c", command],
        cwd=repository,
        env={**os.environ, "PATH": f"{scripts}{os.pathsep}{os.environ['PATH']}"},
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    ).stdout

    assert output.rstrip() in printed

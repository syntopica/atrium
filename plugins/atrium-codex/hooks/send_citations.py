"""Send only bounded opaque references to the optional local recorder."""

import json
import os
import subprocess

from citation_references import citation_references


def send_citations(candidates: dict, answer: str) -> None:
    """Run the recorder with only the environment it needs."""
    references = citation_references(candidates, answer)
    if references:
        keys = (
            "PATH",
            "HOME",
            "ATRIUM_STATE",
            "SYNTOPICA_DATA",
            "ATRIUM_FEEDBACK_DIR",
            "ATRIUM_OBSERVE_CITATIONS",
        )
        subprocess.run(
            ["atrium-cited"],
            input=json.dumps(references).encode(),
            env={key: os.environ[key] for key in keys if key in os.environ},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2,
            check=False,
        )

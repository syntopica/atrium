"""Run the SQL gate against an isolated, empty index without touching local state."""

import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from atrium.store.open_store import open_store


def schema_gate() -> int:
    """Stage only the query tree, its configuration and its baseline."""
    root = Path(__file__).resolve().parents[1]
    with TemporaryDirectory(prefix="atrium-schema-") as directory:
        project = Path(directory)
        for name in ("codeality-db.json", ".codeality-db-baseline.json"):
            shutil.copyfile(root / name, project / name)
        shutil.copytree(root / "atrium/sql", project / "atrium/sql")
        open_store(project / ".atrium-index.sqlite3").close()
        return subprocess.run(
            ["pnpm", "dlx", "@syntopica/db-quality@0.6.0", "gate"],
            cwd=project,
            check=False,
        ).returncode


if __name__ == "__main__":
    raise SystemExit(schema_gate())

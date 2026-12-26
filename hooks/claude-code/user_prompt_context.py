"""Run the shared prompt hook through its legacy entry point."""

import runpy
import sys
from pathlib import Path

hooks = Path(__file__).resolve().parents[2] / "plugins/atrium-codex/hooks"
sys.path.insert(0, str(hooks))
runpy.run_path(str(hooks / "user_prompt_context.py"), run_name="__main__")

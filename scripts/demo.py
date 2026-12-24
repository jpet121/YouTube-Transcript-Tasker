"""Run the bundled offline example from the repository root."""
from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parents[1] / ".tasker/scripts/demo.py"), run_name="__main__")

"""Main nonlinear run of the final building, M0 to M6: queue, members, bars, results, checks and dampers in one form.

Workflow ID: main_nltha_run
Double-click ``46 MAIN NLTHA RUN.cmd``, or start it here: python 46_MAIN_NLTHA_RUN.py
``--list`` prints the saved runs without a window. Opening or closing the form never stops an earthquake run.
[REF docs/programs/MAIN_NLTHA_RUN.md]
"""
import sys
from pathlib import Path


def main(argv=None):
    """Run Module 46. [REF docs/source/46_MAIN_NLTHA_RUN.py.md]"""
    from components.ui import trial_runs

    words = list(sys.argv[1:] if argv is None else argv)
    if not words or words[0].startswith("-"):
        places = Path(__file__).resolve().parents[1] / "outputs", Path.home() / "Documents/ChatGPT/Opensees/outputs"
        found = next((p for p in places if (p / trial_runs.QUEUE).is_dir()), None)
        if found is None:
            raise SystemExit("The folder of the saved runs was not found. Give it as the first word after the program name.")
        words.insert(0, str(found))
    if "--list" in words:
        words.remove("--list")
    else:
        words += ["--gui", "--replace"]
    return trial_runs.main(words)


if __name__ == "__main__":
    sys.exit(main())

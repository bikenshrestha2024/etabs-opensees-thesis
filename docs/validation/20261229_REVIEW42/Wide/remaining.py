"""Finite sequence of isolated L5 prerequisites. No change to dispatchers or NLTHA."""
import argparse
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
LAYOUTS = ("M6", "M0", "M2", "M4", "M1", "M3")

def sequence(start=False):
    import msvcrt
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    def run(tool, *args):
        command = [sys.executable, "-u", "-B", "-X", "utf8", str(HERE / tool), layout, *args]
        print(tool, layout, *args, flush=True)
        subprocess.run(command, check=True)
    with (HERE / "Sequence.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        for layout in LAYOUTS:
            dest = HERE.parent / "L5" / layout / "Elastic"
            for phase in ("baseline", "header"):
                receipt = dest / (phase + "Receipt.json")
                if receipt.is_file():
                    continue
                if not start:
                    print(layout, phase, "pending")
                    break
                if (dest / (phase + "Resources.json")).exists():
                    raise SystemExit("Inspect existing reservation before " + str(receipt))
                run("l5_gate.py", "--launch", phase, "--wait-minutes", "180")
                assert receipt.is_file()
            else:
                run("l5_gate.py")
                run("other_sections.py", *(["--prepare"] if start else []))

if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable checks")
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--start", action="store_true")
    sequence(parser.parse_args().start)

"""One low-priority read-only eigenvector audit at a time in the trusted study."""

import json, sys, subprocess, time, psutil
from pathlib import Path
from datetime import datetime

H = Path(__file__).resolve().parent


def run():
    import msvcrt

    (H / "Mode_Review").mkdir(exist_ok=True)
    lock = (H / "Mode_Review/Review.lock").open("a+b")
    lock.seek(0)
    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    for k in ["M0", "M4", "M6", "M2", "M1", "M3", "M5"]:
        target = H / "Mode_Review" / k
        if target.exists():
            continue
        while True:
            path = H / "Live.json"
            state = json.loads(path.read_bytes())
            ram = psutil.virtual_memory().available / 2**30
            if time.time() - path.stat().st_mtime > 150 and not state["finished"]:
                print("Stale manager, audit stopped", flush=True)
                return
            if (
                ram >= 1.5
                and state["resources"]["ram"] >= 1.5
                and state["resources"]["commit"] >= 4.1
                and not any(r["status"].startswith("CQC · 96") for r in state["rows"])
                and (ram < 2.55 or ram > 4.8)
                and state["resources"]["workers"] == 0
            ):
                break
            time.sleep(25)
        print(datetime.now(), k, ram, flush=True)
        with (H / "Mode_Review" / (k + ".log")).open("xb") as log:
            p = subprocess.run(
                [sys.executable, "-u", str(H / "y_shapes.py"), k],
                cwd=H,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        print(datetime.now(), k, p.returncode, flush=True)
        if p.returncode:
            return
        time.sleep(30)


if __name__ == "__main__":
    run()

"""One low-priority process per layout, serial. Preserve incomplete attempts."""

import sys, subprocess, psutil, json, time, msvcrt, os, shutil
from pathlib import Path
from datetime import datetime

HOME = Path(__file__).resolve().parent


def record(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    for i in range(8):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            time.sleep(0.25)
    tmp.replace(path)


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def run():
    with (HOME / "Mass.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        state = {}

        def send():
            record(
                HOME / "Mass.json", dict(observed=now(), pid=os.getpid(), layouts=state)
            )

        for j in range(7):
            layout = "M" + str(j)
            dest = HOME / "Layouts" / layout / "07_NONLINEAR_TIME_HISTORY/Kobe_1m"
            for n in (96, 144, 200):
                folder = dest / f"Mass_{n}"
                receipt = folder / "Participation.json"
                if not receipt.exists():
                    if folder.exists():
                        state[layout] = dict(stage="Interrupted audit, review", modes=n)
                        send()
                        break
                    reserve = 2.55 if n == 96 else 3.2
                    while (
                        psutil.virtual_memory().available < reserve * 2**30
                        or shutil.disk_usage(HOME).free < 8 * 2**30
                    ):
                        state[layout] = dict(
                            stage="Waiting for memory or disk", modes=n
                        )
                        send()
                        time.sleep(10)
                    with (HOME / f"{layout}_Mass_{n}.log").open("ab") as log:
                        p = subprocess.Popen(
                            [sys.executable, "-u", "participation.py", layout, str(n)],
                            cwd=HOME,
                            creationflags=subprocess.CREATE_NO_WINDOW
                            | subprocess.BELOW_NORMAL_PRIORITY_CLASS,
                            stdout=log,
                            stderr=subprocess.STDOUT,
                        )
                        state[layout] = dict(
                            stage="Computing modes", modes=n, pid=p.pid
                        )
                        while p.poll() is None:
                            send()
                            time.sleep(4)
                        if p.returncode or not receipt.exists():
                            state[layout] = dict(
                                stage="Mass audit error", modes=n, exit=p.returncode
                            )
                            send()
                            break
                result = json.loads(receipt.read_bytes())
                assert result["layout"] == layout and result["nmodes"] == n
                state[layout] = dict(
                    stage="Passed 90%" if result["pass_90"] else "Below 90%",
                    modes=n,
                    result=result,
                )
                send()
                if result["pass_90"] or not result["frequencies_below_33"]:
                    break
        print("Finished", now())


if __name__ == "__main__":
    run()

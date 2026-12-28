"""Expose Studio's shared queue reader to the study scripts and command line."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))
from components.ui.queue_pace import key, merged, summary as _summary

HERE = Path(__file__).resolve().parent


def summary(queue):
    return _summary(queue, HERE)


if __name__=='__main__':
    report=summary(HERE.parent/'Cases'/'Nonlinear_Queue')
    print(json.dumps(report,indent=2))
    if '--snapshot' in sys.argv:
        (HERE/'Pace.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')

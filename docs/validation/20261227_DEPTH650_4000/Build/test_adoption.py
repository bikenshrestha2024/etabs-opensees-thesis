"""Exercise the scheduler with completed and active fake jobs. No real process starts."""
from pathlib import Path
import json
from unittest.mock import patch
import tempfile
import sys
sys.path.insert(0, str(Path(__file__).parent))
import scale_queue as scale
import quick_gui as q

class Fake:
    pid = 100
    def __init__(self, polls):
        self.polls = polls
    def is_running(self):
        self.polls -= 1
        return self.polls >= 0

def test_adoption():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        saved = root / "Completed.json"
        proc = scale.Existing(Fake(1), root)
        assert proc.poll() is None
        assert proc.poll() == 1
        saved.write_text('{}')
        assert scale.Existing(Fake(0), root).poll() == 0
        (root / "Failed.json").write_text('{}')
        assert scale.Existing(Fake(0), root).poll() == 1

def test_dispatch():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "Completed.json").write_text('{}')
        plan = q.runner.make_plan(event="Loma Prieta", orientation="XY", level="NONLINEAR_RC",
            limit_state="ULS", peak_window=True, reinforcement="DESIGNED", tolerance=1.e-7, dt_s=.0025)
        def item(i):
            return dict(name='M'+str(i),model_sha256=str(i)*64,plan=plan,root=root)
        live = [dict(item(i),process=scale.Existing(Fake(2),root),log=root/str(i)) for i in range(2)]
        queue = scale.Dispatch()
        queue.active = live
        queue.started = 2
        queue.add([item(2)],3)
        made = []
        def create(job):
            made.append(job['name'])
            queue.started += 1
            queue.active.append(dict(job,process=scale.Existing(Fake(1),root),log=root/'new'))
        with patch.object(scale, 'LIMIT', root / 'Parallel.json'), patch.object(queue,'_start',create), patch.object(queue,'_room',return_value=True):
            final,_ = q.gui._drive_queue(root,queue,3,0,adopted=True)
        assert made == ['M2'] and final == 'FINISHED'
        rows = json.loads((root/'Status.json').read_text())['jobs']
        assert sorted((r['layout'],r['status']) for r in rows)==[('M0','DONE'),('M1','DONE'),('M2','DONE')]

if __name__=='__main__':
    test_adoption()
    test_dispatch()
    print("Worker tracking and no duplicate starts verified")
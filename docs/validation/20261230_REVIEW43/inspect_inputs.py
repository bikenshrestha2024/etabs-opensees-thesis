"""Serial input checks for the six other completed L5 packs. No analysis option."""
from pathlib import Path
import csv
import hashlib
import json
import os
import subprocess
import sys
import psutil

APP = Path.cwd()
STUDY = APP.parent / 'outputs/Study42'
HERE = STUDY/'Trials'
def read(path):
    return json.loads(path.read_bytes())
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    if not __debug__ or Path(__file__).resolve().parent.parent != STUDY.parent:
        raise RuntimeError("Use the project worktree and enabled assertions")
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    assert sha(HERE/'Matrix.json') == '067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea'
    jobs = [j for j in read(HERE/'Matrix.json') if j['layout'] != 'M5']
    assert len(jobs) == len({j['id'] for j in jobs}) == 114
    reports = []
    for job in jobs:
        name = job['id']
        if psutil.virtual_memory().available < 4.25 * 2**30 or psutil.disk_usage(str(HERE)).free < 18 * 2**30:
            raise SystemExit("Inputs deferred due to resource headroom")
        assert not any((base / flag).exists() for flag in ('Pause', 'PAUSE_STARTS', 'STOP')
                       for base in [HERE, STUDY/'Wide', STUDY/'Kocaeli', STUDY.parent/'Study40/Studio'])
        assert job['enable'] is False and job['study'] == 'L5R40'
        assert not (HERE/'Runs'/name).exists()
        pack = STUDY/'Wide/Packs'/job['layout']/'Evidence.json'
        assert read(pack)['model_sha256'] == job['model_sha256']
        dry = HERE/'OtherInspected'/name
        assert dry.resolve().parent == HERE/'OtherInspected'
        if not dry.exists():
            subprocess.run([sys.executable,'-B','-X','utf8',str(HERE/'other.py'),name], check=True)
        proof = dry/'Identity.json'
        item = read(proof)
        assert item['job'] == job and item['evidence'] == read(pack)
        assert item['script_sha256'] == sha(HERE/'other.py')
        assert item['recorder_sha256'] == sha(APP/'tools/preview50_wall/step_cuts.py')
        assert item['audit_sha256'] == sha(HERE/'audit_channels.py')
        assert item['cuts'] == 375 and item['actions_per_cut'] == 24
        assert item['binding']['inputs_sha256'] == sha(next(dry.glob('*/Inputs.json')))
        reports.append(dict(id=name,job_sha256=item['binding']['job_sha256'],model_sha256=job['model_sha256'],
                            inputs_sha256=item['binding']['inputs_sha256'],receipt_sha256=sha(proof),
                            CHS=item['braces'],replaced=len(item['omitted']),status='INSPECTED'))
    with Path(__file__).with_name('Inspections.csv').open('x',encoding='utf8',newline='') as fp:
        writer=csv.DictWriter(fp,fieldnames=list(reports[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(reports)
    print('Verified inputs for',len(reports),'diagnostic windows. No analysis started.')
if __name__ == '__main__':
    main()

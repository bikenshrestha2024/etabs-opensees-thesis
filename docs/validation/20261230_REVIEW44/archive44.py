"""One-time publication of the completed, separate M6 YX axial sensitivity only."""
from pathlib import Path
import json, sys, os, shutil, datetime, subprocess
import psutil
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
os.environ['MKL_THREADING_LAYER']='SEQUENTIAL'
if not __debug__:raise RuntimeError('Assertions required')
psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
here=Path(__file__).resolve().parent
base=here.parent/'Depth650_4000/Build'
assert here.name=='Study44' and here.parent.name=='outputs'
sys.path[:0]=[str(base),str(Path.cwd())]
import results_archive as ra
assert ra.BASE==base and ra.REPO=='bikenshrestha2024/etabs-opensees-thesis' and ra.TAG=='depth650-records-20261227'
assert subprocess.check_output(['git','remote','get-url','origin'],text=True).strip()==ra.REMOTE
def get(p):return json.loads(p.read_bytes())
src=here.parent/'Study21/Held/YX'
identity=get(src/'Identity.json')
run,=src.glob('M6_Loma-Prieta_YX_ULS_*')
case=get(run/'Completed.json')
assert not identity['preflight_only'] and identity['changed_parameters']==['beam_axial_stiffness_ratio']
assert case['status']=='NONLINEAR_RC_PROCESS_FINISHED' and case['beam_axial']==1.0
assert case['orientation']=='YX' and case['model_sha256']==identity['model_sha256']
assert ra.digest(run/'Nonlinear_RC_Config.json')==identity['trial']
name='trial_M6_P36_Loma-Prieta_YX_EA1_'+identity['trial'][:8]
report=here/'TrialArchive'
assert report.resolve()==report
report.mkdir(exist_ok=True)
package=report/(name+'.zip')
args=sys.argv[1:]
assert args in ([],['--publish'])
if not args:
    assert not package.exists() and shutil.disk_usage(here).free>19*2**30
    ra.package(run,package,name,'window','YX')
    for suffix in ('.docx','.xlsx'):
        source,=run.rglob('Run_Report'+suffix)
        ra.review_office(source)
        target=report/(name+'_Results'+suffix)
        assert not target.exists()
        shutil.copyfile(source,target)
        assert ra.digest(source)==ra.digest(target)
def check(asset,target=None):
    assert target is None
    url=asset['browser_download_url']
    assert url=='https://github.com/'+ra.REPO+'/releases/download/'+ra.TAG+'/'+asset['name']
    import hashlib
    h=hashlib.sha256()
    size=0
    with ra.requests.get(url,stream=True,timeout=(20,240)) as response:
        response.raise_for_status()
        for block in response.iter_content(1024*1024):
            h.update(block)
            size+=len(block)
    assert size==asset['size'] and 'sha256:'+h.hexdigest()==asset['digest']
    return h.hexdigest()
ra.readback=check
if args:
    import msvcrt
    lock=(here/'Archive.lock').open('a+b')
    msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    import zipfile
    with zipfile.ZipFile(package) as z:
        meta=json.loads(z.read('Archive.json'))
    assert meta['name']==name and meta['plan']['beam_axial']==1.0 and meta['orientation']=='YX'
    assert meta['model_sha256']==identity['model_sha256'] and meta['gate']['accepted_states']==3256
    member,=[i for i in meta['files'] if i['file'].endswith('/Member_History.f32')]
    assert member['sha256']==ra.digest(run/member['file'])
for file in (package,report/(name+'_Results.xlsx'),report/(name+'_Results.docx')):
    if file!=package:
        source,=run.rglob('Run_Report'+file.suffix)
        assert ra.digest(source)==ra.digest(file)
        ra.review_office(file)
    receipt=report/(file.name+'.verified.json')
    if args and not receipt.exists():
        asset,h=ra.upload(file)
        rec=dict(url=asset['browser_download_url'],bytes=asset['size'],sha256=h,run=run.name,
                 read_back_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                 scope='Separate M6 P36 YX EA 1.0 sensitivity only')
        with receipt.open('xb') as dst:dst.write(ra.dump(rec))
    if args:
        assert get(receipt)['sha256']==ra.digest(file) and get(receipt)['bytes']==file.stat().st_size
    print(file.name,file.stat().st_size,ra.digest(file),receipt.exists(),flush=True)

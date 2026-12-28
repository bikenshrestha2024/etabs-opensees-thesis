"""Prepare fixed geometry and read fresh results once common frame sizing has finished."""
import os,sys,time,argparse
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[name]='1'
from calculate import BASE,WIDTH,STUDY,OUT,read,save,metadata,mech,math
import fit,pin,lighter,direct,wallport,ledger,verify

def ready():
    f=BASE/'Frame'
    try:
        root=read(BASE/'Build/Weights.csv')
        src=read(f/'Sources.csv')
        cols=read(f/'Columns.csv')
        coords=read(f/'ColumnCoordinates.csv')
        if len(root)!=7 or len(src)!=7 or len(cols)!=450 or not coords:return False
        if {r['layout']:r['model_sha256'] for r in src}!={r['layout']:r['model_sha256'] for r in root}:return False
        if any(int(r['folders'])!=49 for r in src):return False
        count={r['cage']:sum(p['cage']==r['cage'] for p in coords) for r in coords}
        return all(count.get(r['cage'])==int(r['bars']) for r in cols)
    except (FileNotFoundError,KeyError,IndexError,TypeError,ValueError,PermissionError):return False

def run():
    if not __debug__:raise RuntimeError('Assertions must be enabled')
    op=argparse.ArgumentParser()
    choice=op.add_mutually_exclusive_group()
    choice.add_argument('--prepare',action='store_true',help='Verify model geometry, mass distribution and preliminary steel screens only.')
    choice.add_argument('--wait',action='store_true',help='Wait up to four hours for current common frame inputs.')
    cfg=op.parse_args()
    if cfg.wait:
        stop=time.monotonic()+14400
        print('Waiting for',BASE/'Frame',flush=True)
        while not ready():
            if time.monotonic()>stop:raise TimeoutError('Current frame registers did not become ready.')
            time.sleep(20.)
        time.sleep(3.)
    if not cfg.prepare and not ready():raise RuntimeError('Need current Build/Weights and Frame/Sources, Columns, ColumnCoordinates. Use --wait to monitor.')
    data=metadata()
    ids,legs=data
    print('Authenticated',len(ids),'models',len(legs),'ports',WIDTH,'mm',flush=True)
    assert len(ids)==7 and len(legs)==376
    for s,a in zip(read(OUT/'Summary.csv'),ids,strict=True):
        assert s['layout']==a['layout'] and math.isclose(float(s['added_kN']),a['hardware_kN'])
        assert math.isclose(float(s['side_m']),a['side_m']) and math.isclose(float(s['head_m']),a['head_m'])
    save('Identities',ids)
    fit.run(data)
    lighter.run()
    wallport.probe()
    wallport.joint()
    ledger.fittings()
    pin.run()
    print('Prepared steel and fit sensitivities, engineering HOLD.',flush=True)
    if cfg.prepare:return
    f=BASE/'Frame'
    files=[f/s for s in ['Columns.csv','ColumnCoordinates.csv','Sources.csv']]
    before=[mech.trace(p) for p in files]
    direct.run(f,data)
    assert before==[mech.trace(p) for p in files]
    verify.run()
if __name__=='__main__':run()

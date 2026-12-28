from pathlib import Path
import sys,time,json,csv,hashlib,subprocess,os,re
def execute(base, command,*args):
    p=base/'Build'/(command+'.py')
    with (base/(command+'.log')).open('w',encoding='utf8') as f:
        rc=subprocess.run([sys.executable,'-B','-u',str(p),*map(str,args)],stdout=f,stderr=subprocess.STDOUT)
    if rc.returncode:
        raise RuntimeError((base/(command+'.log')).read_text('utf8')[-720:])
    print(base.name,command,'OK',flush=True)
def run(base):
    from datetime import datetime
    width=base.name[-3:]
    study=base/('U'+width)
    save=base/'Build'
    def wait_for(token):
        started=time.monotonic()
        while True:
            complete=0
            for i in range(7):
                p=base/(('Build' if token=='VERIFIED' else 'Solve')+'M'+str(i)+'.log')
                if p.is_file():
                    a=p.read_text('utf8',errors='replace')
                    if 'Traceback (most recent call last)' in a or '[FAILED]' in a or '[STOPPED]' in a:
                        raise RuntimeError(str(p)+' '+a[-500:])
                    complete+=int(token in a)
            if complete==7:return
            if time.monotonic()-started>4200:raise TimeoutError(token)
            time.sleep(8)
    wait_for("VERIFIED")
    execute(base,"gravity",study,save)
    gf=save/(study.name+'Gravity.csv')
    (save/'Weights.csv').write_bytes(gf.read_bytes())
    hashes=[a['model_sha256'] for a in csv.DictReader(gf.open())]
    assert len(set(hashes))==7
    digest=hashlib.sha256('|'.join(hashes).encode()).hexdigest()
    p=save/'member_check.py'
    assert "hexdigest()=='"+digest+"'" in p.read_text(), "Model register changed. Check the input files and mass basis."
    wait_for('[DONE] LOAD_PATH')
    execute(base,'assignments',study,save)
    wait_for('[DONE] IS_INITIAL')
    execute(base,'ledger',study,gf,save,'--preview')
    wait_for('[DONE] COMBINATIONS_SLS')
    execute(base,'factors',study,save)
    execute(base,'member_check',study,save)
    wait_for('[DONE] MRSM_SLS')
    execute(base,'ledger',study,gf,save)
    execute(base,'spectrum',save,study)
if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]).resolve())

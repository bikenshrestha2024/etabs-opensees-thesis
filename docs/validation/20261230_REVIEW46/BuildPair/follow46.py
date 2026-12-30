"""Finite, serial A/B elastic validation only. Recheck inputs and worker ownership each phase."""
import sys, os, subprocess, hashlib
from pathlib import Path
if __name__=='__main__':
    if not __debug__ or os.name!='nt' or sys.argv[1:]!=['--start']:raise SystemExit('Use --start on the study host with assertions enabled.')
    here=Path(__file__).resolve().parent
    assert Path(sys.executable).resolve()==Path('D:/condaenvs/etabs_env312/python.exe').resolve()
    script=here/'elastic_pair.py'
    import json
    from elastic_pair import baseline,table,BASE
    first=here/'EA'/'A'
    pin,=[r for r in table(BASE/'Summary.csv') if r['variant']=='A']
    assert baseline(first/'Cases/M5',pin,json.loads((first/'Elastic/baselineReceipt.json').read_bytes()))==json.loads((first/'Elastic/baselineChecks.json').read_bytes())
    assert list((here/'EA').glob('*/Elastic/*Resources.json'))==[first/'Elastic/baselineResources.json']
    for p in ['baseline','spectrum']:
        for n in ['A','B']:
            assert hashlib.sha256(script.read_bytes()).hexdigest()=='396a9b76b313f72f3b56af73189f3884d6cd6148b9863e9d499dd3f2b9e2f828'
            assert hashlib.sha256((here/'build_pair.py').read_bytes()).hexdigest()=='eb5001449651f016cbf929e2f2f30acad49d3df014c5ae912ba53f1b52d4b52c'
            if n=='A' and p=='baseline':continue
            print(n,p,flush=True)
            with (here/(n+"_"+p+"_"+str(os.getpid())+".log")).open("xb") as output:
                subprocess.run([sys.executable,'-u','-B','-X','utf8',str(script),n,'--launch',p],
                    stdout=output,stderr=subprocess.STDOUT,check=True,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.IDLE_PRIORITY_CLASS)
            assert (here/'EA'/n/'Elastic'/(p+'Checks.json')).exists()
    print('A and B baseline and spectrum finished. Check member responses separately.',flush=True)

"""Generate fresh geometry and analysis inputs only in a new study folder."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import os,sys,subprocess
b=Path(__file__).resolve().parent
m=b.parent
os.environ['OPENSEES_LINTEL_FY_MPA']='550'
def run(i):
    name='M'+i
    with (m/f'Build{name}.log').open('xb') as f:
        subprocess.run([sys.executable,'-B',str(b/'build.py'),name],stdout=f,stderr=subprocess.STDOUT,check=True)
    print(name,'built',flush=True)
if __name__=='__main__':
    assert __debug__
    with ThreadPoolExecutor(4) as e:
        list(e.map(run,'0135246'))
    subprocess.run([sys.executable,'-B',str(b/'hosts.py'),'M2','M4','M6'],check=True)
    subprocess.run([sys.executable,'-B',str(b/'gravity.py'),str(m/'Cases'),str(b)],check=True)

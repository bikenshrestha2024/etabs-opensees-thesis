"""Rebuild all signed demand groups and solve the isolated frame before balance sensitivities."""
import sys
from pathlib import Path
import frame as fr

def run():
    assert __debug__
    study,orig,out=map(Path,sys.argv[1:])
    out.mkdir(exist_ok=False)
    parts=fr.gather(study,['M'+str(i) for i in range(7)],out)
    assert (orig/'Sources.csv').read_bytes()==(out/'Sources.csv').read_bytes()
    a,m=fr.classify(parts,False)
    fr.rd.MESH_SHEAR=fr.rd.MESH_MOMENT=1.05
    fr.share(a,.30)
    p=parts['M0'].payload
    from balance import check
    check(p,a,m,orig,out)
if __name__=='__main__':run()

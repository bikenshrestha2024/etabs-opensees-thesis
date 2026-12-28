"""U800 corner face, adverse residual, fixed fresh member actions."""
from pathlib import Path
import frame as fr,sys
study,old,out=map(Path,sys.argv[1:])
out.mkdir(exist_ok=False)
parts=fr.gather(study,['M'+str(i) for i in range(7)],out)
assert (old/'Sources.csv').read_bytes()==(out/'Sources.csv').read_bytes()
a,m=fr.classify(parts,False)
fr.rd.MESH_SHEAR=fr.rd.MESH_MOMENT=1.05
fr.share(a,.30)
p=parts['M0'].payload
from face import check
check(p,a,m,old,out)

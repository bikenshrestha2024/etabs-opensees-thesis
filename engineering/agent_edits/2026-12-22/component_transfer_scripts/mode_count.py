import sys
import numpy as np
z=np.load(sys.argv[1],allow_pickle=False); rho=z['cqc_correlation']; w=z['omega_rad_s']; axis=sys.argv[2] if len(sys.argv)>2 else 'X'
def cqc(q,n): return np.sqrt(np.maximum(np.einsum('i...,ij,j...->...',q[:n],rho[:n,:n],q[:n]),0.))
c=0 if axis=='X' else 1; N=len(w)
q=dict(storey_shear=z['storey_family'][:,:,c],lintel_V=z['coupling_beam'][:,:,1],brace_N=z['brace'][:,:,0],brace_velocity=z['brace'][:,:,-1]*w[:,None])
full={k:cqc(v,N).max() for k,v in q.items()}
for n in (3,6,9,12,15,18,N): print(n,{k:round(float(cqc(v,n).max()/full[k]),3) for k,v in q.items()})

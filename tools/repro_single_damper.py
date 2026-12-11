"""Single-damper reproduction of the 0-10 s FVD failure (SDOF + one ViscousDamper twoNodeLink).

[REF docs/validation/20261211_FVD_LOT2_10S_KOBE_FAILURE.md]
Same material command, element, Newmark(0.5, 0.25), Newton, NormDispIncr 1e-6 / 40 iterations, dt 0.01 s as the building run.
Stand-in structure: SDOF, T1 2.4 s, M 20000 kN s2/m (assumption), stiffness-proportional damping 2.5 %.
N scales the lot (K*N, Cd*N in parallel). Result: no failure for N 8-50, Cd up to x100, record scale up to x30.
"""
import sys, math
import openseespy.opensees as ops
G=9.81
def record(path):
    """Read a PEER-style record (time, acceleration in g) and return m/s2. [REF docs/validation/20261211_FVD_LOT2_10S_KOBE_FAILURE.md]"""
    v=[]
    for l in open(path).read().splitlines()[4:]:
        p=l.split()
        if len(p)>=2:
            try: v.append(float(p[1])*G)
            except: pass
    return v
def run(a,dt_rec,K,Cd,alpha,N,T1=2.4,M=20000.0,zeta=0.025,dt=0.01,T=10.0,tol=1e-6,iters=40,gap=0.0):
    """Run the SDOF-plus-damper test; returns status, peak force, peak velocity. [REF docs/validation/20261211_FVD_LOT2_10S_KOBE_FAILURE.md]"""
    ops.wipe(); ops.model('basic','-ndm',1,'-ndf',1)
    ops.node(1,0.);ops.node(2,0.);ops.fix(1,1); ops.mass(2,M)
    k=M*(2*math.pi/T1)**2
    ops.uniaxialMaterial('Elastic',1,k); ops.element('zeroLength',1,1,2,'-mat',1,'-dir',1)
    if N>0:
        ops.uniaxialMaterial('ViscousDamper',2,K*N,Cd*N,alpha,gap); ops.element('twoNodeLink',2,1,2,'-mat',2,'-dir',1)
    w=2*math.pi/T1; ops.rayleigh(0.,0.,0.,2*zeta/w)  # stiffness-proportional only
    ops.timeSeries('Path',1,'-dt',dt_rec,'-values',*a)
    ops.pattern('UniformExcitation',1,1,'-accel',1)
    ops.constraints('Transformation');ops.numberer('RCM');ops.system('UmfPack');ops.test('NormDispIncr',tol,iters,0);ops.algorithm('Newton');ops.integrator('Newmark',0.5,0.25);ops.analysis('Transient')
    n=int(T/dt); pk=0;pv=0
    for i in range(n):
        r=ops.analyze(1,dt)
        if r!=0: return dict(status="FAIL",t=round((i+1)*dt,3),peakF=pk,peakV=pv)
        if N>0:
            f=ops.eleResponse(2,'basicForce')[0]; d=ops.eleResponse(2,'basicDeformation')[0]; 
            if not math.isfinite(f): return dict(status="NAN",t=round((i+1)*dt,3),peakF=pk,peakV=pv)
            pk=max(pk,abs(f)); pv=max(pv,abs(ops.nodeVel(2,1)))
    return dict(status="OK",peakF=round(pk,1),peakV=round(pv,4))
if __name__=="__main__":
    from pathlib import Path
    base=str(Path(__file__).resolve().parents[1]/"Input_Records_V141/RSN1120_KOBE_TAK000")+"/"
    a=record(base+"X.txt"); print(len(a),max(map(abs,a))/G)
    K,Cd=467993.0,734889.0
    for N in (0,1,4,8):
        print("N",N,run(a,0.01,K,Cd,1.0,N))

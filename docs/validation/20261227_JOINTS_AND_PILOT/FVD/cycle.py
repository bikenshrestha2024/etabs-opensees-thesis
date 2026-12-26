"""M45 P36 component verification. kN, m, s, tonne. Numerical histories only.
[REF https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html]
Usage: python cycle.py PATH_TO_OpenSees.exe. Results written beside this script.
"""
from pathlib import Path
import csv,json,hashlib,math,sys,subprocess,os
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import least_squares
import openseespy.opensees as ops
HERE=Path(__file__).resolve().parent
K,C,A=362478.46104403114,5200.,.4
M=100. # verification fixture, not a building floor
def flow(f,c=C,a=A):
    return np.sign(f)*(np.abs(f)/c)**(1/a)
def engine(period,amp,dt,k,c,a):
    n=round(3*period/dt)
    ops.wipe()
    ops.model('basic','-ndm',2,'-ndf',3)
    ops.node(1,0.,0.)
    ops.node(2,1.,0.)
    ops.fix(1,1,1,1)
    ops.fix(2,0,1,1)
    ops.mass(2,M,0.,0.)
    ops.uniaxialMaterial('ViscousDamper',1,k,c,a,0.)
    ops.element('twoNodeLink',1,1,2,'-mat',1,'-dir',1)
    ops.timeSeries('Trig',1,0.,3*period,period)
    ops.pattern('Plain',1,1)
    ops.load(2,amp,0.,0.)
    ops.constraints('Plain')
    ops.numberer('Plain')
    ops.system('BandGeneral')
    ops.test('NormDispIncr',1e-12,40)
    ops.algorithm('Newton')
    ops.integrator('Newmark',.5,.25)
    ops.analysis('Transient')
    x=np.zeros((n+1,4))
    for i in range(1,n+1):
        if ops.analyze(1,dt):raise ValueError(f'Failed at {i}')
        x[i]=ops.getTime(),ops.nodeDisp(2,1),ops.nodeVel(2,1),ops.eleResponse(1,'basicForce')[0]
    ops.wipe()
    return x

def reference(t,period,amp,k,c,a):
    def rhs(t,z):
        u,v,f,e=z
        q=flow(f,c,a)
        return v,(amp*math.sin(2*math.pi*t/period)-f)/M,k*(v-q),f*q
    r=solve_ivp(rhs,(0,t[-1]),np.zeros(4),t_eval=t,method='DOP853',rtol=2e-11,atol=1e-12,max_step=period/150)
    if not r.success:raise ValueError(r.message)
    return r.y

def identify(x):
    # Each increment must equal the sum of spring extension and piston travel.
    t,u,v,f=x.T
    def err(p):
        k,c,a=p
        q=flow(f,c,a)
        return 1e5*(np.diff(u-f/k)-.5*(q[1:]+q[:-1])*np.diff(t))
    result=least_squares(err,[2e5,4e3,.55],bounds=([1e4,500,.1],[1e7,2e4,1]),x_scale='jac',ftol=1e-12,gtol=1e-12,xtol=1e-12)
    if not result.success:raise ValueError(result.message)
    return result.x

def native(exe,period,amp,dt):
    script=f"""wipe
model basic -ndm 2 -ndf 3
node 1 0 0
node 2 1 0
fix 1 1 1 1
fix 2 0 1 1
mass 2 {M} 0 0
uniaxialMaterial ViscousDamper 1 {K} {C} {A} 0
element twoNodeLink 1 1 2 -mat 1 -dir 1
timeSeries Trig 1 0 {3*period} {period}
pattern Plain 1 1 {{load 2 {amp} 0 0}}
constraints Plain
numberer Plain
system BandGeneral
test NormDispIncr 1e-12 40
algorithm Newton
integrator Newmark 0.5 0.25
analysis Transient
set f [open native.csv w]
puts $f "time_s,link_m,velocity_m_s,force_kN"
puts $f "0,0,0,0"
for {{set i 0}} {{$i<{round(3*period/dt)}}} {{incr i}} {{
 if {{[analyze 1 {dt}] != 0}} {{close $f;exit 3}}
 puts $f [join [list [getTime] [nodeDisp 2 1] [nodeVel 2 1] [lindex [eleResponse 1 basicForce] 0]] ,]
}}
close $f
wipe
exit 0
"""
    (HERE/'native.tcl').write_text(script,encoding='ascii')
    subprocess.run([str(exe),'native.tcl'],cwd=HERE,timeout=45,check=True,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    return np.loadtxt(HERE/'native.csv',skiprows=1,delimiter=',')

def main(exe):
    x=engine(1.,2150.,.00125,K,C,A)
    p=identify(x)
    rows=[]
    for label,period,amp,k,c in [('fit',1.,2150.,K,C),('independent',1.5,3200.,K,C),('fast',.5,3000.,K,C),
           ('soft',1.5,3200.,K*.8,C),('stiff',1.5,3200.,K*1.2,C),('lower',1.5,3200.,K,.85*C),('upper',1.5,3200.,K,1.2*C)]:
        for dt in [.005,.0025,.00125]:
            h=engine(period,amp,dt,k,c,A)
            t,u,v,f=h.T
            ref=reference(t,period,amp,k,c,A)
            piston=u-f/k
            W=np.sum((f[1:]+f[:-1])*.5*np.diff(piston))
            r=dict(test=label,period_s=period,amplitude_kN=amp,K_kN_m=k,Cd=c,dt_s=dt,force_kN=max(abs(f)),link_mm=1000*max(abs(u)),piston_mm=1000*max(abs(piston)),velocity_m_s=max(abs(v)),dashpot_kJ=W,reference_kJ=ref[-1,-1],force_error_pct=100*max(abs(f-ref[2]))/max(abs(ref[2])),energy_error_pct=100*abs(W/ref[-1,-1]-1))
            if label=='independent' and dt==.0025:
                z=native(exe,period,amp,dt)
                assert h.shape==z.shape
                cross=np.max(abs(h-z),axis=0)
                pred=reference(t,period,amp,*p)
                error=100*max(abs(f-pred[2]))/max(abs(f))
                np.savetxt(HERE/'loop.csv',np.c_[h,piston,ref[2],pred[2]],delimiter=',',header='time_s,link_m,velocity_m_s,force_kN,piston_m,reference_kN,fit_prediction_kN',comments='')
            rows.append(r)
    with (HERE/'cycles.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    fine=[r for r in rows if r['dt_s']<=.0025]
    worst=max(max(r['force_error_pct'],r['energy_error_pct']) for r in fine)
    out=dict(scope='Synthetic cyclic identification and holdout, no physical qualification',python_engine=ops.version(),tcl_executable_sha256=hashlib.sha256(exe.read_bytes()).hexdigest(),identified_K_C_alpha=p.tolist(),max_fit_parameter_error_pct=max(abs(p/np.array([K,C,A])-1))*100,holdout_force_error_pct=error,peak_force_or_energy_error_pct=worst,engine_deltas=cross.tolist(),physical_qualification=False)
    out['numerical_check']=bool(worst<1 and error<1 and out['max_fit_parameter_error_pct']<1 and cross[3]<.01 and np.isfinite(cross).all() and all(r['dashpot_kJ']>0 for r in rows))
    print(out)
    (HERE/'cyclic.json').write_text(json.dumps(out,indent=2,allow_nan=False))
    if not out['numerical_check']:raise SystemExit(1)
if __name__=='__main__':main(Path(sys.argv[1]).resolve(strict=True))

import json, sys, time
sys.path.insert(0,'.')
from components.response_spectrum.model_analysis import run_model_spectrum
S='./work'
cfg=dict(limit_state="ULS", soil="C", Z=0.35, I=1.0, rmu=3.5, omegau=1.4, omegas=1.2, damping=0.05,
         T1_X=2.0386, T1_Y=1.702, nmodes=30, axes=["X"], accidental_torsion=False,
         gravity_profile="SEISMIC_SOURCE", support_case="PHYSICAL_32")
t=time.time()
r=run_model_spectrum(S+'/V156_copy', cfg, S+'/mrsm_out')
print('DONE', round(time.time()-t,1))

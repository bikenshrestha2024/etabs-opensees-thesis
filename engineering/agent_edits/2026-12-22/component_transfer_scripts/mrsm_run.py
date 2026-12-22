import sys, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[4]))
from components.response_spectrum.model_analysis import run_model_spectrum
folder,out=sys.argv[1:3]
cfg=dict(limit_state="ULS", soil="C", Z=0.35, I=1.0, rmu=3.5, omegau=1.4, omegas=1.2, damping=0.05,
         T1_X=2.0386, T1_Y=1.9219797767063125, nmodes=30, axes=["X","Y"], accidental_torsion=True,
         gravity_profile="SEISMIC_SOURCE", support_case="PHYSICAL_32")
t=time.time(); r=run_model_spectrum(folder, cfg, out); print('DONE', round(time.time()-t,1))

"""Copy only the closed ULS spectra and modal evidence while other stages continue."""
from collect23 import root,archive,save,read,sha,pack,write
case=root/'Cases/M4'
model=sha(case/'OpenSees_Complete_Model_Data_V118.json')
assert model==read(root/'Build/BuiltM4.json')['model_sha256']
run=sorted((case/'09_SOFTWARE_DIAGNOSTICS/Run_All_Checks').glob('*/Status.json'))[-1]
receipt=read(run)
assert receipt['model_sha256']==model
assert len([j for j in receipt['jobs'] if j['key'] in ('MRSM_ULS','MODAL_ULS') and j['status']=='DONE'])==2
folder=case/'05_MRSM/RUNS/ULS'
src,=folder.rglob('MRSM_Results_V132.json')
spec=read(src)
files=[src]+sorted(folder.rglob('*_Drift_V132.csv'))+sorted(folder.rglob('*_Modal_Force_Equilibrium_V132.csv'))
assert len(files)==13 and len(spec)==6
pack('M4_ULS_spectra.zip',files)
md=[next((case/'04_MODAL/RUNS/ULS').rglob(n)) for n in ('NBC105_Modal_V111.json','Modal_Story_Mode_Shapes.csv','NBC105_Modal_V111.csv')]
assert read(md[0])['model_sha256']==model
pack('M4_ULS_modal.zip',md)
results=[]
for key,v in spec.items():
    assert v['model_sha256']==model and v['limit_state']=='ULS' and v['mass_participation_percent']>=90
    gov=max(v['stories'],key=lambda s:s['design_drift_ratio'])
    results.append(dict(layout='M4',state='ULS',case=key,modal_mass_pct=v['mass_participation_percent'],
        base_ESM_kN=v['reference_ESM_base_shear_kN'],raw_MRSM_kN=v['unscaled_modal_base_shear_kN'],
        factor=v['force_scale'],scaled_MRSM_kN=v['scaled_modal_base_shear_kN'],peak_drift_pct=100*gov['design_drift_ratio'],
        storey=gov['story_number'],limit_pct=2.5,model_sha256=model))
write('M4_ULS.csv',results)
print(model,len(results))

"""Insert the signed M0 comparison from the dated snapshot in both deliverables."""
import json
from pathlib import Path
data = json.loads(Path('M0_ModeCoverage.json').read_bytes())
initial = data['initial']
assert all(r['model_sha256']==data['model_sha256'] and r['eligible']=='False' for r in initial)
peaks = [data['peak_drift_by_axis'][a] for a in 'XY']
mass = list(map(float,data['jobs'][0]['results'][-1].split('[')[-1].rstrip(']').split()))
assert mass[0]>=90>mass[1] and data['recovery_status']=='PENDING'
def pair(items,key):
    return [float(r[key]) for r in items]
lines = [
    ['Gravity','D + L',data['gravity_kN'],None,'kN','Total load balanced at 32 supports.'],
    ['Gravity','Seismic weight',float(initial[0]['seismic_weight_kN']),None,'kN','The gravity and seismic combinations use different live load factors.'],
    ['Initial','P–Δ amplification',*pair(initial,'pdelta_ratio'),'ratio','Initial sensitivity at storeys 10 and 15. Keep this separate from the drift calculation below.'],
    ['ESM · ULS','Empirical T',*pair(initial,'empirical_s'),'s','Compare by direction and wall geometry.'],
    ['ESM · ULS','Rayleigh T',*pair(initial,'rayleigh_s'),'s','Calculated separately for this assembly.'],
    ['ESM · ULS','Adopted T',*pair(initial,'adopted_s'),'s','Y uses the 1.25 × empirical cap.'],
    ['ESM · ULS','Base shear',*pair(initial,'base_shear_kN'),'kN','Static comparison only.'],
    ['ESM · ULS','Peak design drift',*pair(peaks,'design_drift'),'ratio','The 2.5% reference is a drift screen. MRSM and member checks remain open.'],
    ['ESM · ULS','Controlling storey',*pair(peaks,'storey'),'level','X and Y peaks come from different cases.'],
    ['ESM · ULS','P–Δ at peak drift',*pair(peaks,'pdelta_ratio'),'ratio','Separate calculation at the drift-controlling storey in each direction.'],
    ['MRSM · ULS','48-mode mass share',*[m/100 for m in mass],'ratio','Y falls short by 0.00731928 percentage points. Retry the combination stage with 96 modes.']
]
modal = data['modal_96']
if isinstance(modal,dict):
    lines.append(['Modal · ULS','96-mode mass share',*[modal['cumulative_U'+a+'_percent']/100 for a in 'XY'],'ratio','Independent modal run. The 96-mode combination receipt remains pending.'])
def install(tabs):
    out = dict(title='Preview50    /    M0 gravity, static drift and modal coverage',
               note='Isolated M0 assembly. ULS static results are comparisons under NBC 105:2025 §3.2.1. Check mass in each direction under §7.3. No member approval.',
               heads=['Method','Measurement','X or total','Y','Unit','Interpretation'],width=[17,25,17,17,11,58],rows=lines,formats='D:z E:z',ht=44)
    tabs.pop('Preview50 M0',None)
    keys=list(tabs)
    keys.insert(3,'Preview50 M0')
    return {k:out if k=='Preview50 M0' else tabs[k] for k in keys}
if __name__=='__main__':
    src=Path('v20tabs.json')
    src.write_bytes(json.dumps(install(json.loads(src.read_bytes())),ensure_ascii=False).encode())

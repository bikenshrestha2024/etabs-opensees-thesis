"""Wall stiffness (NBC Table 3-1) and wall-mesh sensitivity: periods, Rayleigh, NBC V, drift."""
import sys, json, math, time
sys.path.insert(0, '<REPO>')
from pathlib import Path
import openseespy.opensees as ops
from components.model.assembly import build_complete_model
from components.validation import stiffness_sensitivity as ss
from components.equivalent_static.code_basis import calculate_esm
from components.nbc105.clause_05_dynamic_characteristics import rayleigh_period_s
from OpenSees_Earthquake_Analysis_NBC105_V111 import read_story_csv

folder = Path(sys.argv[1]); out = Path(sys.argv[2]); basis = sys.argv[3] if len(sys.argv) > 3 else None
cfgp = folder / 'OpenSees_Complete_Model_Config_V118.json'
cfg = json.loads(cfgp.read_text(encoding='utf-8-sig'))
if basis:
    cfg['wall_flexural_stiffness_basis'] = basis; cfgp.write_text(json.dumps(cfg, indent=2), encoding='utf-8')
t0 = time.time()
rep = build_complete_model(folder, mode='elastic', preload=False, limit_state='ULS')
print('built', round(time.time()-t0,1), rep.get('wall_flexural_stiffness_basis'), rep.get('wall_stiffness_factor'), flush=True)
m = json.loads((folder/'OpenSees_Export_Manifest_V118.json').read_text(encoding='utf-8-sig'))
rows = read_story_csv(folder/m['esm_story_weight_csv'])
AMP = {'X': 2.03856740011866, 'Y': 1.9219797767063125}   # 1.25 x empirical, Aw from the saved ESM period selection
for p in list(ops.getPatterns()): ops.remove('loadPattern', int(p))
geometry = ss._geometry(ops, None)
storeys = ss.storeys_from_domain(ops)
variants = [] if basis else [dict(name=n, changes=[dict(families=[f'{s}:vertical_plate' for s in ss.SHELLS], property='E', factor=f)])
                             for n, f in (('WALL_CRACKED_ULS_0.50', .5), ('WALL_UNCRACKED_ULS_0.80', .8))]
params = ss.Parameters(ops, geometry, variants)
ops.timeSeries('Constant', 990001)

def esm(direction, period):
    r = calculate_esm(rows, period_s=period, soil_type='C', zoning_factor_z=.35, importance_factor_i=1., limit_state='ULS',
                      r_mu=3.5, omega_u=1.4, omega_s=1.2, diagnostic_reference=True)
    dof = {'X': 1, 'Y': 2}[direction]
    ops.pattern('Plain', 990002, 990001)
    for s in r['stories']:
        load = [0.]*6; load[dof-1] = s['lateral_force_kN']; ops.load(int(s['master_node_tag']), *load)
    ss._analysis(ops); ops.test('NormDispIncr', 1e-10, 10); ops.algorithm('Linear'); ops.integrator('LoadControl', 1.); ops.analysis('Static')
    assert ops.analyze(1) == 0
    d = [ops.nodeDisp(int(s['master_node_tag']), dof) for s in r['stories']]
    ops.remove('loadPattern', 990002); ops.reset(); ops.wipeAnalysis()
    W = [s['seismic_weight_kN'] for s in r['stories']]; F = [s['lateral_force_kN'] for s in r['stories']]
    h = [s['height_m'] for s in r['stories']]
    drift = max(abs(d[i]-(d[i-1] if i else 0.))/(h[i]-(h[i-1] if i else 0.)) for i in range(len(d)))
    return dict(T=period, V=r['base_shear_kN'], k=r['period_exponent_k'], rayleigh=rayleigh_period_s(W, d, F),
                roof_m=d[-1], max_elastic_drift=drift, max_design_drift=drift*3.5*r['deflection_scale_factor_kd'])

results = []
for v in [None] + variants:
    name = v['name'] if v else (basis or 'BASE_AS_BUILT')
    n = params.apply(geometry, v) if v else 0
    per = ss.periods(ops, 12, 'PythonSparse')
    case = dict(name=name, updated=n, periods=per)
    for dr in ('X', 'Y'):
        first = esm(dr, AMP[dr])
        adopted = min(AMP[dr], first['rayleigh'])
        final = esm(dr, adopted) if adopted < AMP[dr] else first
        case[dr] = dict(amplified_empirical_s=AMP[dr], rayleigh_s=final['rayleigh'], rayleigh_at_amplified_s=first['rayleigh'],
                        adopted_s=adopted, **{k: final[k] for k in ('V', 'k', 'roof_m', 'max_elastic_drift', 'max_design_drift')})
    print(json.dumps(case), flush=True); results.append(case)
    params.restore()
out.write_text(json.dumps(dict(folder=folder.name, basis=basis, nodes=len(ops.getNodeTags()), elements=len(ops.getEleTags()),
                               unsupported=len(params.unsupported), cases=results), indent=2))
print('done', round(time.time()-t0, 1))

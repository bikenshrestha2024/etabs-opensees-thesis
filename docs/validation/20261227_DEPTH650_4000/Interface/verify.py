"""Check local evidence and freshness against the seven case pairs. No solver run."""
import csv
import hashlib
import json
import math
from pathlib import Path
D = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError("Enable Python assertions.")
def _read(name):
    return list(csv.DictReader((D / name).open(encoding="utf-8")))
def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
sources = _read('Inventory.csv')
widths=json.loads((D.parent/'ScreenWidths.json').read_bytes())
depths=json.loads((D.parent/'Depths.json').read_bytes())
heights=[3800 if i in (13,25) else 4000 for i in range(1,26)]
assert set(widths)==set(depths) and all(v<=depths[k] for k,v in widths.items())
for key,values in [('beam_depths',depths),('storey_heights',heights)]:
    assert all(r[key+'_sha256']==hashlib.sha256(json.dumps(values,sort_keys=True,separators=(',',':')).encode()).hexdigest() for r in sources)
assert all(r['beam_widths_sha256']==hashlib.sha256(json.dumps(widths,sort_keys=True,separators=(',',':')).encode()).hexdigest() for r in sources)
assert [r['case'] for r in sources] == [f'M{i}' for i in range(7)]
for r in sources:
    for label in ('Data','Config'):
        path = D.parent/'Cases'/r['case']/f'OpenSees_Complete_Model_{label}_V118.json'
        assert r[label.lower()+'_sha256']==_sha(path), path
    assert tuple(int(r[k]) for k in ('parent','elastic','splits','new_nodes','shared_intermediate','slab_ties','corner_ties','physical')) == (3200,3400,200,175,50,1100,100,32)
    assert math.isclose(float(r['wall_area_m2']), 3386.4)
assert len(set(r['shared_patch_sha256'] for r in sources))==1
tests = _read('Patch.csv')
assert len(tests)==28
for r in tests:
    for k,v in r.items():
        if k not in ('load','variant','response_unit','cut_units'):
            assert math.isfinite(float(v)), k
    assert float(r['K'])>0.
    assert max(float(r[k]) for k in ('support_vs_load_rel','cut_vs_support_rel')) < 1.e-8
    assert max(float(r[k]) for k in ('cut_error_force_kN','cut_error_moment_kNm','worst_base_dof_kN_or_kNm')) < 1.e-5
    assert abs(sum(float(r[k]) for k in ('wall_cut','column_cut','link_cut'))-float(r['support_cut']))<1.e-5
    assert float(r['force_error_kN'])<1.e-5
    assert float(r['moment_error_kNm'])<1.e-4
    assert float(r['free_node_error_kN'])<1.e-5
for load in ('X','Y','T','Z'):
    by = {r['variant']:r for r in tests if r['load']==load}
    assert set(by)=={'Edges','NoSlabTies','NoCornerTies','Unsplit','Parent','Tied','NoWeb'}
    full = float(by['Edges']['K'])
    assert full>float(by['NoWeb']['K'])>0
    assert float(by['Edges']['plate_cut'])>0
    assert float(by['NoWeb']['plate_cut'])==0
    assert float(by['Edges']['slab_gap_mm'])<float(by['Parent']['slab_gap_mm'])
    for item in by.values():
        assert abs(float(item['delta_K_pct'])-100*(float(item['K'])/full-1)) < 1.e-6
coupons=_read('Plate.csv')
assert len(coupons)==32
assert sum(int(r['edges_count']) for r in coupons)==3400
assert sum(int(r['parent_count']) for r in coupons)==3200
for r in coupons:
    assert abs(float(r['yield_ratio'])-1)<.005
    assert abs(float(r['initial_ratio'])-1)<.065
    assert abs(float(r['peak_drift'])-.008)<1e-8
    assert abs(float(r['reverse_ratio'])+1)<.005
    assert abs(float(r['recovered_ratio'])-1)<.005
meta=json.loads((D/'Run.json').read_text(encoding='utf-8'))
assert meta['history_gate']=='HOLD'
for name,h in meta['hashes'].items():
    assert _sha((D / name[2:]) if name.startswith('./') else Path(name))==h,name
print('PASS - seven input pairs, full mesh inventory, 28 static probes, 32 steel coupons, solver equilibrium and file identities. No native equivalence or design acceptance.')

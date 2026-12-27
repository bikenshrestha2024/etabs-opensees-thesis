"""Join the model-bound, Fe550 schedule tables to the IFC member keys."""
from pathlib import Path
import csv,json
from collections import defaultdict
root=Path(__file__).resolve().parent.parent

def data(p):
    with (root/p).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))

def val(r,key):return f"{float(r[key]):g}"

def load(directory):
    hashes={r['layout']:r['model_sha256']for r in data(directory.resolve()/'Manifest.csv')}
    assert hashes=={r['layout']:r['model_sha256'] for r in data('Frame/Sources.csv')}
    def bound(path):
        for row in data(path):
            assert hashes[row['layout']]==row['model_sha256']
            yield row
    texts=defaultdict(list)
    floors={}
    for r in data("Frame/Beams.csv"):
        key='BEAM'+r['beam']
        floors[key]=r['storey']
        def layer(a):
            extra=float(r[a+'_extra_gap_mm'])
            return f"{r[a+'_outer']}+{r[a+'_inner']} Ø{val(r,a+'_diameter_mm')}" + (f" (extra gap {extra:g})" if extra else "")
        texts[key].append(f"{r['zone']} · top {layer('top')} · bottom {layer('bottom')} · inset {val(r,'inward_mm')} · sides {r['side_each']} Ø{val(r,'side_mm')} each · {r['links']} legs Ø{val(r,'tie_mm')} @ {val(r,'pitch_mm')} · shear {float(r['tau_MPa']):.4f} MPa · use {float(r['use']):.5f} · {'OVER LIMIT' if r['reason'] else 'detail review'}")
    for r in data('Frame/Columns.csv'):
        key='COLUMN'+r['column']
        floors[key]=r['storey']
        bars=' + '.join(r['n'+d]+' Ø'+d for d in ('40','36')if int(r['n'+d]))
        assert int(r['n36'])+int(r['n40'])==int(r['bars'])
        texts[key].append(f"Cage {r['cage']} · {bars} · {float(r['steel_ratio'])*100:.4f}% · {r['legs']} legs Ø{val(r,'hoop_mm')} @ {val(r,'spacing_mm')} · biaxial {float(r['bending_use']):.4f} · use {float(r['use']):.4f} · {'OVER LIMIT' if r['reason'] else 'detail review'}")
    for r in bound('Build/Panels.csv'):
        key=r['layout']+'SLAB'+r['slab']
        floors[key]=str(round(float(r['z_m'])/3.8))
        texts[key].append(f"Gravity strip · short top / bottom Ø{r['short_top_mm']} / Ø{r['short_bottom_mm']} · long top / bottom Ø{r['long_top_mm']} / Ø{r['long_bottom_mm']} · live {float(r['live_kN_m2']):g} kN/m² · use {float(r['use']):.4f}")
    for r in bound('Build/Braces.csv'):
        key=r['layout']+'BRACE'+r['brace']
        floors[key]=str(round(float(r['z_m'])/3.8)+1)
        texts[key].append(f"Tension {float(r['tension_kN']):,.1f} kN · compression {float(r['compression_kN']):,.1f} kN · effective-length use {float(r['use']):.4f} · full-length use {float(r['workpoint_use']):.4f} · connection review open")
    allocated={(row['layout'],row['beam']):row for row in bound('Plate/Allocation.csv')}
    headers={(r['layout'],r['beam']):r for r in bound('Plate/Headers.csv')}
    walls={(r['layout'],round(float(r['z_m'])/3.8)+1,r['stack'].split('-')[0]):r for r in bound('Build/PierSizing.csv')}
    assert len(headers)==700 and len(walls)==1575
    seen=set()
    for m in hashes:
        for r in data(directory.resolve()/m/f'U750_{m}_members.csv'):
            f=r['family']
            key=(''if f in ('BEAM','COLUMN')else m)+f+r['source_objects']
            floor=int(r['storey'])
            assert (m,key)not in seen
            seen.add((m,key))
            if f=='COUPLING':
                x,y=float(r['x_m']),float(r['y_m'])
                beam=f"X{y:g}_Z{3.8*floor-1.5:g}_gap{x-1:g}-{x+1:g}"
                b=headers[m,beam]
                assert int(b['floor'])==floor
                split=allocated[m,beam]
                texts[key].append(f"Each diagonal · {b['bars_per_diagonal']} Ø{b['db_mm']} · {float(b['angle_deg']):.2f}° · links Ø{b['link_mm']} @ {b['link_pitch_mm']} · area use {float(b['use']):.4f} · seat margin {float(b['seat_margin_mm']):.2f} mm · gravity split option {float(split['diag_use']):.4f} (conditional) · anchorage review open")
            elif f in ('WALL','PLATE'):
                level,axis,start=r['member'].split('-')
                assert int(level[1:])==floor
                w=walls[m,floor,axis+'_X'+start]
                if f=='WALL':
                    def bar(k):
                        d,s=json.loads(w[k])
                        return f"Ø{d:g} @ {s:g}"
                    texts[key].append(f"Layout sizing · vertical web {bar('web_bars')} · horizontal {bar('horizontal_bars')} · shear {float(w['shear_stress_MPa']):.3f} MPa · use {float(w['use']):.4f} · boundary details open")
                else:
                    texts[key].append(f"Steel plate {val(w,'plate_mm')} mm · net concrete {val(w,'net_mm')} mm · plate shear use {float(w['plate_shear_use']):.4f} · plate use {float(w['plate_use']):.4f} · transfer and weld review open")
            elif f=='FVD':
                texts[key].append(f"Device axis · nodes {r['node_i']} and {r['node_j']} · host brace removed · end hardware and cyclic response require verification")
            else:assert floors[key]==r['storey'],(key,floors[key],r['storey'])
            assert key in texts and (len(texts[key])==1 or f=='BEAM'),key
    assert len(seen)==15076 and len(texts)==7876
    return json.dumps(texts,separators=(',',':'),ensure_ascii=False).replace('<','\\u003c')

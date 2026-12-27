from pathlib import Path
import csv,json,sys
from collections import defaultdict
root=Path(__file__).resolve().parent.parent
def data(p):
    with (root/p).open(encoding="utf-8-sig") as f:return list(csv.DictReader(f))
def val(r,key):return f"{float(r[key]):g}"
def load():
    texts=defaultdict(list)
    face={(r["beam"],r["zone"]):r for r in data("Frame/Balance/CornerFace.csv")}
    for r in data("Frame/Face/NearBeams.csv"):
        k=r["beam"]
        def layer(a):return f"{r[a+'_outer']}+{r[a+'_inner']} Ø{val(r,a+'_db_mm')}"
        note=f"{r['zone']} | top {layer('top')} · bottom {layer('bottom')} · side {r['side_each']} Ø{val(r,'side_db_mm')} each · {r['links']} legs Ø{val(r,'hoop_mm')} @ {val(r,'pitch_mm')} · shear {float(r['tau_MPa']):.3f} MPa"
        z=face.get((k,r["zone"]))
        if z:
            note+=f" · previous bars at near face {float(z['tau_505_MPa']):.3f} MPa" + (" OVER" if z["over_4_MPa"]=="True" else "")
        texts['BEAM'+k].append(note)
    for r in data('Frame/Face/NearColumns.csv'):
        texts['COLUMN'+r['column']].append(f"Fe550 trial · {r['bars']} Ø{val(r,'db_mm')} · {r['rings']} ring(s) · {float(r['rho_pct']):.3f}% · ties Ø{val(r,'hoop_mm')} @ {val(r,'pitch_mm')} over {val(r,'confined_mm')} mm · middle @ {val(r,'middle_mm')} · use {float(r['peak_use']):.4f}")
    for r in data('Build/Panels.csv'):
        texts[r['layout']+'SLAB'+r['slab']].append('Gravity strip · short top / bottom Ø'+r['short_top_mm']+' / Ø'+r['short_bottom_mm']+' · long top / bottom Ø'+r['long_top_mm']+' / Ø'+r['long_bottom_mm'])
    for r in data('Build/Braces.csv'):
        texts[r['layout']+'BRACE'+r['brace']].append(f"Tension {float(r['tension_kN']):,.1f} kN · compression {float(r['compression_kN']):,.1f} kN · workpoint use {float(r['workpoint_use']):.4f} · proposed ends excluded")
    headers={r['beam']:r for r in data('Plate/Headers.csv')}
    for i in range(7):
        m=f'M{i}'
        ha={r['beam']:r for r in data(f'Plate/U800_{m}_Headers.csv')}
        for r in data(f'Views/U800/{m}/U800_{m}_members.csv'):
            f=r['family']
            if f in ('PLATE','FVD','WALL'):continue
            key=('' if f in ('BEAM','COLUMN')else m)+f+r['source_objects']
            if f=='COUPLING':
                x,y=float(r['x_m']),float(r['y_m'])
                beam=f"X{y:g}_Z{3.8*int(r['storey'])-1.5:g}_gap{x-1:g}-{x+1:g}"
                b=headers[beam]
                texts[key].append(f"Each diagonal · 4 bars per cell · diameters {b['db_order']} mm · {b['angle']}° · area use {float(ha[beam]['use']):.4f} · jamb confinement unresolved")
            assert key in texts and (len(texts[key])==1 or f=='BEAM')
    assert len(texts)==750+450+2450+296+700
    return json.dumps(texts,separators=(',',':'),ensure_ascii=False)

"""Build the common schedule from the seven-layout screening data, without importing the prior forces."""
from pathlib import Path
from collections import Counter
import csv, json
m=Path(__file__).resolve().parents[1]
seed=m.parent/'Selective650_4000'
def rows(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
widths=json.loads((seed/'ScreenWidths.json').read_bytes())
alerts={r['beam'] for r in rows(seed/'Frame/UpdateWarnings.csv')}
chain={r['beam']:r for r in rows(seed/'Frame/HeldChainScreen.csv') if r['mode']=='1'}
assert len(alerts)==14 and len(chain)==28 and alerts<=chain.keys()
depths=dict.fromkeys(widths,1050)
items=[]
for r in rows(seed/'Build/Locations.csv'):
    key=r['span']
    if key in chain:
        assert r['level']==chain[key]['storey'] and r['level'] in ('12','13')
        widths[key]=int(chain[key]['width'])
        depths[key]=1150
        items.append(dict(span=key,level=r['level'],axis=r['axis'],previous_mm=r['width_mm'],width_mm=widths[key],depth_mm=1150,
                      reason='Individual 900 mm width warning' if key in alerts else 'Keep the connected line at one depth for bar continuity'))
assert len(items)==28 and len(widths)==750 and all(widths[k]<=depths[k] for k in widths)
for name,values in [('ScreenWidths',widths),('Widths',widths),('Depths',depths)]:
    with (m/(name+'.json')).open('x',encoding='utf8',newline='\n')as f:
        json.dump(values,f,sort_keys=True,indent=2)
        f.write('\n')
print(Counter(zip(widths.values(),depths.values())))
with (m/'Build/Revisions.csv').open('x',encoding='utf8',newline='')as f:
    w=csv.DictWriter(f,fieldnames=list(items[0]),lineterminator='\n');w.writeheader();w.writerows(items)

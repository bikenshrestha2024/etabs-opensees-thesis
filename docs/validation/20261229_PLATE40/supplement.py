"""Build the M5 coupling-input supplement from the matched model identities, without an analysis."""
import csv, json, sys
from pathlib import Path
from collections import Counter

here = Path(__file__).resolve().parent
root = here.parents[2]
base = root / 'docs/validation/20261229_REVIEW40/Office'
sys.path[:0] = [str(root), str(base)]
from components.ui.plate_batch import coupling_rows, INPUT_FOLDER
from word_base import doc, table, sub, para, cite

dest = Path('Release')
dest.mkdir(exist_ok=True)
keys = ['C36R40', 'L5R40', 'U55R39']
names = ['36 throughout', '55 on 1–5', '55 throughout']
tab = {}
def sheet(n, title, note, heads, w, vals, fmt='', ht=22):
    assert all(len(row)==len(heads.split('|'))==len(w) for row in vals), n
    tab[n] = dict(title=title, note=note, heads=heads.split('|'), width=w, rows=vals, formats=fmt, ht=ht)

def save(n, fields, content):
    with (dest/(n+'.csv')).open('w', encoding='utf8', newline='') as fp:
        w = csv.writer(fp, lineterminator='\n')
        w.writerow(fields.split('|'))
        w.writerows(content)

receipts = [json.loads((root/INPUT_FOLDER/(k+'-receipt.json')).read_bytes()) for k in keys]
data = [coupling_rows(None, k) for k in keys]
by = [{r['object']:r for r in d} for d in data]
assert all(len(c)==100 for c in by)
summary = []
detail = []
for name, d, rec in zip(names, data, receipts):
    r = d[0]
    summary.append([name, r['object'], int(r['story'][5:]), r['bay'], r['governing_axis'], r['vu_kN'],
                    rec['proxy_mass_ratio']['X'], rec['proxy_mass_ratio']['Y'], None])
    detail.extend([[name, int(t['story'][5:]), t['bay'], t['object'], t['v_X_kN'], t['v_Y_kN'],
                    t['governing_axis'], t['vu_kN']] for t in d])
pairs = []
for x in by[0].values():
    ident = x['object']
    a, b, c = [m[ident]['vu_kN'] for m in by]
    assert all((m[ident]['story'],m[ident]['bay'])==(x['story'],x['bay']) for m in by)
    pairs.append([int(x['story'][5:]),x['bay'],ident,a,b,c,b/a-1,c/a-1,b/c-1])
pairs.sort()
assert Counter(p[0] for p in pairs)=={z:4 for z in range(1,26)}
band_count = sum(p[-1]<0 for p in pairs)
ratio = data[1][0]['vu_kN']/data[2][0]['vu_kN']-1
assert band_count==100 and all(d[0]['object']=='844' for d in data)
assert [round((q[0]['vu_kN']/data[0][0]['vu_kN']-1)*100,2) for q in data[1:]]==[2.80,3.72]
match = [row[:6]+[None]*3 for row in pairs]
note = 'All three cases use 100 beams, 32 physical supports, 96 modes and a 5% damped ULS input spectrum. Percentages compare unscaled CQC shear at the same opening.'
sheet('Peak shear', 'M5   /   Which coupling beam governs each plate case?',
      'Unscaled elastic CQC inputs only. Gravity loads removed. The last column compares each case maximum with the 36 mm control. Separate MRSM, ESM and nonlinear demands remain necessary.',
      'Plate mm|Beam|Storey|Bay|Axis|Peak kN|X mass|Y mass|vs control', [23,12,12,11,10,16,15,15,16], summary,
      'G:d H:p I:p J:r', 27)
sheet('Matched beams','100 matched openings   /   Maximum axis shear, kN', note,
      'Storey|Bay|Beam|36 mm|55 on 1–5|55 on all|Band vs 36|Full vs 36|Band vs full', [11,11,12,15,15,15,15,15,15],
      match, 'E:d F:d G:d H:r I:r J:r')
sheet('Both axes','Component shears   /   X and Y at each beam',
      'Each row gives one beam in one M5 model. The peak is the greater directional CQC value. These inputs exclude gravity, base shear scaling, P–Δ and accidental eccentricity.',
      'Plate mm|Storey|Bay|Beam|X kN|Y kN|Axis|Peak kN',[23,12,12,12,18,18,10,18],
      [r[:7]+[None] for r in detail], 'F:d G:d I:d')
sheet('Model IDs','Provenance   /   Matched M5 coupling inputs',
      'SHA-256 digests of the model, configuration and raw shear result. The verified inputs are stored in docs/validation/20261229_PLATE40.',
      'Case|Modes|Data|SHA-256',[18,11,19,78],
      [[a['study'],a['modes'],tag,a[key]] for a in receipts for key,tag in
       [('model_sha256','Model'),('config_sha256','Configuration'),('receipt_sha256','CQC input')]], '', 30)
save('M5_Openings','storey|bay|beam|C36_kN|L5_kN|U55_kN|L5_vs_C36|U55_vs_C36|L5_vs_U55',pairs)
save('M5_Axes','schedule_mm|storey|bay|beam|X_kN|Y_kN|axis|peak_kN',detail)
Path('tabs.json').write_text(json.dumps(tab,ensure_ascii=False),encoding='utf8')
doc.core_properties.title='Depth650 | M5 coupling-beam inputs'
doc.add_heading('M5 coupling beams and plate thickness',1)
para(f'At all {band_count} openings the lower five-storey band gave a smaller peak shear input than the full-height 55 mm plate. The largest difference in peak shear between those two models was {abs(min(p[-1] for p in pairs)):.2%} relative to the full-height value.','Matched comparison.')
table('Plate schedule, mm|Beam|Floor|Bay|Axis|Peak, kN',
      [row[:5]+[f'{row[5]:,.2f}'] for row in summary],[1.82,.92,.82,.82,.8,1.32],(1,5))
para(f'Beam 844 on storey 4 governed all three cases. Compared with the 36 mm control, peak shear rose 2.80% for the lower band and 3.72% for full-height 55 mm. Thickening only storeys 1–5 reduced the governing value by {abs(ratio):.2%} compared with 55 mm throughout. The lower band uses 51.42 m³ less steel. Above storey 5 the plate stays at 36 mm.')
sub('What the solver included')
para('Each M5 case used the same revised frame, 32 physical supports, a 600 mm gross wall and 100 unplated coupling beams. Each beam is 600 × 1,500 mm with a 2,000 mm clear span. The three models used distributed source mass and the same ULS parameters.')
table('Plate schedule, mm|Modes|Effective mass X|Effective mass Y',
      [[row[0],96,f'{row[6]:.3%}',f'{row[7]:.3%}'] for row in summary],[1.8,.9,1.9,1.9],(1,2,3))
para('The dedicated model removes gravity loads, solves 96 modal static cases and combines them by complete quadratic combination (CQC) in each axis. The table reports the larger axis result at each governing opening.')
sub('Use in the thesis')
para('Carry the lower band forward as the first comparison case. These values supply the coupling-beam model. They exclude gravity shear, base-shear scaling, P–Δ and accidental eccentricity. Review the scaled MRSM demands independently and recover concurrent concrete and plate shear in nonlinear histories. The original M5 Gorkha XY whole-pier exceedance remains open.')
para('The workbook lists all 300 pairs of axis shears and compares each opening with its matching control. The identity sheet links each result to its model and configuration.','Evidence.',True)
cite([('NBC 105:2025, §7  •  modal response spectrum analysis','https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf')])
doc.save(dest/'Depth650_M5_Coupling_40.docx')
print('Control, lower band and full peaks', [row[5] for row in summary])

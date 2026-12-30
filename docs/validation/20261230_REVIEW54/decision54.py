"""Read only exchange and decision list. [REF docs/source/docs/validation/20261230_REVIEW54/decision54.py.md]"""
from pathlib import Path
import csv
import io

repo = Path(__file__).resolve().parents[3]
q = repo.parent/'outputs/Study54/Review'
rev = repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050'


def get(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def put(name,keys,rows):
    buf = io.StringIO(newline='')
    w = csv.writer(buf,lineterminator='\n')
    w.writerow(keys)
    w.writerows(rows)
    p = q/(name+'54.csv')
    if p.exists():
        if p.read_bytes()!=buf.getvalue().encode('utf8'):
            raise ValueError(name)
    else:
        p.write_text(buf.getvalue(),encoding='utf8',newline='\n')


options = []
schedule = get(q/'AxialSchedule54.csv')
for i,(lo,hi) in enumerate([(1,5),(6,12),(13,14),(15,25)],1):
    group = schedule[lo-1:hi]
    size,bars,fc = {(int(float(x['size_mm'])),x['bars'],int(float(x['fck_MPa']))) for x in group}.pop()
    peak = lambda key: max(float(x[key]) for x in group)
    options.append([f'C{i}','Column',f'{lo}–{hi}',f'{size} square · M{fc} · {bars}Ø40',
                    f"Axial {peak('ref040_plus'):.5f} · PMM {peak('pmm_002_plus'):.5f}",
                    'Open · fixed actions only'])
options += [
    ['B1','Brace','13 / 25','CHS 482.6 × 21 where fitted','T 0.93731 · C 0.96532','Open · proposed diameter'],
    ['R1','Other beams','1–25','650 × 1050 typical · T1 transitions','Keep S12 · depth margin 0 mm','Keep comparison geometry'],
    ['R2','Receiver','13 / 25','Steel box 950 × 1150 · fl 90 web 60','Zero residual · 0.93323 · 56 seats','Open · revised load path'],
    ['H1','RC coupling','1–25','600 × 1500 · clear 2000','M2 hinge 0.19275 · shear 1.14945','Open · baseline only'],
    ['H2','Steel coupling','1–25','I 1200 × 360 × 30 × 75','Section 0.97953 · seat 1.48609','Open · cannot embed'],
    ['W1','Composite wall','1–25','600 gross · shared nodes','3200 RC and steel pairs per model','Open · ideal bond'],
    ['W2','Plate option','1–7','80/70/65/55/55/40/40 · 36 above','Fixed actions 0.99188 with allowance','Open · installed peak 1.64333'],
    ['F1','FVD','13 / 25','Cd 5200 · α 0.4 · K 362478 kN/m','M2/4/6 · 20/20/40 · same Cd','Open · response coverage']]
put('Decision',['id','member','level','option','check','status'],options)
old = get(rev/'REVIEW_53/Exchange53.csv')
assert len(set((x['model'],x['guid']) for x in old))==len(old)==14488
refs = {'B1':'B1','B3':'R1','R1':'R2','W1':'W1','W2':'W2','H1':'H1 / H2','F1':'F1'}
links = []
for x in old:
    key = x['review']
    if key.startswith('C'):
        s = int(x['storey'])
        new = 'C1' if s<=5 else 'C2' if s<=12 else 'C3' if s<=14 else 'C4'
    else:
        new = refs[key]
    links.append([x[k] for k in ('model','storey','tag','guid','coupling_recorder')]+[new])
put('Exchange',['model','storey','tag','guid','coupling_recorder','review54'],links)
put('Sources',['reference','section','role','url'],[
    ['Roeder et al. 2019','AISC FRR 2019-08 pp. 12, 44–49','Chevron beam yielding and axial action. No residual credit here.',
     'https://www.aisc.org/globalassets/aisc/research-library/190005_chevron-cbfs-roeder/aisc-frr-2019-08.pdf'],
    ['ANSI/AISC 341-22','H4–H6, H5-1M','Comparison for expected transfer and embedment.',
     'https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=176'],
    ['AISC 360','Chapters E, F, G, H','Steel member comparisons. See the individual method notes for editions.',
     'https://www.aisc.org/aisc/publications/current-standards/aisc-360'],
    ['NBC 105:2025','Annex A §§4.1–4.2','RC geometry, ties and ductile member provisions.',
     'https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=87'],
    ['BIS, IS 16700:2023','Annex C','High strength concrete calibration and verification.',
     'https://www.services.bis.gov.in/tmp/CED20920094_14092023_1.pdf#page=30'],
    *[['OpenSeesPy',name,role,'https://openseespydoc.readthedocs.io/en/latest/src/'+name+'.html']
      for name,role in [('J2Plasticity','Isotropic J2 law'),('ViscousDamper','Damper response'),
                        ('eleResponse','Response at the current state'),('elementRecorder','Committed state histories')]],
    *[['OpenSees',name,role,'https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/'+name+'.html']
      for name,role in [('ASDShellQ4','Section and material queries'),('E_SFI_MVLEM_3D','RC panel response')]],
    ['Project records','Reviews 51–53','Archived windows, paired action checks, schedules and IFC identifiers.',
     'https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/43698f1d4163580a0b3452ab86aaf482f15aed47/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050']])

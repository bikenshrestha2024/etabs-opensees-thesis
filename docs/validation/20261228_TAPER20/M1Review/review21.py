"""Append the M1 findings to the reviewed 17-window report."""
import os
from pathlib import Path
here=Path(__file__).resolve().parent
os.chdir(here)
original=(here.parent/'LP12_work/doc20.py').read_text(encoding='utf8')
s=original.split("doc.save(")[0].replace('Further checks remain open.','See the M1 review on page 6.').replace('The 1.0 response is pending.', 'The 1.0 XY trial reached transient analysis after a separate runtime restart. YX follows XY.')
exec(compile(s,'doc20.py','exec'))
pg('Taper17 M1 and the brace load path')
para('M1 cleared the reviewed elastic strength and drift screens. Beam 402 has only 0.025% headroom in its shear links. The brace receiver and independent frame also merit review before any nonlinear trial.')
table('Response|ULS X|ULS Y|SLS X|SLS Y',[
['Modal mass, %','93.9078','90.1544','94.1433','93.1794'],
['ESM drift, %','0.0000','1.0404','0.1295','0.1877'],
['MRSM drift, %','0.5482','0.6553','0.1079','0.1324'],
['Scaled shear, kN','30,923','28,567','29,383','23,802']
],[2.1,1.1,1.1,1.1,1.1],(1,2,3,4))
para('Gravity reactions balanced 354,096.82 kN across 32 supports. The initial P–Δ factors were 1.0114 in X and 1.0139 in Y. The loaded spectra used 48 modes. The ESM ULS values serve as comparisons. Independent first-order action sets govern the member checks below.',small=True)
sub('Governing member ratios')
table('Check|ESM ULS|MRSM ULS|MRSM location',[
['Beam flexure and torsion','0.9463','0.8434','1106 end, floor 19'],
['Column P–M–M','0.6219','0.5561','97, floor 4'],
['RC wall envelope','0.8512','0.8474','X12, floor 5'],
['Tapered plate estimate','0.4185','0.4036','X6, floor 1'],
['Coupling diagonal steel','0.9752','0.9552','X12, floor 4'],
['CHS 406.4 × 20','0.8009','0.6433','1366, floor 13']
],[2.12,1.02,1.13,2.23],(1,2))
para('At floor 14, reducing the spacing of four-leg Ø16 links from 250 to 200 mm lowers beam 402’s middle-zone ratio from 0.999750 to 0.799800 at fixed forces. At floor 13, the 4,602 kN inverted V imbalance gives beam 303 a mechanism ratio of 0.989746.')
para('The independent frame peaks at 0.990184 in beam 623. The minimum nonroof column-to-beam strength ratio is 1.358827 against 1.2. The two floor 20 ends reach 0.877559 with 3Ø40. Four Ø40 bars at 300 mm middle link spacing would exceed the link screen.',small=True)
para('Check the short piers as part of their coupled wall lines. Verify plate transfer and buckling, cage anchorage and gusset forces. The elastic plate estimates assume compatibility. M1 has no FVDs. No revised section has been adopted.',small=True)
cite([('Taper17 evidence',data+'M1Review'),('NBC 105',nbc)])
import csv
rows=list(csv.DictReader(Path('v20/Taper17_Periods.csv').open(encoding='utf-8-sig')))
ratio,=[float(x['drift_pct']) for x in rows if (x['layout'],x['state'],x['axis'])==('M1','ULS','X')]
for p in doc.tables[-2].cell(2,1).paragraphs:
    for r in p.runs:r.text=r.text.replace('0.0000',f'{ratio:.4f}')
doc.save('v20/Depth650_M0-M6_ESM_MRSM_NLTHA_Taper17_FVD_2026-12-28.docx')

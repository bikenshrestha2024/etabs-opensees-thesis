from pathlib import Path
import os,csv
root=Path(__file__).resolve().parent
os.chdir(root)
def read(f):
    with Path(f+'.csv').open(encoding='utf-8-sig',newline='') as file:return list(csv.DictReader(file))
resp=read('Progress/Response')
frames=read('Progress/Frame')
periods=read('Progress/Periods')
methods=read('Progress/Methods')
checks=read('Progress/MethodChecks')
assert len(resp)==19 and len(frames)==5
src=(root.parent/'LP12_work/doc20.py').read_text(encoding='utf8').split("pg('Which checks exceed their limits?')")[0]
exec(src.replace('28 DEC 2026','29 DEC 2026').replace('17 P36 windows','19 P36 windows').replace('Which checks exceed their limits?','Which results need review?'))
pg('Which results need review?')
para('Keep the P36 queue unchanged. Five Taper17 layouts have completed their elastic checks. Three comparisons require follow-up. No Taper17 nonlinear window has been verified.','Decision.')
sub('Taper17 by method')
table('Case and method|Peak ratio|Location and interpretation',[
['M0 · ESM ULS','1.000354','Floor 20, beam 298 END and 306 START. Review local bar and link changes at both wall nodes.'],
['M5 · ESM ULS','1.002185','Four floor 4 coupling beams. The bound combines separate force peaks. The largest signed ratio is 0.986192.'],
['M6 · ESM SLS','1.002544','Floor 6, beam ends 795 END, 798 START, 799 START and 802 END. This is a service force sensitivity.'],
['M6 · MRSM ULS','0.838381','Peak beam flexure and torsion screen. The governing coupling diagonal ratio is 0.944019.'],
['M6 · frame 25%','0.994684','Beam 623 START on floor 8 controls the independent frame with P–Δ.'],
['M6 · links','0.999947','Beam 536 middle zone at 67.8 m. Four Ø16 legs at 200 mm in place of 250 mm give 0.799957 at unchanged force.']
],[1.55,.88,4.07],(1,))
para('The five layouts have 108 ratios within strength screens, 179 within references and three above references. Each row is a governing check and may cover several locations. The links are a separate check.')
sub('P36 completed windows')
para('The 19 short windows contain 361 checks within their screen, 213 above reference, 90 within reference, six missing and 19 inapplicable. First yield and RC-only comparisons cannot establish ultimate component capacity. Review the force path and deformation limits before sizing.')
para('Use the P36 sheets for the running design. Use Taper methods, Taper drift and Taper frame for the alternative. The independent 25% frame check is distinct from the force share carried by an intact frame.',small=True)
cite([('NBC 105:2025',nbc),('PEER tall building guidelines',peer),('ASCE 7-22',asce),('AISC 341-22',aisc)])
pg('Taper17 across five layouts')
para('Each layout has 13 completed stages. Gravity reactions balance the applied loads. The static check uses the model’s own Rayleigh period and cap. The empirical period is common for the same wall geometry and direction. The 99.6 m tower uses ULS ESM here for comparison.')
def pval(k,s,a):
 return next(r for r in periods if (r['layout'],r['state'],r['axis'])==(k,s,a))
def pair(k,s,v):return ' / '.join(f"{float(pval(k,s,a)[v]):.4f}" for a in 'XY')
table('Case|Gravity kN|ULS Rayleigh s|ULS drift %|SLS drift %|Min mass %',
[[k,f"{float(r['gravity_kN']):,.0f}",pair(k,'ULS','rayleigh_s'),pair(k,'ULS','peak_MRSM_drift_pct'),pair(k,'SLS','peak_MRSM_drift_pct'),f"{min(float(u['mass_pct'])for u in periods if u['layout']==k):.3f}"]for r in frames for k in [r['layout']]],[.47,.86,1.39,1.42,1.42,.94],(1,2,3,4,5),10)
para('Drift values are MRSM peaks in X / Y. Minimum modal mass includes both directions and limit states. The minimum is checked before rounding.',small=True)
sub('Where reserve is smallest')
table('Case|Frame 25%|Min SCWB|Link use|Beam zone|Initial P–Δ X / Y',[[r['layout'],f"{float(r['frame25']):.6f}",f"{float(r['scwb']):.4f}",f"{float(r['links']):.6f}",r['link_zone'].lower(),f"{float(r['PdeltaX']):.4f} / {float(r['PdeltaY']):.4f}"]for r in frames],[.5,1,.93,.88,1.39,1.8],(1,2,3,5))
para('The strong column / weak beam strength ratio has a lower target of 1.2. Beam link utilization is close to 1 in every layout. At M6’s floor 20 ends, four Ø40 bars per face with 300 mm middle links increase link use to 1.1261. Reducing pitch to 250 mm gives 0.9384. These options do not address floor 6.')
sub('Wall and outrigger force path')
para('M6 includes 36 inverted V brace pairs and 20 damper pairs. Each leg spans 3.0 m horizontally and rises 3.8 m. The ULS spectrum screens reach 0.5667 for CHS and 0.8656 for the RC wall. Plate compatibility reaches 0.4054. Connection transfer and anchorage remain open. No static damper force is credited.')
pg('Why four M6 wall ends exceed unity')
para('The difference comes from the moment allowance. At floor 6, the largest signed service force ratio is 0.954836 before any allowance. The bar selector multiplies bending moment by 1.005. The trial review uses 1.05. Torsion stays unchanged. Retain both values until the allowance is resolved.')
ends=read('M6/Ends/Governing')
table('Beam end|Node|Moment kNm|Raw use|With 1.005|With 1.05',[[r['beam']+' '+r['zone'],r['node'],f"{float(r['My_kNm']):,.2f}"]+[f"{float(r[k]):.6f}" for k in ('raw','selector_1p005','review_1p05')]for r in ends],[1.12,.56,1.3,1.08,1.22,1.22],(1,2,3,4,5))
para('The signed combinations reproduce all four flags. The review allowance belongs to the study. It does not constitute an independent code limit. The service drift and ULS member checks remain separate.',small=True)
sub('Reinforcement trials at fixed forces')
trials=read('M6/Ends/Trial')
table('Bars per face|Pitch mm|Clear mm|Flexure|Local links|Beam flags',[[r['trial'].split('-')[0].replace('D','Ø'),r['end_mm']+' / '+r['middle_mm'],f"{float(r['clear_mm']):.1f}",f"{float(r['local_flex']):.6f}",f"{float(r['local_links']):.6f}",r['beam_over']]for r in trials],[1.15,1.04,.88,1.12,1.2,1.11],(1,2,3,4,5))
para('Pitch shows end / middle zones with four Ø10 legs and six Ø12 legs respectively. The counts cover all beam zones in the 41 saved actions. These are numerical trials on the M6 model.',small=True)
para('Seven Ø32 bars per face at the four affected ends, with end links at 75 mm and middle links at 175 mm, warrant a detailing check. The same bars at the original pitches drive link use to 1.0432. Check bar development, confinement, bend geometry, plate interface and congestion at each wall before any rerun.')
para('The minimum column joint ratio stays at 1.9403 because these ends meet walls. A separate link check at beam 536 still governs the building.',small=True)
pg('Coupling beams and Gorkha records')
sub('Why the M5 bound crosses 1')
para('At floor 4 the X6 and X12 wall lines have two openings each, at 8–10 m and 14–16 m. The 10Ø36 diagonal groups require review. A signed combination keeps the axial force, shear and moment together at the same cut. The independent envelope can pair peaks from different load cases.')
table('M5 floor 4|ESM bound|ESM signed|MRSM bound|What changes',[
['10Ø36','1.002185','0.986192','0.980393','27.1° original detail'],
['14Ø32','0.981448','0.965568','0.960250','24.5° fixed-force trial']
],[1.05,1.02,1.05,1.15,2.23],(1,2,3))
para('The trial leaves 0.75 mm of nominal spare clearance per side beyond a 32 mm gap. Hoop utilization changes from 0.698 for the whole cage to 1.280 for a square subgroup assumption. The trial needs a three-dimensional detailing and confinement review. No reinforcement change was applied.')
sub('P36 · Gorkha XY · 41.785–49.285 s')
g=[r for r in resp if r['motion']=='Gorkha' and r['direction']=='XY']
assert len(g)==4
def two(r,x,y,fmt):return ' / '.join(format(float(r[k]),fmt)for k in (x,y))
table('Case|Edge drift %|Roof mm|Base shear kN|FVD kN / mm',[[r['layout'],two(r,'edge_X','edge_Y','.4f'),two(r,'roof_X','roof_Y','.1f'),two(r,'Vx','Vy',',.0f'),two(r,'force','stroke','.2f') if r['force']else 'No device'] for r in g],[.48,1.5,1.36,1.8,1.36],(1,2,3,4),10)
para('X / Y peaks need not coincide. M2 force and stroke peaks occur on different legs. M2 peak Y drift is slightly lower than M1 while roof Y displacement is higher. These windows alone cannot determine an optimal damper coefficient.',small=True)
para('M2 beam 458 reaches 3.878% strain and M3 beam 287 reaches 3.661%. The ratios to first yield are 14.10 and 13.31. The sampled plate interaction references reach 1.736 and 1.756. Check simultaneous forces, cyclic strain and transfer before adopting a change.')
para('Repeat Loma Prieta XY M0–M5 for shear-only plate data. Loma Prieta YX M0 and Gorkha YX M0 have three components. Preserve all original records. Full Northridge remains on hold.',small=True)
doc.save('v20/Depth650_Progress.docx')

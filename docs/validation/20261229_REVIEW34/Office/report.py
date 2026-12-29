from pathlib import Path
import csv,json
from collections import Counter
from word_base import doc,pg,sub,para,table,cite
dest=Path('Release')
def rows(n):
 with (dest/(n+'.csv')).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def num(x):return float(x) if x!='' else None
def vals(r,names):return [num(r[k]) for k in names.split()]
tabs={}
def sheet(n,title,note,heads,w,values,fmt='',ht=24):
 assert all(len(row)==len(heads.split('|'))==len(w) for row in values),n
 tabs[n]=dict(title=title,note=note,heads=heads.split('|'),width=w,rows=values,formats=fmt,ht=ht)
w=rows('Response');chi=rows('ChiChi');n=len(w);p=rows('Preview50')
m=rows('PreviewMRSM');ems=rows('PreviewESM');new=rows('ChannelAudit')
a=rows('ReviewChecks');screen=[r for r in a if r['method']=='NLTHA'];stats=Counter((r['role'],r['status'])for r in screen)
assert len(new)==n-33 and len(m)==12 and len(ems)==2
bad=[r for r in screen if r['status']=='OVER']
assert len(bad)==1 and bad[0]['run'].startswith('M5_Gorkha_XY')
def ordered(rs):return sorted(rs,key=lambda r:(r['direction'],r['layout']))
count=len(rows('Sizing'));f=[r for r in rows('Summary')if r['trial']=='F']
sheet('Findings','Seismic sizing review    /    M3 ULS and Chi-Chi histories',
 '29 December 2026    •    Review 34    •    Short ULS windows on P36 and independent Preview50 spectra. Model changes still require new analysis.',
 'Study|Scope|Finding|Disposition',[18,22,51,53],[
 ['P36',f'{n} windows',f'{n*375:,} wall sections across completed histories. Eight early windows have fewer than six plate channels.','Use Windows for recorder gaps and Locations for plate interaction peaks.'],
 ['Preview50','M3 ULS','96 modes captured 94.89% in X and 93.22% in Y. Independent MRSM peak drift was 0.647% in Y.','Force scale and drift scale were checked separately. ESM serves as a comparison at ULS.'],
 ['P36','M5 Gorkha XY','Whole-pier shear screen exceeded at storey 2. D/C 1.051821.','Recover simultaneous signed forces at every accepted step in a matched model.'],
 ['Plate','Fixed forces','The assumed 345 MPa tapered plate comparison still has upper bounds above 1.','Separate sampled interaction, upper bounds and actual reruns. Verify the steel grade by thickness.'],
 ['Trial F','6 of 7 layouts','Zero flags on the available frame comparisons using unchanged Preview50 actions. M2 beam 310 reaches 0.999856.','M3 links reach 0.998140. M4 needs replay. Recheck all layouts under their own Trial F mass and stiffness.'],
 ['Matched tests','14 held','The preflight now checks motion data and coupling receipts against each target.','Confirm cages and load transfer. Validate recorder coverage, devices and resource availability before M5.'],
 ['Studio',f'{count:,} sizing rows',f'{len(a):,} member checks split by method. The 2.691470 bar fallback stays excluded.','A first-yield multiple requires deformation review. A missing value cannot pass.']
 ],ht=51)
sheet('Chi-Chi','P36    /    Chi-Chi, 34.875 to 38.875 s',
 'All values are window peaks. XY and YX identify the orientation. Force and travel are device maxima. Work sums the recorded force–displacement loops over the installed devices.',
 'Case|Dir.|Drift X|Drift Y|Roof X mm|Roof Y mm|Vx kN|Vy kN|Pier D/C|FVDs|Force kN|Travel mm|Work kJ',
 [10,8,11,11,12,12,13,13,13,8,12,12,12],[[r['layout'],r['direction'],float(r['edge_X'])/100,float(r['edge_Y'])/100,*vals(r,'roof_X roof_Y Vx Vy pier devices force stroke work_kJ')]for r in ordered(chi)],'D:p E:p F:m G:m H:i I:i J:u L:m M:d N:m')
sheet('M3 spectrum','Preview50    /    M3 independent ULS and SLS spectra',
 'Six cases per state with 96 modes. The force multiplier applies to raw base shear. Displacement scale is 1.0. The final column recomputes drift use against the project comparison.',
 'Case|Raw kN|ESM kN|Force factor|Scaled kN|Disp. factor|Peak floor|Roof mm|Drift|Limit|Drift use',
 [19,15,15,15,15,13,12,13,12,12,13],[[r['state']+' '+r['case'],*vals(r,'raw_kN ESM_kN force_scale scaled_kN displacement_scale storey roof_mm drift limit'),None]for r in m],'C:m D:m E:u F:m G:d I:m J:p K:p L:u')
sheet('M3 static','Preview50    /    M3 static comparison at ULS',
 'The source flags ULS ESM as ineligible for standalone use. The Y period was limited to 1.25 times the empirical period. Values apply to the source layout.',
 'Axis|Empirical s|Rayleigh s|Used s|ESM kN|Peak floor|Drift|P–Δ factor|Max theta|Standalone',
 [12,15,15,14,16,14,14,15,15,19],[[r['axis'],*vals(r,'empirical_s rayleigh_s used_s ESM_kN storey drift Pdelta_at_peak theta_max'),'No']for r in ems], 'C:u D:u E:u F:m H:p I:u J:u')
sheet('Windows','P36    /    Reviewed nonlinear windows',
 'The governing screen uses project criteria. Reference exceedances and missing data are counted separately. Eight earlier windows require a repeat for complete plate coverage.',
 'Event|Case|Dir.|Part|Start s|Span s|Steps|Screen D/C|Above ref.|Missing|Recorder note',
 [20,9,9,8,12,11,12,15,12,11,37],[[r['motion'],r['layout'],r['direction'],*vals(r,'part start_s length_s steps screen above_ref missing'),r['note']]for r in w],'F:d G:d I:u',32)
t={r['run']:r for r in rows('WallSensitivity')if r['profile']=='third50'and r['assumed_MPa']=='345'}
u={r['run']:r for r in rows('WindowBounds')}
sheet('Plate','P36 actions    /    Screen, simultaneous sample and upper bound',
 'The taper uses 55, 55, 50, 45 and 40 mm, then 36 mm. Values at 345 MPa and the 335 MPa sensitivity use unchanged actions. Component peaks can occur at different times and locations.',
 'Event|Case|Dir.|P36 pier D/C|P36 sample|Taper sample|Bound 345|Bound 335|Taper sample location',
 [18,10,10,15,15,15,15,15,37],[[r['motion'],r['layout'],r['direction'],num(r['screen']),num(r['p36']),num(t.get(r['run'],{}).get('peak','')),*vals(u[r['run']],'bound_345 bound_335'),t.get(r['run'],{}).get('cut','Shear only')]for r in rows('WallTrial')],'E:u F:u G:u H:u I:u',32)
sheet('Trace','Chi-Chi    /    Signed force balance at the governing pier',
 'The sample is tied to the recorded time. The all-step peak can occur between samples. Residual includes RC and any links. The last column checks total less plate and residual in kN.',
 'Case|Dir.|Pier|Floor|Sample s|Peak s|Total kN|Plate kN|Residual kN|Balance kN',
 [9,9,29,11,13,13,16,16,16,15],[[r['layout'],r['direction'],r['pier'],*vals(r,'storey record_s all_step_record_s total_kN plate_kN residual_kN'),None]for r in ordered(rows('CompositeWindows'))if r['earthquake']=='Chi-Chi'],'F:u G:u H:d I:d J:d K:u')
sheet('Trial F','Receiver beams    /    Fixed Preview50 forces only',
 'Ratios are per criterion. Column to beam is a minimum strength ratio and follows the opposite convention. No Trial F force reanalysis has run. Empty fields indicate pending or absent checks.',
 'Case|Flags|Flexure|Mechanism|Stress|Links|Column|Min. column to beam|Brace|State',
 [11,10,15,15,14,14,14,18,14,22],sorted([[r['layout'],*vals(r,'flags flexure mechanism stress links column min_SCWB brace'),r['result']] for r in sorted(f,key=lambda r:r['layout'])]+[[k]+[None]*8+['Awaiting replay']for k in ('M4',)]),'D:u E:u F:u G:u H:u I:u J:u',32)
sheet('M3 walls','M3    /    450 ULS wall face envelopes',
 'Signed modal summation precedes CQC. Independent peaks of axial force, in-plane shear and bending moment must not be combined into one simultaneous action tuple.',
 'Floor|Line|Face|Z m|Steel mm|Net RC m²|Plate m²|N kN|V kN|M kNm|Shear case',
 [11,11,13,10,11,12,12,15,15,16,17],[[int(r['storey']),r['line'],r['cut'],*vals(r,'z_m plate_mm net_RC_m2 steel_m2 N_kN V_in_kN M_in_kNm'),r['V_in_kN_case']]for r in rows('M3_WallCuts')],'E:m G:d H:d I:m J:m K:m',19)
sheet('Coverage','New Chi-Chi windows    /    Recorder validation',
 'At each of 375 cuts, 12 signed sampled channels were checked for finite values and a shared time base. Eight component envelopes were available for comparison with the accepted steps.',
 'Case|Dir.|Cuts|Samples|States|Channels|Extrema|Max step s|Missing total force envelopes',
 [11,10,12,14,14,14,12,15,36],[[r['run'][:2],r['run'].split('_')[2],*vals(r,'cuts samples states sample_channels checked_envelopes max_dt_s'),r['missing_total']]for r in new],'I:u')
ex=[z for z in rows('WallCuts') if z['schedule']=='p36' and float(z['interaction'])>1]
sheet('Locations','P36    /    Where sampled in-plane interaction exceeds 1',
 'One peak per flagged cut, using concurrent plate actions at the time shown. These are comparison values. The whole-pier shear screen is reported separately.',
 'Event|Case|Dir.|Floor|Pier and height|Time s|N kN|M kNm|V kN|Interaction',
 [18,10,10,10,34,13,14,15,14,16],[[r['motion'],r['layout'],r['direction'],int(r['storey']),r['cut'],*vals(r,'record_s axial_kN moment_kNm shear_kN interaction')] for r in sorted(ex,key=lambda z:-float(z['interaction']))],'G:u H:m I:m J:m K:u',24)
Path('tabs.json').write_text(json.dumps(tabs,allow_nan=False),encoding='utf8')
pg('Chi-Chi histories and the M3 spectrum')
para(f'Across {n} completed P36 windows, the only project screen above unity remains M5 Gorkha XY at storey 2. The whole-pier ratio is 1.051821. The Trial F models have no matched nonlinear results yet.', 'Decision • Keep Trial F separate.')
sub('Chi-Chi  |  P36, ULS, 34.875–38.875 s')
table('Case|Dir.|X drift|Y drift|Roof X mm|Roof Y mm|Pier D/C',[[r['layout'],r['direction'],f"{float(r['edge_X']):.3f}%",f"{float(r['edge_Y']):.3f}%",f"{float(r['roof_X']):.1f}",f"{float(r['roof_Y']):.1f}",f"{float(r['pier']):.4f}"]for r in ordered(chi)],[.62,.51,.8,.8,1.33,1.33,1.11],(2,3,4,5,6))
para('The two drift columns report peak floor-edge drift. Roof displacement and pier demand can peak at different times. Each row covers a four-second interval.',small=True)
m6=next(r for r in chi if r['layout']=='M6'and r['direction']=='XY')
para('M6 recorded 1,813 kN peak force and 17.10 mm peak travel among 40 devices. Their total signed force–displacement work was 1,385 kJ. Compared with M5, peak M6 drift fell by 2.61% X and 2.29% Y while roof movements grew by 4.96% X and 1.01% Y. A controlled comparison with the same mass, stiffness and records is needed to isolate damping effectiveness.', 'Damper response.')
sub('Preview50  |  M3 independent ULS results')
table('Axis|Mass|ESM drift|MRSM drift|Peak floor¹|Base kN¹',[[e['axis'],f"{float(q['mass_percent']):.2f}%",f"{float(e['drift']):.3%}",f"{float(z['drift']):.3%}",z['storey'],f"{float(z['scaled_kN']):,.0f}"]for e,q in zip(ems,rows('PreviewModal'))for z in [max((v for v in m if v['state']=='ULS' and v['case'].startswith(e['axis'])),key=lambda v:float(v['drift']))]],[.6,.94,1.12,1.33,1.2,1.31],(1,2,3,4,5))
para('¹ Governing independent MRSM drift case per axis. The model uses 96 modes. Force multipliers of 1.270 and 1.421 brought the base shears to the ESM references. The displacement multiplier stayed at 1.0. All 13 stages finished. SLS drift peaked at 0.108% X and 0.132% Y. ULS ESM is a comparison only.',small=True)
pg('What still controls the sizing')
sub('Signed force recovery')
para(f'The four new Chi-Chi windows each have 201 synchronized samples at 375 cuts. All twelve recorded components are finite. The eight available all-step component envelopes contain those samples. Four whole-section envelopes are unavailable. M1 Chi-Chi YX reached 1.753 at X12_Z0-2.5_X6-8, base cut, at 37.735 s. The separate pier screen reached 0.679.', 'Recorder check.')
para('At the M5 Gorkha XY peak of 47.4575 s, the recorder saved the total shear without the simultaneous signed component set. Both adjacent sampled plate interactions exceed unity. The 55 mm recheck of 0.68846 at that cut keeps the original force fixed and cannot clear the changed wall.')
sub('How to read the member table')
table('Result|Count|Interpretation',[[label,str(stats[role,status]),note]for label,role,status,note in [
 ('Above screen','Screen','OVER','Investigate the controlling Gorkha wall cut.'),
 ('Within screen','Screen','WITHIN','Applies only to this criterion and interval.'),
 ('Above reference','Comparison','REVIEW','Review yielding or other comparison.'),
 ('At or below reference','Comparison','WITHIN','Does not prove ultimate capacity.'),
 ('Missing','Coverage','NO DATA','Includes excluded RC bar extrapolations.'),
 ('Absent','Coverage','N/A','The item is absent from that layout.')]], [1.84,.72,3.94],(1,))
para(f'Counts cover {len(screen):,} nonlinear checks. The workbook and CSV tables separate them from the 491 gravity, ESM, MRSM and frame checks. The six shear-only and two partial plate windows still need repeat recording.',small=True)
sub('Trial F  |  Before the first matched test')
para('M0, M1, M2, M3, M5 and M6 cleared the available fixed-force frame checks. Beam 310 in M2 reaches 0.999856. M3 beam 402 reaches 0.998140 in links. M4 awaits replay. Resolve bar interference and anchorage, verify the independent frame and wall load paths and bind the revised cages to the nonlinear model.')
para('Keep all fourteen jobs held pending these checks. The motion and coupling checks now verify receipt contents. M5 Gorkha XY is the first planned match. The active queue is unchanged.',small=True)
cite([('Review 33 and force audit','https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/df914bc1bb087675dc8443070ca6fd4d05b1eeb2/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_33'),('Review 34 data','https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_34')])
doc.save(dest/'Depth650_Review_34.docx')

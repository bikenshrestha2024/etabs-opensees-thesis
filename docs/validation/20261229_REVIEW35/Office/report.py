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
m=rows('PreviewMRSM');ems=[r for r in rows('PreviewESM')if r['state']=='ULS'];new=rows('ChannelAudit')
a=rows('ReviewChecks');screen=[r for r in a if r['method']=='NLTHA'];stats=Counter((r['role'],r['status'])for r in screen)
assert len(new)==n-33 and len(m)==12 and len(ems)==2
bad=[r for r in screen if r['status']=='OVER']
assert len(bad)==1 and bad[0]['run'].startswith('M5_Gorkha_XY')
def ordered(rs):return sorted(rs,key=lambda r:(r['direction'],r['layout']))
count=len(rows('Sizing'));f=[r for r in rows('Summary')if r['trial']=='F']
sheet('Findings','Seismic sizing review    /    M4 ULS and Chi-Chi histories',
 '29 December 2026    •    Review 35    •    Short ULS windows on P36 and independent Preview50 spectra. Model changes still require new analysis.',
 'Study|Scope|Finding|Disposition',[18,22,51,53],[
 ['P36',f'{n} windows',f'{n*375:,} wall sections across completed histories. Eight early windows have fewer than six plate channels.','Use Windows for recorder gaps and Locations for plate interaction peaks.'],
 ['Preview50','M4 ULS','96 modes captured 95.24% in X and 93.16% in Y. Independent MRSM peak drift was 0.663% in Y.','Force scale and drift scale were checked separately. ESM serves as a comparison at ULS.'],
 ['P36','M5 Gorkha XY','Whole-pier shear screen exceeded at storey 2. D/C 1.051821.','Recover simultaneous signed forces at every accepted step in a matched model.'],
 ['Plate','Fixed forces','The assumed 345 MPa tapered plate comparison still has upper bounds above 1.','Separate sampled interaction, upper bounds and actual reruns. Verify the steel grade by thickness.'],
 ['Trial F','7 of 7 layouts','Zero flags on the available frame comparisons using unchanged Preview50 actions. M2 beam 310 reaches 0.999856.','M1 links reach 0.999804. Recheck all layouts under their own Trial F mass and stiffness.'],
 ['Matched tests','14 held','54 joints need review. See Joint review for beam IDs, gaps and locations.','Confirm cages and load transfer. Validate recorder coverage, devices and resource availability before M5.'],
 ['Studio',f'{count:,} sizing rows',f'{len(a):,} member checks split by method. The 2.691470 bar fallback stays excluded.','A first-yield multiple requires deformation review. A missing value cannot pass.']
 ],ht=51)
sheet('Chi-Chi','P36    /    Chi-Chi, 34.875 to 38.875 s',
 'All values are window peaks. XY and YX identify the orientation. Force and travel are device maxima. Work sums the recorded force–displacement loops over the installed devices.',
 'Case|Dir.|Drift X|Drift Y|Roof X mm|Roof Y mm|Vx kN|Vy kN|Pier D/C|FVDs|Force kN|Travel mm|Work kJ',
 [10,8,11,11,12,12,13,13,13,8,12,12,12],[[r['layout'],r['direction'],float(r['edge_X'])/100,float(r['edge_Y'])/100,*vals(r,'roof_X roof_Y Vx Vy pier devices force stroke work_kJ')]for r in ordered(chi)],'D:p E:p F:m G:m H:i I:i J:u L:m M:d N:m')
sheet('M4 spectrum','Preview50    /    M4 independent ULS and SLS spectra',
 'Six cases per state with 96 modes. The force multiplier applies to raw base shear. Displacement scale is 1.0. The final column recomputes drift use against the project comparison.',
 'Case|Raw kN|ESM kN|Force factor|Scaled kN|Disp. factor|Peak floor|Roof mm|Drift|Limit|Drift use',
 [19,15,15,15,15,13,12,13,12,12,13],[[r['state']+' '+r['case'],*vals(r,'raw_kN ESM_kN force_scale scaled_kN displacement_scale storey roof_mm drift limit'),None]for r in m],'C:m D:m E:u F:m G:d I:m J:p K:p L:u')
sheet('M4 static','Preview50    /    M4 static comparison at ULS',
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
 [11,10,15,15,14,14,14,18,14,22],sorted([[r['layout'],*vals(r,'flags flexure mechanism stress links column min_SCWB brace'),r['result']] for r in sorted(f,key=lambda r:r['layout'])]),'D:u E:u F:u G:u H:u I:u J:u',32)
sheet('M4 walls','M4    /    450 ULS wall face envelopes',
 'Signed modal summation precedes CQC. Independent peaks of axial force, in-plane shear and bending moment must not be combined into one simultaneous action tuple.',
 'Floor|Line|Face|Z m|Steel mm|Net RC m²|Plate m²|N kN|V kN|M kNm|Shear case',
 [11,11,13,10,11,12,12,15,15,16,17],[[int(r['storey']),r['line'],r['cut'],*vals(r,'z_m plate_mm net_RC_m2 steel_m2 N_kN V_in_kN M_in_kNm'),r['V_in_kN_case']]for r in rows('M4_WallCuts')if r['state']=='ULS'],'E:m G:d H:d I:m J:m K:m',19)
sheet('Coverage','New Chi-Chi windows    /    Recorder validation',
 'At each of 375 cuts, 12 signed sampled channels were checked for finite values and a shared time base. Eight component envelopes were available for comparison with the accepted steps.',
 'Case|Dir.|Cuts|Samples|States|Channels|Extrema|Max step s|Missing total force envelopes',
 [11,10,12,14,14,14,12,15,36],[[r['run'][:2],r['run'].split('_')[2],*vals(r,'cuts samples states sample_channels checked_envelopes max_dt_s'),r['missing_total']]for r in new],'I:u')
ex=[z for z in rows('WallCuts') if z['schedule']=='p36' and float(z['interaction'])>1]
sheet('Locations','P36    /    Where sampled in-plane interaction exceeds 1',
 'One peak per flagged cut, using concurrent plate actions at the time shown. These are comparison values. The whole-pier shear screen is reported separately.',
 'Event|Case|Dir.|Floor|Pier and height|Time s|N kN|M kNm|V kN|Interaction',
 [18,10,10,10,34,13,14,15,14,16],[[r['motion'],r['layout'],r['direction'],int(r['storey']),r['cut'],*vals(r,'record_s axial_kN moment_kNm shear_kN interaction')] for r in sorted(ex,key=lambda z:-float(z['interaction']))],'G:u H:m I:m J:m K:u',24)
sheet('Periods','Preview50    /    Which period controls the design action',
 'Each value comes from 25 floors. The adopted period is the smaller of the Rayleigh estimate and 1.25 times the axis-specific empirical period. FloorActions.csv preserves the underlying weights, forces and displacements.',
 'Layout|State|Axis|Empirical s|Cap s|Rayleigh s|Adopted s|Controls|Σ Wd² kN m²|Σ Fd kN m',
 [12,11,11,15,15,16,16,17,18,18],[[r['layout'],r['state'],r['axis'],*vals(r,'empirical_s cap_s rayleigh_s used_s'),r['governs'],*vals(r,'sum_Wd2 sum_Fd')] for r in rows('Periods')],'E:u F:u G:u H:u J:d K:d')
sheet('Weight','Preview50    /    Reconcile gravity, seismic preload and active weight (kN)',
 'The full load includes the complete live load. For seismic preload, remove 70% of the general live load and all roof live load. Weight restrained in both horizontal directions drops out of the active total.',
 'Layout|Full D + L|Reaction|General live|Roof live|Preload|Restrained|Active|Gravity error|Active error',
 [12,17,17,16,14,16,15,17,16,16],[[r['layout'],*vals(r,'DL_LL_kN support_Rz_kN live_general_kN roof_live_kN seismic_preload_kN restrained_kN active_kN'),None,None]for r in rows('Weight')],'C:d D:d E:d F:d G:d H:d I:d J:d K:d')
sheet('By method','Trial F    /    Governing actions by analysis method',
 'Saved Preview50 actions applied to the proposed sections. Cases are independent. Filter by layout and method. The table covers the listed actions only. Check links and joint hierarchy in the next sheet.',
 'Layout|Method|Member|Check|Use|Location|Governing case|Flags',
 [11,16,14,24,15,30,43,10],[[r['layout'],r['method'],r['member'],r['check'],num(r['ratio']),r['location'],r['case'],int(r['above'])]for r in rows('Peaks')if r['trial']=='F'],'F:u',36)
sheet('Governing','Trial F    /    Peak use and location',
 'The joint hierarchy here uses required divided by available. A value of 1.0 on link spacing means the spacing is at the limit. Keep unverified anchorage and deformation checks open.',
 'Layout|Member|Check|Use|Location|Flags|Items|Basis',
 [12,16,32,15,33,10,12,25],[[r['layout'],r['member'],r['check'],num(r['ratio']),r['location'],int(r['above']),int(r['count']),'Fixed forces']for r in rows('Checks')if r['trial']=='F'],'E:u',30)
sheet('Joint review','Trial F    /    Open joint locations shared by M0–M6',
 'Negative gaps indicate projected overlap. Check bar elevations, anchorage and transfer in the actual joint. Some nodes occur in both groups. Node and beam IDs refer to the analysis model.',
 'Node|Z m|Beam IDs|Column pairs|Beam pairs|No column ends|Centre gap mm|Flush gap mm|Decision',
 [11,11,34,14,14,16,16,16,14],[[r['node'],num(r['level_m']),r['beams'],*vals(r,'column_pairs beam_pairs no_column_ends centre_gap_mm flush_gap_mm'),r['status']]for r in rows('Joints')],'C:m H:m I:m',33)
sheet('M5 peak','P36    /    Gorkha XY  •  storey 2, Y12_Z4-8_X6-12 at +4.0 m',
 'Step 2282 has the maximum absolute total shear. Its plate and RC forces were not recorded together. Blank cells remain unknown. The other two rows are the adjacent signed samples.',
 'Step|Time s|Total kN|Plate kN|Net RC kN|Pier D/C|RC ref.|Plate interaction|Evidence',
 [11,14,16,16,16,14,14,16,25],[[*vals(r,'step record_s total_kN plate_kN rc_residual_kN whole_screen rc_reference plate_interaction'),r['basis']]for r in rows('M5Peak')],'C:z D:d E:d F:d G:u H:u I:u',35)
Path('tabs.json').write_text(json.dumps(tabs,allow_nan=False),encoding='utf8')
pg('Chi-Chi response and the M4 spectrum')
para(f'Across {n} completed P36 windows, the only project screen above unity remains M5 Gorkha XY at storey 2. The whole-pier ratio is 1.051821. The Trial F models have no matched nonlinear results yet.', 'Decision • Keep Trial F separate.')
sub('Chi-Chi  |  P36, ULS, 34.875–38.875 s')
table('Case|Dir.|X drift|Y drift|Roof X mm|Roof Y mm|Pier D/C',[[r['layout'],r['direction'],f"{float(r['edge_X']):.3f}%",f"{float(r['edge_Y']):.3f}%",f"{float(r['roof_X']):.1f}",f"{float(r['roof_Y']):.1f}",f"{float(r['pier']):.4f}"]for r in ordered(chi)],[.62,.51,.8,.8,1.33,1.33,1.11],(2,3,4,5,6))
para('The two drift columns report peak floor-edge drift. Roof displacement and pier demand can peak at different times. Each row covers a four-second interval.',small=True)
m6=next(r for r in chi if r['layout']=='M6'and r['direction']=='XY')
para('In the new M2 YX window, 20 devices recorded a peak of 1,841 kN and 24.57 mm travel. Total force–displacement work was 1,357 kJ. Against M0 YX, M2 had lower peak drift on both axes. A matched comparison is needed to isolate the damper effect.', 'M2 response.')
sub('Preview50  |  M4 independent ULS results')
table('Axis|Mass|ESM drift|MRSM drift|Peak floor¹|Base kN¹',[[e['axis'],f"{float(q['mass_percent']):.2f}%",f"{float(e['drift']):.3%}",f"{float(z['drift']):.3%}",z['storey'],f"{float(z['scaled_kN']):,.0f}"]for e,q in zip(ems,[r for r in rows('PreviewModal')if r['state']=='ULS'])for z in [max((v for v in m if v['state']=='ULS' and v['case'].startswith(e['axis'])),key=lambda v:float(v['drift']))]],[.6,.94,1.12,1.33,1.2,1.31],(1,2,3,4,5))
para('¹ Governing independent MRSM drift case per axis. The model uses 96 modes. Force multipliers of 1.270 and 1.462 brought the base shears to the ESM references. The displacement multiplier stayed at 1.0. All 13 stages finished. SLS drift peaked at 0.108% X and 0.133% Y. ULS ESM is a comparison only.',small=True)
pg('What the wall recorder establishes')
sub('Signed force recovery')
para('The five audited Chi-Chi windows each have 201 signed samples at 375 cuts. All twelve sampled channels are finite. Eight all-step envelopes are available. At the base of X12_Z0-2.5_X6-8, M2 YX reached a sampled plate interaction of 1.732. The separate pier screen peaked at 0.666 at another location.', 'Recorder coverage.')
para('At the M5 Gorkha XY peak of 47.4575 s, the recorder saved the total shear without the simultaneous signed component set. Both adjacent sampled plate interactions exceed unity. The 55 mm recheck of 0.68846 at that cut keeps the original force fixed and cannot clear the changed wall.')
table('Step|Time s|Total kN|Plate kN|RC kN|Pier D/C',[[r['step'],f"{num(r['record_s']):.4f}"]+['—' if not r[k]else f"{num(r[k]):,.1f}" for k in ['total_kN','plate_kN','rc_residual_kN']]+[f"{num(r['whole_screen']):.6f}"]for r in rows('M5Peak')],[.65,1.05,1.25,1.19,1.19,1.17],(0,1,2,3,4,5))
para('At the peak, the all-step plate shear envelope limits the plate share to at most 52.01%. The RC comparison would need 65.42%. The remaining RC shear exceeds that reference by at least 4,366 kN under the recorded load path. The exact split remains unknown.',small=True)
sub('How to read the member table')
table('Result|Count|Interpretation',[[label,str(stats[role,status]),note]for label,role,status,note in [
 ('Above screen','Screen','OVER','Investigate the controlling Gorkha wall cut.'),
 ('Within screen','Screen','WITHIN','Applies only to this criterion and interval.'),
 ('Above reference','Comparison','REVIEW','Review yielding or other comparison.'),
 ('At or below reference','Comparison','WITHIN','Does not prove ultimate capacity.'),
 ('Missing','Coverage','NO DATA','Includes excluded RC bar extrapolations.'),
 ('Absent','Coverage','N/A','The item is absent from that layout.')]], [1.84,.72,3.94],(1,))
para(f'Counts cover {len(screen):,} nonlinear checks. Another 491 gravity, ESM, MRSM and frame checks are listed separately in ReviewChecks.csv. The six shear-only and two partial plate windows still need repeat recording.',small=True)
para('M2 YX beam 316, storey 18, reached a bar strain of 0.02974, or 10.81 times the yield reference. Check cyclic strain capacity and anchorage before judging the member.',small=True)
pg('Trial F across all seven layouts')
para('Only Trial F cleared the available fixed-force frame comparisons for M0–M6. These 343 combinations use Preview50 actions. The rebuilt sections change the weight and stiffness, so each layout needs its own analysis.', 'Retain for testing.')
sub('Governing frame comparisons')
table('Case|Flexure|Links|Column|SCWB¹|Brace|Flags',[[r['layout']]+[f"{num(r[k]):.6f}" if r[k]else '—' for k in ['flexure','links','column','min_SCWB','brace']]+[r['flags']]for r in sorted(f,key=lambda t:t['layout'])],[.62,1.07,1.07,1.07,1.07,1.07,.53],(1,2,3,4,5,6))
para('¹ SCWB is the minimum column-to-beam strength ratio. A larger value gives more margin. Other ratios show demand relative to the stated comparison. A dash means there is no CHS brace.',small=True)
para('M2 beam 310 at 55.8 m reached 0.999856 in ESM ULS flexure and torsion. M1 beam 402 reached 0.999804 in links. M4 beam 656 reached 0.998631 in links. Link spacing on M4 beam 251 reached 1.000 at 44 m. Rounding these values to two decimals hides the differences.', 'Small margins.')
sub('Joint review before nonlinear analysis')
para('The common schedule revises 184 zones on 66 beams. Projected bar overlaps affect 48 nodes. A further check covers 26 ends without a column below at 18 nodes. Twelve nodes occur in both groups, leaving 54 distinct locations. See Joint review in Excel for affected beams and gaps.')
para('Resolve the actual bar paths, development length and support details. Check the wall boundaries, coupling reinforcement, brace and gusset transfer, device performance and independent frame resistance. The IFC exports locate members for coordination only.')
para('The first matched run remains M5 Gorkha XY. All fourteen tests are held. Compare each nonlinear result with its own model and use all twelve signed components at every accepted step.',small=True)
cite([('NBC 105:2025, §§5.1 and 7.3–7.5','https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=50'),('Review 35 tables','https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_35')])
doc.save(dest/'Depth650_Review_35.docx')

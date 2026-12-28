# Insert these summaries immediately after the three standard workbook outputs.
layout=read('Progress/LayoutReview')
ends=read('Progress/WallEnds')
add('Layout review','Taper17  |  Governing ratios by method',
    'ESM and SLS forces are comparisons. MRSM ULS and gravity show strength screens only. Independent frame and local link use are separate. SCWB has a lower target of 1.2.',
    'Layout|Gravity D/C|ESM ULS ref.|ESM SLS ref.|MRSM ULS D/C|MRSM SLS ref.|Frame 25%|Link use|Min SCWB|Above reference|Link location|MRSM ULS check|MRSM location',
    '12 13 14 14 15 15 13 13 12 34 21 28 28',
    select(layout,'layout gravity ESM_ULS_ref ESM_SLS_ref MRSM_ULS_screen MRSM_SLS_ref frame25 links scwb above_reference link_zone MRSM_check MRSM_location'),
    'C:u D:u E:u F:u G:u H:u I:u J:u',34)
add('Wall ends','Taper17  |  Eight beam ends at walls',
    'Signed forces at each cut include the original torsion. The selector increases bending moment by 0.5%. The study increases it by 5%. The last column gives the multiplier at unity.',
    'Layout|Method|Storey|Beam end|Node|Cuts|Moment kNm|T equiv. kNm|Raw ratio|At 1.005|At 1.05|Resistance kNm|At unity',
    '11 15 10 16 10 8 14 13 14 14 14 16 14',
    [[r['layout'],r['method'],r['storey'],str(int(r['beam']))+' '+r['zone'],*select([r],'node signed_cuts moment_kNm tor_equiv_kNm raw selector review Mr_kNm factor_at_unity')[0]] for r in ends],
    'H:d I:d J:u K:u L:u M:d N:u',25)
add('Load share','Taper17  |  Lateral forces at the supports',
    'Minimum percentage over the two eccentricities in the intact ULS static model. Gravity is cancelled. Each minimum is independent. Frame capacity at 25% has its own model.',
    'Layout|X walls %|X frame %|Y walls %|Y frame %|Frame 25% use|Min SCWB|Peak links|Link location',
    '15 15 15 15 15 16 16 16 22',select(layout,'layout wall_X frame_X wall_Y frame_Y frame25 scwb links link_zone'),
    'C:z D:z E:z F:z G:u H:u I:u',28)
add('M2 ends','Taper17 M2  |  Storey 20 at 298 END and 306 START',
    'Fixed forces at two wall ends. Each trial changes both faces. Spacing refers to the six-leg Ø12 middle links. End links stay at four Ø10 legs at 100 mm. Anchorage is open.',
    'Trial|Pitch mm|Area mm²|Clear mm|Mr kNm|Local flexure|Local links|Peak flexure|Peak links|Zones over|Min SCWB',
    '17 12 13 12 14 14 14 14 14 13 13',select([r for r in read('Progress/Bars')if r['layout']=='M2'],'trial middle_mm area_mm2 clear_mm Mr_kNm local_flex local_links all_flex beam_links beam_over min_SCWB'),
    'D:m E:m F:m G:u H:u I:u J:u L:u',30)
add('M4 ULS','Taper17 M4  |  Preliminary ULS spectra',
    'All six ULS spectrum cases have finished. Check the scaled base shear, drift and participating mass here. The completed-layout summary excludes M4 pending service, frame and member checks.',
    'Case|State|Spectrum|Mass %|ESM kN|Unscaled kN|Force scale|Scaled kN|Peak drift %|Storey|Limit %',
    '11 10 15 15 15 16 15 15 15 12 12',select(read('Progress/M4_ULS'),'layout state case modal_mass_pct base_ESM_kN raw_MRSM_kN factor scaled_MRSM_kN peak_drift_pct storey limit_pct'),
    'E:u F:m G:m H:u I:m J:u L:d',27)
tabs['Decision']['rows'][3][2]='M4 ULS available'
first=['Decision','Summary','Recalculate','Layout review','Wall ends','M2 ends','Load share','M4 ULS']
tabs={k:tabs[k] for k in first+[k for k in tabs if k not in first]}

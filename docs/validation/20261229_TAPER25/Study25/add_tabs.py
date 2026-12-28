# Insert these summaries immediately after the three standard workbook outputs.
layout=read('Progress/LayoutReview')
ends=read('Progress/WallEnds')
add('Layout review','Taper17  |  Governing ratios by method',
    'ESM and SLS forces are comparisons. MRSM ULS and gravity show strength screens only. Independent frame and local link use are separate. SCWB has a lower target of 1.2.',
    'Layout|Gravity D/C|ESM ULS ref.|ESM SLS ref.|MRSM ULS D/C|MRSM SLS ref.|Frame 25%|Link use|Min SCWB|Above reference|Link location|MRSM ULS check|MRSM location',
    '12 13 14 14 15 15 13 13 12 34 21 28 28',
    select(layout,'layout gravity ESM_ULS_ref ESM_SLS_ref MRSM_ULS_screen MRSM_SLS_ref frame25 links scwb above_reference link_zone MRSM_check MRSM_location'),
    'C:u D:u E:u F:u G:u H:u I:u J:u',34)
add('Wall ends','Taper17  |  Twelve beam ends at walls',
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

add('Spectra','Taper17  |  All 84 spectrum cases',
    'ULS and SLS each include six cases per layout. Drift uses displacement results. The scaled shear belongs to the force check. See Taper drift for modal mass.',
    'Layout|State|Spectrum|ESM kN|Unscaled kN|Scale|Scaled kN|Drift %|Storey|Residual %',
    '11 10 20 15 15 14 15 14 11 14',select(read('Progress/MRSM'),'layout state case reference_ESM_kN raw_kN scale scaled_kN drift_pct storey residual_pct'),
    'E:m F:m G:u H:m I:u K:u',26)
r,=read('Progress/M5Pier')
add('Gorkha pier','P36 M5  |  Gorkha XY, storey 2, Y12_Z4-8_X6-12',
    'Two screen flags come from one pier. The total shear peak occurred at record time 47.4575 s. The force split at that exact instant is unknown. See M5 samples for the six plate components.',
    'Quantity|Value|Unit|Interpretation|Evidence','23 16 14 52 34',[
    ['Total shear',r['wall_kN'],'kN','Largest absolute value across all accepted states.','Wall section at 4 m'],
    ['Pier screen',r['project_ratio'],'ratio','1.30 times total shear divided by plate resistance. Above the project screen.','Whole pier against plate alone'],
    ['Plate shear',r['plate_ratio'],'ratio','Peak plate force divided by plate resistance. Its peak time is unknown.','Separate plate channel'],
    ['RC stress',r['RC_MPa'],'MPa','Above the 4.15909 MPa ceiling. The native RC check leaves required area blank.','STRESS_ABOVE_LIMIT'],
    ['Bar fallback',r['fallback_ratio'],'ratio','The full-shear formula gives 1,691.10 / 628.32. This cannot size the bars.','Diagnostic at the same pier'],
    ['Interaction ref.',1.80066684387439,'ratio','Different location at the base. Review simultaneous axial, bending and shear recovery.','X12_Z0-2.5_X16-18'],
    ['Saved samples',r['samples'],'samples','Retain the original cut record and all six plate components.','Plate and total peaks are independent']
    ],'C:u',43)
add('Plate trial','P36 M5  |  Thickness sensitivity at fixed pier force',
    'Only 36 mm was analysed in this P36 record. The project factor 1.3 is separate from AISC 341-22 H6-1. Verify system scope, plate stability, connections and force transfer before relying on capacity.',
    'Plate mm|Pier kN|Fy MPa|Resistance kN|Factor|Screen ratio|Basis|Adopted',
    '13 16 12 19 11 17 27 12',select(read('Progress/PlateTrial'),'plate_mm shear_kN fy_MPa phiV_kN project_factor use basis approved'),
    'C:d E:m F:m G:u',31)
add('M5 samples','P36 M5  |  Gorkha XY wall time history at 4 m',
    'Pier Y12_Z4-8_X6-12. Original signed sample values. The all-step peak lies between the two recorded samples at 47.445 and 47.465 s. No interpolation was used.',
    'Record s|Window s|V kN|N kN|M kNm|Out V kN|Out M kNm|T kNm|Plate V kN|Plate N kN|Plate M kNm|Plate out V kN|Plate out M kNm|Plate T kNm',
    '13 13 14 14 15 14 15 13 14 14 15 16 18 14', [list(r.values()) for r in read('Progress/M5Samples')],
    'B:z C:z D:m E:m F:m G:m H:m I:m J:m K:m L:m M:m N:m O:m',22)
add('M4 devices','P36 M4  |  Gorkha XY, damper work and terminal motion',
    'All 20 legs have positive terminal work. Total 1,264.247 kJ divided by final input 25,242.194 kJ gives 5.0085%. Terminal travel includes support flexibility. Validate piston and qualification data separately.',
    'Storey|Tag|Frame|Axis|Bay|Cd|Alpha|Force kN|Travel mm|Arm mm|Speed m/s|Work kJ',
    '10 13 11 10 12 10 10 14 14 12 13 13',select(read('Progress/M4Devices'),'storey tag frame axis bay Cd alpha force_kN stroke_mm arm_mm velocity_m_s energy_kJ'),
    'I:d J:d K:d L:u M:d',26)
tabs['Summary']['note']='Filter by method, state and member. M5 Gorkha XY has two linked screen flags. The bar fallback is a stress warning and cannot establish a required steel area. See Gorkha pier.'
tabs['NLTHA']['note']='24 short P36 windows. The two M5 Gorkha XY flags come from the same pier. A ratio to first yield or an RC-only comparison needs review. Keep missing channels open.'
tabs['P36 response']['note']='Independent peaks. Max screen includes the M5 bar fallback. See Gorkha pier for the governing shear check. Empty device values mean no FVD in the layout.'

add('Layout changes','Gorkha  |  Matched windows, change from the paired layout',
    'Change in peak magnitude is 100 × (device layout / control layout − 1). A positive result means an increase. Work is a share of final input energy. Brace replacement also changes the response.',
    'Control|With FVD|Dir|Drift X %|Drift Y %|Roof X %|Roof Y %|Vx %|Vy %|Pier V %|Work %',
    '12 13 9 13 13 13 13 13 13 13 13',select(read('Progress/LayoutChanges'),'control device direction edge_X edge_Y roof_X roof_Y Vx Vy pier_change input_pct'),
    'E:d F:d G:d H:d I:d J:d K:d L:d',29)
add('Pier comparison','Gorkha  |  Storey 2, Y12_Z4-8_X6-12 at elevation 4 m',
    'Screen uses the whole pier against the plate alone. Plate V uses recovered plate shear. Interaction uses simultaneous sampled N, M and V. The RC check leaves required area blank in every row here.',
    'Case|Dir|Record s|Pier kN|Screen|Plate V|Pier ref.|Max ref.|Max ref. cut|RC MPa|RC status|States|Samples|Run',
    '10 8 13 16 14 14 14 14 29 12 25 11 12 48',select(read('Progress/PierComparison'),'layout direction record_s signed_kN screen plate_ratio local_ref peak_ref peak_cut RC_MPa RC_status states samples run'),
    'D:u E:m F:u G:u H:u I:u K:d',34)
add('Plate channels','Gorkha  |  Concurrent plate resultants at the interaction peak',
    'The reference combines in-plane axial force, moment and shear. Out-of-plane resultants are for review only. M0 YX captured three channels. A blank field is unavailable.',
    'Case|Dir|Scope|Pier cut|Record s|Reference|Axial term|Bending term|V kN|N kN|M kNm|Out V kN|Out M kNm|T kNm|Channels|Run',
    '10 8 21 29 13 14 14 15 15 15 16 14 15 13 11 48',select(read('Progress/PlateSamples'),'layout direction scope cut record_s ratio axial_term bending_term V_kN N_kN M_kNm out_V_kN out_M_kNm T_kNm fields run'),
    'F:z G:u H:u I:u J:m K:m L:m M:m N:m O:m',33)
add('Device levels','Gorkha  |  Terminal work and peak demands by storey',
    'The input denominator repeats across a single run. Sum the storey shares for that run. M6 peak travel occurs at storey 13, while peak force occurs at 25. Verify axial force signs before using apex loads.',
    'Case|Dir|Storey|Legs|Work kJ|Input kJ|Share %|Peak kN|Force tag|Travel mm|Travel tag|Apex H kN|Apex V kN|Sign|Run',
    '10 8 11 10 14 15 12 14 14 14 14 14 14 17 48',select(read('Progress/DeviceLevels'),'layout direction storey devices terminal_kJ final_input_kJ input_pct peak_kN force_tag travel_mm travel_tag H_kN V_kN sign run'),
    'F:d G:d H:z I:d K:d M:d N:d',32)
add('Apex forces','Gorkha  |  Inverted V pair forces at accepted steps',
    'Diagnostic H and V peaks use the concurrent signed forces in both legs with 3.0 m run and 3.8 m rise. Horizontal and vertical peaks can occur at different times. Sign convention is unverified.',
    'Case|Dir|Storey|Node|First tag|Second tag|Axis|H kN|H record s|V kN|V record s|Sign|Run',
    '10 8 10 11 13 13 9 14 15 14 15 17 48',select(read('Progress/ApexPeaks'),'layout direction storey node leg1 leg2 axis horizontal_kN h_record_s vertical_kN v_record_s sign run'),
    'I:d J:u K:d L:u',26)
add('Gorkha members','Gorkha  |  Beam segments, columns, coupling beams and braces',
    'Yield counts are per window. First yield and axial force comparisons are references. Check P–M–M, cyclic limits and connection demands separately. Blank brace cells indicate no CHS in that layout.',
    'Case|Dir|Yielded segments|Beam ref.|Peak beam|Yielded columns|Column ref.|Column|Storey|Axial ref.|Column V|Beam V–T|Coupling turn|CHS T ref.|CHS C ref.|Extension|Shortening|Run',
    '10 8 17 14 26 17 14 10 10 14 14 14 15 14 14 14 14 48',select(read('Progress/MemberComparison'),'layout direction beam_yielded beam_ref beam_location col_yielded col_ref column storey col_axial_ref col_shear beam_VT coupling_turn brace_tension_ref brace_comp_ref brace_ext brace_short run'),
    'E:u H:u K:u L:u M:u N:u O:u P:u Q:u R:u',34)
add('Column yield','Gorkha  |  Columns exceeding first yield in each window',
    'Each row is one member in one window. The core strain screen, first yield and force checks use different bases. Force, moment and strain maxima are independent peaks.',
    'Case|Dir|Column|Element|Storey|Tension strain|Comp. strain|Yield ref.|Core ratio|Rotation rad|Peak kN|Moment kNm|State|Run',
    '10 8 11 13 11 16 16 14 14 16 14 15 14 48',select(read('Progress/ColumnYield'),'layout direction member element storey tension_strain compression_strain yield_ratio core_ratio plastic_rotation_rad shear_kN moment_kNm state run'),
    'G:u H:u I:u J:u K:u L:m M:m',29)
first=['Decision','Summary','Recalculate','Layout changes','Pier comparison','Device levels','Gorkha members','Column yield','Plate channels','Apex forces','Gorkha pier','Plate trial','Layout review','Wall ends','Load share','Spectra']
tabs={k:tabs[k] for k in first+[k for k in tabs if k not in first]}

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
tabs['NLTHA']['note']='31 short P36 windows. The two M5 Gorkha XY flags come from the same pier. A ratio to first yield or an RC-only comparison needs review. Keep missing channels open.'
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
    'The input denominator repeats across a single run. Sum the storey shares for that run. Peak force and travel can occur on different levels. Verify axial force signs before using apex loads.',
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
add('Axial pair','M6 Loma Prieta XY  |  Beam axial stiffness sensitivity',
    'The trial is separate from the queue. Compare absolute forces where the baseline is nearly zero. Positive change means the peak increased. Blank changes have a zero baseline. Peaks can occur at different times.',
    'Metric|Unit|EA 0.00001|EA 1.0|Change %|Baseline location|Trial location|Basis',
    '27 12 17 17 16 30 30 45',select(read('../Study26/Axial/AxialPair'),'metric unit EA_0_00001 EA_1 change_pct base_location trial_location basis'),
    'D:u E:u F:d',33)
add('Axial flags','M6 Loma Prieta XY  |  Five beam core flags and 21 columns at first yield',
    'EA 1.0 trial only. Core use divides absolute native concrete strain by its section limit. The proxy uses bar compression. A bar yield reference above 1 indicates yielding. Review the full strain history and load path.',
    'Member|ID|Segment|Storey|Core strain|Limit|Core use|Bar proxy|Yield ref.|Axial kN|Shear kN|Turn rad|Material state|Source envelope',
    '13 11 13 10 16 16 14 14 14 16 15 14 22 46',
    select(read('../Study26/Axial/AxialFlags'),'category member element storey core_compression direct_core_limit actual_ratio core_ratio yield_ratio axial_kN shear_kN plastic_rotation_rad core_flag native_file'),
    'F:u G:u H:u I:u J:u K:m L:m M:u',30)
add('Axial devices','M6 Loma Prieta XY  |  Terminal work and peak locations',
    'The same 40 legs are present in each case. Work is the integral of force over terminal travel. Each level share uses the final input work for the entire window. Travel includes support flexibility.',
    'Beam EA|Storey|Devices|Work kJ|Share %|Peak kN|Force tag|Travel mm|Travel tag',
    '16 12 12 16 14 16 16 15 16',select(read('../Study26/Axial/AxialLevels'),'EA storey devices terminal_kJ input_pct peak_kN force_tag travel_mm travel_tag'),
    'B:u E:d F:z G:m I:d',27)
add('Axial apex','M6 Loma Prieta XY  |  Projected apex resultants',
    'Each component is the peak of a simultaneous pair projection. H and V can peak at different times. Directions still need a sign check before using these values for connections.',
    'Beam EA|Storey|Node|Leg 1|Leg 2|Axis|H kN|H record s|V kN|V record s|Sign check',
    '16 11 12 13 13 10 16 16 16 16 18',select(read('../Study26/Axial/AxialApex'),'EA storey node leg1 leg2 axis horizontal_kN h_record_s vertical_kN v_record_s sign'),
    'B:u H:d I:u J:d K:u',25)
add('Axial plate','M6 Loma Prieta XY  |  Simultaneous plate resultants',
    'Compare the same pier separately from the building maximum. These sampled interaction references cannot establish composite action or boundary transfer.',
    'Scope|Beam EA|Cut|Record s|Width mm|Plate mm|Reference|Axial term|Bending term|N kN|M kNm|V kN|Samples',
    '23 14 30 14 12 12 14 14 15 15 16 15 11',select(read('../Study26/Axial/AxialPlate'),'scope EA cut record_s length_mm plate_mm ratio axial_term bending_term N_kN M_kNm V_kN samples'),
    'C:u E:u H:u I:u J:u K:m L:m M:m',30)
add('Axial runs','M6 Loma Prieta XY  |  Identity and accepted steps',
    'Only the beam axial setting changed in the analysis inputs. The EA 1.0 run has a distinct input and configuration digest and does not count toward 133. The YX trial was incomplete at cutoff.',
    'Beam EA|Start s|Duration s|Steps|Bisections|Relaxed|Tolerance|Step s|Released|Run|Model SHA256|Input SHA256|Config SHA256|Cage SHA256',
    '16 12 12 11 12 11 15 13 12 50 42 42 42 42',select(read('../Study26/Axial/AxialRuns'),'beam_EA start_s length_s accepted_steps bisections relaxed tol dt_s released_segments run model_sha256 inputs_sha256 config_sha256 design_sha256'),
    'B:u C:d D:d I:z',52)
add('Coupling yield','Gorkha  |  Coupling shear at yield and rotation by window',
    'The queue shows 1 for shear ratios just above yield through 1.001. The raw ratio is retained here. Rotation is checked independently at its governing beam. The plateau rule does not relax solver convergence.',
    'Case|Dir|At yield|Total|Shear beam|Level|Shear kN|Yield kN|Raw ratio|Queue ratio|Turn beam|Level|Turn rad|Limit rad|Turn use|Run',
    '10 8 12 10 13 13 16 16 15 14 13 12 16 16 14 48',select(read('Progress/CouplingYield'),'layout direction yielded count shear_beam shear_level shear_kN yield_kN yield_ref plateau_screen turn_beam turn_level rotation_rad plateau_rad turn_ratio run'),
    'H:d I:d J:u K:u N:u O:u P:u',33)
add('Size register','M0–M6  |  Which sizes changed?',
    'All dimensions in mm unless indicated. The trial schedule is separate. See Section changes for exact locations and SectionDetail.csv for all 2,553 entries.',
    'Component|Location|P36 as run|Taper17 with Cage17|Changed|Unit|Scope',
    '18 22 32 34 12 16 39',select(read('Inventory/SizeRegister'),'component location applied trial changed unit scope'),ht=42)
add('Next checks','Sizing decisions  |  Seven component groups',
    'These choices guide the next study. No changes to any active analysis or waiting inputs. Use the method sheets to distinguish design screens, comparisons and absent data.',
    'Group|Decision|Evidence location|Trial or result|What remains unresolved',
    '18 27 33 57 59',select(read('Decisions'),'component decision location study unresolved'),ht=76)
sec=[v for v in read('Inventory/SectionDetail') if v['rebar_changed'] or v['applied_plate_mm']!=v['trial_plate_mm']]
assert len(sec)==228
add('Section changes','Cage17 and Taper17  |  Every changed location per layout',
    '22 beam zones, 170 column locations and 36 wall plate changes. Beam 727 at storey 8 is unchanged. Plate gauges replace concrete within a 600 mm wall.',
    'Group|Storey|Object|Zone|Width mm|Depth or length mm|P36 bars|Trial bars|P36 plate mm|Trial plate mm',
    '18 10 27 14 12 16 55 55 13 13',select(sec,'component storey object_id zone width_or_thickness_mm depth_or_length_mm applied_rebar trial_rebar applied_plate_mm trial_plate_mm'),ht=55)
add('Plate windows','Plate N–M–V  |  Peak interaction at unchanged P36 actions',
    'Only 25 windows support this comparison. Counts above unity are cut peaks per window. P40 and P45 replace P36 on storey 5 only in the tapered trial. No redistribution included.',
    'Case|Motion|Dir|Channels|P36|Taper17|P40 at 5|P45 at 5|Over P36|Over trial|Over P40|Over P45|Trial cut|P40 cut|Coverage|Run',
    '10 17 8 12 14 14 14 14 12 12 12 12 29 29 34 49',select(read('WallStudy/WallTrial'),'layout motion direction channels p36 taper17 fifth40 fifth45 n36 n17 n40 n45 cut17 cut40 coverage run'),'F:u G:u H:u I:u',35)
add('Plate alternatives','Plate schedules  |  Rechecked at every available in-plane sample',
    '25 windows per row group. Gauges for storeys 1–5, then 36 mm. Each hypothetical yield strength applies to the entire plate stack. Demand and source geometry are fixed.',
    'Case|Motion|Dir|Gauges mm|Fy MPa|Peak|Above 1|Min Fy MPa|Level|Cut|Record s|N kN|M kNm|V kN|Samples|Run',
    '11 16 9 29 12 14 11 14 10 28 13 16 16 16 12 49',select(read('WallStudy/WallSensitivity'),'layout motion direction mm assumed_MPa peak over_count min_uniform_MPa storey cut record_s N_kN M_kNm V_kN sample_rows run'),'G:u I:d L:z M:d N:d O:d',34)
add('Grade sensitivity','Plate yield strength  |  Sensitivity at the same instant',
    'For each schedule the reference peak comes from the 345 MPa calculation. Reducing yield strength could move the peak. Verify certified properties at each thickness.',
    'Case|Motion|Dir|Schedule|Cut|Record s|Plate mm|Assumed MPa|Interaction|At unity MPa|At 335 MPa|Run',
    '10 16 8 17 30 13 12 14 15 15 15 49',select(read('WallStudy/WallGrade'),'layout motion direction schedule cut record_s plate_mm assumed_Fy_MPa interaction sample_Fy_at_unity_MPa hypothetical_335_MPa run'),'G:z J:u K:d L:u',35)
bars=read('WallStudy/WallBars')
for v in bars:v['net_stress']=v['stress_MPa']*600/564
add('RC sensitivity','Wall web  |  Four spacing comparisons for a solid 600 mm RC section',
    'All four exceed 4.159 MPa if the entire shear acts on 564 mm of concrete. Resolve actual simultaneous load sharing first. Blank counts refer to other windows at the same pier.',
    'Case|Motion|Dir|Level|Pier|Gross MPa|Ceiling MPa|564 mm stress MPa|Bar mm|Pitch mm|Need mm²|Have mm²|Ratio|Trial pitch mm|Trial need mm²|Trial ratio|Blank counts',
    '10 17 8 9 26 14 14 14 10 11 13 13 14 13 14 14 13',select(bars,'layout motion direction storey pier stress_MPa limit_MPa net_stress diameter_mm spacing_mm required_mm2 provided_mm2 ratio trial_spacing_mm trial_required_mm2 trial_ratio blank_windows'),'G:d H:d I:d L:d M:d N:u P:d Q:u',32)
add('Braces and FVD','Braces and dampers  |  Active legs per layout and workpoint geometry',
    'The design schedule lists face lengths. Check end restraint against the 4.8415 m workpoint length. Reconcile E before using the force references. Blank values indicate inactive devices.',
    'Case|Storey|Height mm|Top m|CHS|FVD|Leg m|Face min m|Face max m|Design E MPa|Model E MPa|Cd|Alpha|K kN/m',
    '10 10 12 10 10 10 14 14 14 14 14 12 10 15',select(read('Inventory/LayoutDevices'),'layout storey height_mm top_m CHS_legs FVD_legs workpoint_m CHS_design_KL_min_m CHS_design_KL_max_m CHS_design_E_MPa CHS_model_E_MPa FVD_Cd FVD_alpha FVD_K_kN_m'),'H:u I:u J:u K:i L:i O:d',28)
add('Input audit','P36  |  Initial modal coverage and motion provenance',
    'First mode here belongs to the nonlinear model. Original matching factors remain unresolved. First and last mode damping awaits review. All windows retained 1e−7 tolerance.',
    'Case|Motion|Dir|T1 s|Mode X|Mass X %|Mode Y|Mass Y %|Damping %|Pair scale|Start s|Run s|Whole s|Steps|Bisections|Accepted tol.|Solver|Run',
    '10 16 8 14 10 14 10 14 12 12 11 12 11 11 12 14 15 49',select(read('ModalAudit'),'layout motion direction T1_s mode_X mass_X_pct mode_Y mass_Y_pct damping_pct pair_scale start_s window_s full_s steps bisections accepted solver run'),'E:u G:u I:u',34)
add('Literature','Technical basis  |  Source and application',
    'NBC 105:2025 is the project seismic basis. Other sources give independent checks or modeling context. Confirm system eligibility and design requirements with the responsible engineer.',
    'Source|Clause or study|Application to this study|Source URL',
    '24 33 66 65',select(read('References'),'source section application url'),ht=67)
first=['Decision','Summary','Recalculate','Size register','Next checks','Section changes','Plate windows','Plate alternatives','Grade sensitivity','RC sensitivity','Braces and FVD','Input audit','Literature','Axial pair','Axial flags','Axial devices','Axial runs','Coupling yield','Axial apex','Axial plate','Layout changes','Pier comparison','Device levels','Gorkha members','Column yield','Plate channels','Apex forces','Gorkha pier','Plate trial','Layout review','Wall ends','Load share','Spectra']
tabs={k:tabs[k] for k in first+[k for k in tabs if k not in first]}

add('Shear split','P36  |  Concurrent forces at the governing pier',
    'All steps govern the total shear check. Component forces use the largest sampled total on that cut. Residual includes links unless resolved. The RC stress reference alone cannot establish composite resistance.',
    'Case|Motion|Dir|Level|Pier|Cut z m|Peak s|Peak kN abs|Pier use|Sample s|Total kN|Plate kN|Residual kN|RC kN|Links kN|Plate / total|Status|Peak RC MPa|RC ref. MPa|RC comparison|Run',
    '10 18 9 9 27 10 12 16 12 13 15 15 15 15 11 15 28 15 14 38 52',
    select(read('Composite/Windows'),'layout earthquake direction storey pier z_m all_step_record_s all_step_total_abs_kN screen_ratio record_s total_kN plate_kN residual_kN rc_kN link_kN plate_fraction status rc_peak_stress_MPa rc_reference_MPa rc_reference_status run'),
    'H:m I:u J:u K:m L:m M:m N:m O:m P:u R:u S:u',32)
add('CHS basis','CHS 406.4 × 20  |  Revised pin-to-pin trial',
    'Values use Fy 345 MPa provisionally, IS 800 curve b, K = 1.0. The last column bounds vertical imbalance with no credited compression. An axial design strength differs from expected nonlinear yield.',
    'Case|CHS 13|CHS 25|CHS total|FVD|V pairs|Old E MPa|Trial E MPa|Length m|KL/r|KL/r max|Design T kN|Design C kN|Buckling kN|Expected T kN|Apex bound kN',
    '10 10 10 11 9 10 13 13 14 12 13 15 15 15 16 17',select(read('BraceSummary'),'layout CHS_13 CHS_25 CHS_legs FVD_hosts verified_V_pairs old_E_MPa E_MPa effective_length_m slenderness nbc_klr_limit design_tension_kN design_compression_kN nominal_compression_kN tension_expected_kN apex_zero_compression_kN'),
    'J:u K:u L:u M:m N:m O:m P:m Q:m',34)
add('Floor plates','Embedded steel  |  One plate centered in 600 mm',
    'Geometry in mm. Each floor has four 2 m piers, two 4 m piers and three 6 m piers. Face thickness excludes the plate. Only P36 corresponds to the nonlinear windows. Coupling headers have no plates.',
    'Storey|Height|P36|P36 face|Taper17|Trial face|Preview50|Preview face|2 m piers|4 m piers|6 m piers|Schedule use',
    '10 10 10 12 12 13 13 14 11 11 11 39',
    select(read('Floors'),'storey height_mm P36_mm P36_face_mm Taper17_mm Taper17_face_mm Preview50_mm Preview50_face_mm n2000 n4000 n6000 status'),ht=32)
add('Studio and Revit','Coordination  |  Geometry controls',
    'One IFC per schedule and layout. Cross-check the model identity against the StudioViews and assembly tables before interpreting changes. Axes meet at joints. No fabrication quantities.',
    'Schedule|Case|File|Objects|Steel legs|Devices|Piers|Steel m³|Scope|IFC SHA-256',
    '15 10 28 12 12 12 10 14 44 72',select(read('AssignmentIFC/IFC'),'profile layout file objects chs fvd piers steel_m3 scope sha256'),'I:u',32)
tabs['Decision']['rows'][:0]=[
 ['P36','M5 Gorkha XY','52.05% steel at 47.465 s','At the same cut, steel carried 16,844 kN and net RC carried 15,518 kN. The larger total peak is 0.0075 s earlier. See Shear split.'],
 ['Preview50','M0–M6 • isolated','200 GPa, K = 1.0','Use the whole inverted V leg, 4.8415 m. Separate the buckling resistance check from cyclic response. See CHS basis and Floor plates.'],
 ['P36','M2 Chi-Chi XY','20 devices, 24.42 mm','1,687 accepted steps. Peak device force 1,811 kN. Eight above-reference comparisons require review.']]
tabs['Braces and FVD']['note']='Archived P36 and Taper17 properties. For the separate Preview50 revision see CHS basis. The historical model and design assumptions differed.'
tabs['Wall M5']['note']='Archived gross RC comparison only. For a central steel plate use the signed P36 forces in Shear split. No composite design acceptance follows from this worksheet.'
tabs['RC sensitivity']['note']='Legacy gross-section comparison only. Never infer a required bar area past the RC stress limit. See Shear split for the concurrent component forces.'
first=['Decision','Summary','Recalculate','Shear split','CHS basis','Floor plates','Studio and Revit','Gravity','ESM','MRSM','Frame 25%','NLTHA','Taper methods','Layout review','Size register','Next checks','Literature']
tabs={k:tabs[k] for k in first+[k for k in tabs if k not in first]}

import {Workbook,SpreadsheetFile} from '@oai/artifact-tool'
import fs from 'node:fs/promises'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const {near,nearrows,corners,receivers,balance,ends,routes,monotone,clos,member,critical,returns,header,jamb,weights,cages,flags,jobs,periods,spec,geom,fresh,frame,plate,bounds,models}=JSON.parse(readFileSync(0,'utf8'))
const wb=Workbook.create()
const tabs=['Summary','Gravity','Periods','Drift','Spectrum','Frame','Receivers','Transfer','Sources','Cages','Returns','Members','Balance','Wall face','Revised ends']
const sheets=tabs.map(t=>wb.worksheets.add(t)),last={},long=[],headers=[],links=[],bodies=[]
const str=i=>String.fromCharCode(65+i), navy='#233B50',blue='#336B87',font=(extra={})=>({name:'Helvetica Neue',size:10,color:navy,...extra})
const fmt=['#,##0','0.0','0.00','0.000','0.0000','0.00000','0.000000']
function init(i,title,widths,note){
 const s=sheets[i],n=widths.length, end=str(n)
 last[tabs[i]]=end
 s.showGridLines=false
 let a=s.getRange('A2:'+end+(s.name==='Spectrum'?98:42))
 a.format.font=font();a.format.verticalAlignment='center';a.format.rowHeight=14
 s.getRange('A1').format.columnWidth=2.83203125
 widths.forEach((w,k)=>s.getCell(1,k+1).format.columnWidthPx=w)
 s.getRange('B2').values=[[title]]
 s.getRange('B2:'+end+'2').format.borders={bottom:{style:'thin',color:'#91AFC0'}}
 s.getRange('B2').format.font=font({bold:true,size:14})
 s.getRange('B2').format.rowHeight=24;s.getRange('B3').values=[[tabs[i]]]
 s.getRange('B3').format.font=font({color:blue,bold:true})
 s.getRange('B5').values=[[note]];s.getRange('B5').format.font=font({italic:true})
 return s
}
function text(s,r,t){s.getCell(r-1,1).values=[[t]]}
function band(s,r,t){
 text(s,r,t);s.getCell(r-1,0).values=[['x']];s.getCell(r-1,0).format.font=font({color:'#BAC5CE'})
 const a=s.getRange('B'+r+':'+last[s.name]+r)
 a.format.fill=navy;a.format.font=font({bold:true,color:'#FFFFFF'});a.format.rowHeight=18
 s.getCell(r,0).format.rowHeight=6
}
function table(s,r,label,cols,rows,formats=[]){
 band(s,r,label)
 const n=cols.length,m=rows.length
 let h=s.getRangeByIndexes(r+1,1,1,n)
 h.values=[cols];h.format.fill='#F2F2F2';h.format.horizontalAlignment='center'
 h.format.font=font({bold:true});h.format.wrapText=true;h.format.rowHeight=30
 headers.push(s.name+'!B'+(r+2)+':'+str(n)+(r+2))
 let a=s.getRangeByIndexes(r+2,1,m,n)
 a.values=rows;a.format.font=font();a.format.verticalAlignment='center';a.format.rowHeight=14
 formats.forEach((f,k)=>{
    if(f==null)return
    bodies.push(s.name+'!'+str(k+1)+(r+3)+':'+str(k+1)+(r+2+m))
    const c=a.getColumn(k);c.setNumberFormat(fmt[f]??f);c.format.horizontalAlignment='right'
 })
 a.format.borders={bottom:{color:'#B4CAD5',style:'thin'}}
}
function warn(s,range,t=1,op='greaterThan'){
 s.getRange(range).conditionalFormats.add('cellIs',{operator:op,formula:t,format:{fill:'#FBE6E1',font:{color:'#912D19',bold:true}}})
}

const pend='Pending',none='No CHS',num='#,##0.00',sci='0.000E+00'
const vals=(r,keys,def=pend)=>keys.split(' ').map(k=>{if(!r || r[k]==null || r[k]==='')return def;const v=Number(r[k]);assert(Number.isFinite(v),k);return v})
function freeze(s){s.freezePanes.freezeRows(9);long.push(s.name)}
function memo(s,i,t){text(s,i,t);s.getRange('B'+i).format.font=font({italic:true})}
function hold(s){s.getRange('B5').format.font=font({bold:true,italic:false,color:'#943818'})}
function mark(s,range,t=1){const [a,b]=range.split(':'),i=Number(a.slice(1)),j=Number(b.slice(1)); for(let k=i;k<=j;k++){ if(s.name==='Drift'?!ps[k-i][3]:!plate[models[k-i]])continue;warn(s,a[0]+k+':'+b[0]+k,t)}}
const ps=models.flatMap(m=>['ULS','SLS'].flatMap(state=>['X','Y'].map(axis=>[m,state,axis,periods.find(r=>r.layout===m && r.state===state && r.axis===axis)])))
const sm=init(0,'Damped outriggers across seven building layouts',[112,140,125,125,140,140,110,130],'HOLD    Resolve member detailing and force transfer before earthquake peak tests or full Northridge histories.')
sm.tabColor='#AD4B24';hold(sm)
table(sm,7,'Ultimate limit state (ULS)    /    Equivalent static method (ESM) for comparison only',
 ['Layout','Active weight (kN)','Adopted X (s)','Adopted Y (s)','ESM shear X (kN)','ESM shear Y (kN)','Stages done of 13','Spectrum cases of 12'],models.map(()=>Array(8).fill(null)),[null,num,4,4,num,num,0,0])
table(sm,18,'Interfaces requiring separate verification    /    Common frame, unchanged openings and no brace ribs',
 ['Layout','CHS braces','FVD legs','Shared feet','Peak tension (kN)','Min. signed axial (kN)','Coupling steel ratio','Forced transfer index'],models.map(()=>Array(8).fill(null)),[null,0,0,0,num,num,4,3])
band(sm,29,'Reading the results')
text(sm,31,'U800 uses M45 concrete, 800 × 1,000 mm beams, 1,300 mm square columns, CHS 406.4 × 20 mm and 36 mm wall plates.')
text(sm,32,'At 5.05 m, 24 ends exceed 4 MPa in Balance. Revised ends clears all 24 using bars up to Ø40. The 804 lane clashes remain.')
text(sm,33,'M0 has no devices. M2 uses only fluid viscous damper (FVD) legs. Both have no circular hollow section (CHS) braces.')
text(sm,34,'Frame lists failures by trial. Receivers covers the posts and slab. Transfer and Returns give the local anchorage limits.')
text(sm,35,'Gravity separates full gravity loads from seismic weight. Periods and Drift give both ULS and serviceability (SLS) results.')
text(sm,36,'Spectrum compares support and inertia forces. Sources lists model hashes. Balance checks revised cages and routing.')
const g=init(1,'Gravity reactions and active seismic weight',[105,135,120,132,133,135,136,113,135],'Build/Weights.csv    /    D denotes dead load and L denotes live load. Loads and reactions are in kN.')
table(g,7,'Full gravity and mass ledger    /    Reaction minus applied load tests vertical balance at 32 physical supports',
 ['Layout','Dead load D','Live load L','D + L','Reaction','Residual','D + 0.3L','Base exclusion','Table 5-1 active'],models.map(m=>[m,...vals(weights[m],'dead_kN live_kN'),null,...vals(weights[m],'reactions_kN'),null,...vals(weights[m],'model_D_03L_kN removed_at_base_kN'),null]),[null,num,num,num,num,sci,num,num,num])
for(let i=10;i<=16;i++){for(const [c,f]of [['E','=C'+i+'+D'+i],['G','=F'+i+'-E'+i],['J','=H'+i+'-I'+i]])g.getRange(c+i).formulas=[[f]]}
table(g,18,'Capacity load, level 25 weight components and initial P-Delta ratios',
 ['Layout','D + 0.5L (kN)','Other (kN)','Roof (kN)','Plated piers','Initial X','Initial Y'],models.map(m=>[m,...vals(weights[m],'capacity_D_halfL_kN level25_other_kN level25_roof_kN plated_piers initial_X initial_Y')]),[null,num,num,num,0,5,5])
memo(g,29,'Level 25 other and roof entries follow the source classifications. The base exclusion applies only to the active seismic weight.')
const p=init(2,'Period selection and base shear',[73,74,74,95,113,105,104,108,154,122,100,102,98],'Build/Periods.csv    /    Each direction uses the lower of its Rayleigh period and 1.25 times its empirical period.')
table(p,7,'The eligibility flag follows each axis and limit state in the saved ESM result.',
 ['Layout','State','Axis','Aw (m²)','Empirical (s)','Cap (s)','Rayleigh (s)','Adopted (s)','Governing method','Base shear (kN)','Modal T1 (s)','Modal mass (%)','ESM eligible'],ps.map(([m,st,axis,r])=>[m,st,axis,...vals(r,'Aw_m2 empirical_s cap_s rayleigh_s used_s'),r?.method??pend,...vals(r,'ESM_kN T1_s mass_pct'),r?.ESM_eligible??pend]),[null,null,null,5,5,5,5,5,null,num,5,3])
p.getRange('J10:J37').format.horizontalAlignment='center';p.getRange('N10:N37').format.horizontalAlignment='center';freeze(p)
memo(p,39,'Aw is the effective wall area used in the empirical expression. T1 is the first modal period. Mass is cumulative for 40 modes.')
const d=init(3,'Storey drift and second-order effects',[72,72,72,100,99,98,108,101,101,359],'Build/Periods.csv    /    Drift and limit are in percent. The ratio divides the reported drift by the corresponding limit.')
table(d,7,'Worst storey in each ESM direction    /    Maximum theta may occur at a different storey.',
 ['Layout','State','Axis','Drift (%)','Limit (%)','Drift ratio','Storey','P-Delta ratio','Max. theta','Case'],ps.map(([m,st,axis,r])=>[m,st,axis,...vals(r,'drift_pct limit_pct'),r?null:pend,...vals(r,'floor pdelta theta'),r?.case??pend]),[null,null,null,4,2,4,0,5,5])
ps.forEach(([m,st,a,r],i)=>{if(r)d.getRange('G'+(i+10)).formulas=[['=E'+(i+10)+'/F'+(i+10)]]})
mark(d,'G10:G37');freeze(d)
const sp=init(4,'Response spectrum equilibrium at 5% damping',[77,70,218,85,101,120,134,128,136,122,96],'Build/Spectrum.csv    /    Complete quadratic combination (CQC) follows the modal support correction. Errors are already percentages.')
table(sp,7,'Modal response spectrum method (MRSM)    /    Compare both corrected errors with the project tolerance of 0.001%.',
 ['Layout','State','Case','Frames','Peak drift (%)','Mode error (%)','Inertia (kN)','Raw support (kN)','Corrected support (kN)','CQC error (%)','Scale'],spec.length?spec.map(r=>[r.layout,r.state,r.case,...vals(r,'frames peak_drift_pct corrected_mode_pct inertia_CQC_kN raw_support_CQC_kN corrected_support_CQC_kN'),null,...vals(r,'scale')]):models.map(m=>[m,pend,pend,...Array(8).fill(pend)]),[null,null,null,0,4,sci,num,num,num,sci,5])
if(spec.length){sp.getRange('K10').formulas=[['=100*ABS(H10-J10)/H10']];sp.getRange('K10:K93').fillDown();warn(sp,'K10:K93',.001);warn(sp,'G10:G93',.001);freeze(sp)}
memo(sp,spec.length?95:18,spec.length?'Corrected support includes the tangent increment. The mode error is the largest imbalance among relevant modes.':'The current audit has yet to report 84 spectrum cases. No prior equilibrium results are substituted.')

const f=init(5,'Frame checks for a common reinforcement schedule',[217,115,100,98,103,103,115,110,110,110],'Frame/U800All/Trials.csv    /    HOLD    Rows compare reinforcement and load sharing. Failure counts refer to the reported checks.')
hold(f)
table(f,7,'Member checks    /    Failure counts above zero require review.',
 ['Trial','Share','Beam zones','Failed zones','Column failures','Joint failures','Uncapped beams','Uncapped columns','Peak stress (MPa)','Beam'],frame.length?frame.map(r=>[r.trial,...vals(r,'share beam_zones failed_B failed_C failed_J uncapped_B uncapped_C peak_MPa'),Number(r.beam)]):[[pend,...Array(9).fill(pend)]],[null,3,0,0,0,0,0,0,4,0])
if(frame.length){
 warn(f,'E10:I'+(9+frame.length),0)
 const n=frame.length+12
 table(f,n,'Peak member ratios and reinforcement percentages    /    SCWB is the strong column, weak beam ratio excluding the roof.',
 ['Trial','Beam bending','Beam pull','Beam gross (%)','Column use','Column gross (%)','Min. SCWB','Joint steel index','Column','Level'],frame.map(r=>[r.trial,...vals(r,'max_B_bending max_B_pull max_B_gross_pct max_C_use max_C_gross_pct min_nonroof_SCWB max_joint_steel'),Number(r.column),...vals(r,'level')]),[null,5,5,3,4,3,4,4,0,0])
 warn(f,'F'+(n+3)+':F'+(n+2+frame.length),1);warn(f,'I'+(n+3)+':I'+(n+2+frame.length),1);warn(f,'C'+(n+3)+':D'+(n+2+frame.length),1)
 memo(f,n+4+frame.length,'Use Bars300 for the floor summary. Keep the uncapped counts visible when reviewing capped trial results.')
 if(frame.length>12)freeze(f)
}else memo(f,12,'Current member envelopes are pending. No earlier beam width or partial trial has been used to infer a U800 pass.')
if(routes.length){
 const n=frame.length*2+19
 table(f,n,'Alternative bar routing    /    Keep these layouts separate from the section checks above.',
 ['Trial','Axis faces','Through crossings','Cross conflicts','Min. cross (mm)','Clashes','Below 25 mm','Unequal bars','Terminals','Shift (mm)'],routes.map(r=>[r.trial,...vals(r,'joint_axis_faces through_crossings cross_conflicts min_cross_mm geometric_clashes below_25 unequal_opposing_bars terminal peak_shift_mm')]),[null,0,0,0,2,0,0,0,0,2])
 warn(f,'G'+(n+3)+':H'+(n+2+routes.length),0)
 memo(f,n+4+routes.length,'Frame/U800All/Routes.csv    /    A clear beam crossing can still conflict with the column cage or terminal bars.')
}
const rc=init(6,'Brace actions, shared feet and device interfaces',[105,104,102,104,126,112,135,135,132,131],'Ends/Layouts.csv and Ends/FreshStatus.csv    /    CHS forces require all current action files. Reserved damper legs stay separate.')
table(rc,7,'Steel brace geometry and signed force envelopes    /    Counts of shared feet identify potential interfaces with dampers.',
 ['Layout','CHS braces','FVD legs','Shared feet','Cases received','Missing cases','Tension (kN)','Min. axial (kN)','Apex force (kN)','Foot force (kN)'],models.map(m=>{
 const r=fresh[m],ok=r&&Number(r.missing)===0
 return [m,...vals(geom[m],'CHS FVD_reserved shared_foot'),...vals(r,'cases missing'),...vals(ok&&+geom[m].CHS?r:null,'T_kN minimum_axial_kN apex_resultant_kN foot_resultant_kN',+geom[m].CHS?pend:none)]
}),[null,0,0,0,0,0,num,num,num,num])
table(rc,18,'Receiver counts across the brace and device interfaces',
 ['Layout','CHS receivers','FVD receivers','Combined','Shared'],models.map(m=>[m,...vals(geom[m],'CHS_receivers FVD_receivers common_receivers'),null]),[null,0,0,0,0])
for(let i=21;i<=27;i++)rc.getRange('F'+i).formulas=[['=C'+i+'+D'+i+'-E'+i]]
memo(rc,29,'Apex and foot values are resultant bounds. The building models omit the proposed hardware and its stiffness, mass and slip.')
memo(rc,30,'M4 and M6 need synchronized forces at shared feet. Device capacities and physical qualification remain open.')
if(receivers.length){
 table(rc,32,'Two-storey receiver sensitivity    /    Variable reaction split, provisional steel and concrete capacities',
 ['Layout','Stations','Post sites','Slab conflicts','Required fc (MPa)','4 faces at 30 MPa','2 faces at 30 MPa','Chord ratio','Bare post ratio'],receivers,[null,0,0,0,2,3,3,3,3])
 warn(rc,'E35:E40',0);warn(rc,'G35:J40',1);freeze(rc)
 memo(rc,42,'Ends/TwoLevels.csv    /    Maxima by column may occur at different joints. Keep the slab intact pending redesign and reanalysis.')
}
const tf=init(7,'Coupling reinforcement and plate transfer',[86,173,110,110,104,112,174,106,106,97,97],'HOLD    The diagonal area check cannot verify bar routes, fit or development. The 600 mm wall retains the original openings.')
hold(tf)
table(tf,7,'U800 replay per layout    /    Envelopes over 100 coupling beams and 225 plated piers',
 ['Layout','Peak coupling beam','Required (mm²)','Provided (mm²)','Steel ratio','Beams over 1','Forced path pier','Forced path index','Upper local index','Gross (MPa)','Net (MPa)'],models.map(m=>[m,...(plate[m]??Array(10).fill(pend))]),[null,null,num,num,4,0,null,3,3,2,2])
models.forEach((m,i)=>{if(plate[m])tf.getRange('F'+(10+i)).formulas=[['=D'+(10+i)+'/E'+(10+i)]]})
if(Object.keys(plate).length){mark(tf,'F10:F16');mark(tf,'G10:G16',0);mark(tf,'I10:J16')}
band(tf,18,'Boundary seats across all layouts    /    Common envelope of the 225 piers')
text(tf,20,'Gross section, 600 mm');text(tf,21,'Net concrete, 564 mm')
tf.getRange('D20:D21').values=[[bounds[0]??pend],[bounds[1]??pend]];tf.getRange('D20:D21').format.horizontalAlignment='right'
text(tf,23,'The forced path assigns all pier shear to the connector group. The local upper index uses the steel upper bound.')
text(tf,24,'These are separate sensitivity tests. Neither confirms actual transfer, local concrete resistance, welds or cyclic slip.')
text(tf,25,'Gross and net stresses are independent compression maxima. Boundary counts include the continuation rule along each pier stack.')
memo(tf,27,'Plate/U800_M0_Headers.csv and U800_M0_Piers.csv through M6, plus U800_CommonBoundaries.csv.')
if(flags.length){
 table(tf,29,'Coupling beam failures by end    /    Each row identifies the governing case. A change in diagonal angle requires a new check.',
  ['Layout','Coupling beam','End index','Angle (°)','Required (mm²)','Provided (mm²)','Missing steel (mm²)'],flags.map(r=>[...r.slice(0,6),null]),[null,null,0,2,num,num,num])
 flags.forEach((r,i)=>{tf.getRange('H'+(32+i)).formulas=[['=F'+(32+i)+'-G'+(32+i)]];tf.getRange('I'+(32+i)).values=[[r[6]]]})
 tf.getRange('I31').values=[['Case']];tf.getRange('I31:L31').format.fill='#F2F2F2';tf.getRange('I31').format.font=font({bold:true});tf.getRange('I31').format.horizontalAlignment='center'
 warn(tf,'H32:H'+(31+flags.length),0)
}
if(!flags.length){
 table(tf,29,'Diagonal groups at each end    /    Plate/Headers.csv and Jambs.csv',
 ['Storeys','Cell bars in order','Angle (°)','Area (mm²)','Both groups (%)','End reach (mm)','Leaf gap (mm)','Bend gap (mm)','Hoop index','Cell index'],[1,10,25].map((k,i)=>{const r=header.find(a=>+a.floor===k);return [['1–9','10–24','25'][i],r.db_order,...vals(r,'angle As two_groups_pct longest_cut_mm leaf_clear_mm min_corner_or_tail_gap link_index isolated_index')]}),[null,null,2,num,3,2,2,2,4,4])
 warn(tf,'J32:K34')
 memo(tf,36,'Each cell has four bars. The hoop index uses a common footprint. Each isolated cell exceeds one. Straight jamb tie routing remains open.')
}
const src=init(8,'Model identities and source coverage',[96,574,120,112,125],'Frame/Public/U800Gravity.csv    /    All seven model hashes are checked against a fixed U800 register at build time.')
table(src,7,'Build/Jobs.csv and Build/Spectrum.csv    /    Counts refer to this workbook snapshot.',
 ['Layout','Model SHA-256','Stages done','Period rows','Spectrum cases'],models.map(m=>[m,weights[m].model_sha256,jobs.filter(r=>r.layout===m&&r.status==='DONE').length,periods.filter(r=>r.layout===m).length,spec.filter(r=>r.layout===m).length]),[null,null,0,0,0])
band(src,18,'Traceability and scope')
text(src,20,'Build/ledger.py reconciles gravity and periods against the model register. Build/spectrum.py audits 40 modes for each spectrum case.')
text(src,21,'Frame/U800All, Frame/Balance and Frame/Face use identical action files. Revised ends uses the Face alternative.')
text(src,22,'Plate/replay.py checks each model identity. The two envelope indices address assumed paths and do not qualify connectors.')
text(src,23,'The original frame trial excludes trial receiver hardware. Revised load paths require a consistent building model before dynamic testing.')
text(src,24,'Read ULS and SLS separately. A complete set has 13 solver stages, four axis and state pairs and twelve spectrum cases per layout.')
const cage=init(9,'Bar clearances and joint routing by storey',[69,80,103,105,117,95,99,101,95,113,122],'Bars300    /    Build/BeamCages.csv, ColumnCages.csv and JointBands.csv are common to the seven layouts.')
table(cage,7,'Fe500 reinforcement at 30% share    /    Joint bands are top or bottom crossings if both bars continue through the joint.',
 ['Storey','Beam zones','Failed zones','Peak stress (MPa)','Min. row margin (mm)','Columns','Failed columns','Peak column ratio','Joint bands','Negative gap bands','Max. Y shift (mm)'],cages.length?cages:[Array(11).fill(pend)],[0,0,0,4,2,0,0,4,0,0,2])
if(cages.length){
 freeze(cage);warn(cage,'D10:D34',0);warn(cage,'H10:H34',0);warn(cage,'I10:I34',1);warn(cage,'K10:K34',0)
 memo(cage,36,'The row margin compares free spacing with the larger of 25 mm and the bar diameter. It excludes intersecting beam bars.')
 memo(cage,37,'A negative nominal gap is a potential clash if both bars continue. Check effective depth and anchorage after any Y shift.')
}
const col=init(10,'P36 connector transfer and boundary returns',[92,100,86,103,109,104,108,102,92,93,102,100],'HOLD    Plate/Critical.csv and Returns.csv compare elastic paths at expected steel shear. The RC stress levels are sensitivity inputs.')
hold(col)
table(col,7,'Stud demands at the governing pier of each width    /    Exchange and continuous steel return paths',
 ['Width (mm)','Path','RC (MPa)','Governing studs','Peak collective ratio','Peak shank ratio','Peak row (mm)','Stud force (kN)','Piers over 1','Total piers','Peak slip (mm)','Post-cap (mm)'],critical.map(r=>[Number(r.width),r.path,...vals(r,'RC_assumed_MPa shanks peak_collective_upper index peak_z q_kN over piers maxSlip maxPlastic')]),[0,null,1,0,4,4,0,2,0,0,4,4])
col.getRange('C10:C21').format.horizontalAlignment='center';warn(col,'G10:G21')
const selected=returns.filter(r=>+r.RC_assumed_MPa===3 && +r.spine_mm===100)
table(col,23,'Symmetric collector with a 100 mm steel spine and 3 MPa active concrete    /    Fixed-force assumptions only',
 ['Pier (mm)','Edge','Span (mm)','Depth (mm)','End force (kN)','Required (mm)','Axial ratio','Weld ratio','Jamb gap (mm)'],selected.map(r=>[Number(r.width),r.edge,...vals(r,'span available_depth single_end_kN required_mm axial_index end_weld_shear_index jamb_leaf_clear','No jamb')]),[0,null,0,0,num,2,4,4,1])
col.getRange('C26:C31').format.horizontalAlignment='center';warn(col,'H26:I31')
memo(col,33,'HBE and VBE denote horizontal and vertical boundary elements. A thicker steel return reduces clearance to the diagonal cage.')
memo(col,34,'Stud demand depends on relative slip. The collective shear criterion and local shank screen answer different questions.')
memo(col,35,'Build/Slip.csv uses an ideal shank force cap. The maximum slip and post-cap travel are sensitivity results. Neither is a verified capacity.')
if(monotone.length) memo(col,36,'Build/SlipOpenSees.csv    /    All 48 isolated monotonic slip controls agree within 0.000001 mm. Reversal and degradation remain open.')
if(clos.length)text(tf,38,'The two-row face return misses by '+Math.min(...clos.map(r=>+r.two_short_mm))+' to '+Math.max(...clos.map(r=>+r.two_short_mm))+' mm at the '+clos.length+' triggered seats. See Plate/Closures.csv for locations.')
const mem=init(11,'Slab, brace and wall checks by layout',[130,200,155,159,159,185],'Build/Panels.csv, Braces.csv and PierSizing.csv    /    Individual design checks use the current model hash for each layout.')
table(mem,7,'Member results    /    The work point ratio assumes the entire brace length is unsupported.',
 ['Layout','Source file','Members','Maximum ratio','Flags','Work point ratio'],member.map(r=>[r[0],r[1]+'.csv',...r.slice(2)]),[null,null,0,5,0,5])
for (const [i,r] of member.entries())if(typeof r[3]==='number'){
 warn(mem,'E'+(10+i),1);warn(mem,'F'+(10+i),0);if(r[5]!=null)warn(mem,'G'+(10+i),1)
}
memo(mem,32,'The wall screen selects steel for each layout separately. A common reinforcement schedule and boundary anchorage require further checks.')
memo(mem,33,'Slab checks cover 350 panels in each layout. Their local design load is 1.2D + 1.5L. Full gravity is a separate D + L check.')
freeze(mem)
const bal=init(12,'Fe500 beams and Fe550 columns    /    Section checks and routing',[94,90,78,92,102,104,103,98,86,78,82,74,86,81],'HOLD    Balance uses 5.35 m. Wall face shows 24 flags at 5.05 m. Revised ends clears the shear flags but has routing clashes.')
hold(bal)
const alt=balance[0]
table(bal,7,'Frame/Balance/Result.csv    /    Adopted span check at 5.35 m across 49 combinations for each of seven layouts',
 ['Changed zones','Beam flags','Column flags','Joint flags','Beam use','Column use','Peak shear (MPa)','Min. ratio','Critical column'],[vals(alt,'changed Bflags Cflags Jflags maxB maxC peak_tau min_ratio critical_column')],[0,0,0,0,6,5,4,4,0])
memo(bal,11,'Column case    '+alt.critical_case+'. The minimum ratio compares column and beam strengths.')
table(bal,13,'Frame/Balance/Lanes_Balanced.csv and Crossings_Balanced.csv    /    Counts overlap. Do not add the categories.',
 ['Axis faces','Regular conflicts','Crossings','X–Y clashes','Min. X–Y gap (mm)','Lane clashes','Below 25 mm','Unequal bars','Terminals','Column changes'],[vals(alt,'joint_axis_faces regular_conflicts through_crossings cross_conflicts min_cross_mm geometric_clashes below_25 unequal_opposing_bars terminal column_changes')],[0,0,0,0,1,0,0,0,0,0])
warn(bal,'E16',0);warn(bal,'F16',0,'lessThan');warn(bal,'G16:H16',0)
memo(bal,18,'Lane clashes count negative clearances after routing. The 25 mm spacing test includes these clashes. Crossings assume both beam bar sets continue.')
memo(bal,19,'Recheck anchorage, effective depths and joint confinement after rerouting. The alternative has no nonlinear qualification.')
memo(bal,20,'Counts and diameters describe trial beam bars. Link columns give the number of legs, bar diameter and spacing.')
table(bal,22,'Frame/Balance/BalancedEnds.csv    /    Revised beam zones at the adopted 5.35 m span, including matching regions',
 ['Beam','Zone','Level','Top bars','Top Ø (mm)','Bottom bars','Bottom Ø (mm)','New shear (MPa)','Old shear (MPa)','Use','Legs','Link Ø (mm)','Pitch (mm)','Status'],ends.map(r=>[+r.beam,r.zone,...vals(r,'level top top_db bottom bottom_db new_tau old_tau use links dia pitch'),r.status]),[0,null,0,0,0,0,0,4,4,5,0,0,0,null])
const wall=init(13,'Wall-face sensitivity    /    16 revised corner beams',[72,80,68,80,66,108,108,103,88,84,90,90,94,80],'HOLD    The original 5.05 m check flags 24 end zones on 12 beams. Beam 404 at level 12 reaches 4.1047 MPa. See Revised ends for the alternative.')
hold(wall)
text(wall,6,'The shorter span changes the capacity shear term. The check retains the largest of that value, analysis shear and brace pull. A positive excess exceeds the limit.')
table(wall,7,'Frame/Balance/CornerFace.csv    /    Capacity shear at the adopted 5.35 m span and the 5.05 m wall face, with other actions held',
 ['Beam','Zone','Level','Corner node','Wall axes','5.35 m shear (kN)','5.05 m shear (kN)','Governing V (kN)','Torsion (kN m)','Depth d (mm)','5.35 m (MPa)','5.05 m (MPa)','Excess (MPa)','Over limit'],corners.map(r=>[+r.beam,r.zone,+r.floor,+r.corner_node,r.wall_axes,...vals(r,'Vcapacity_535_kN Vcapacity_505_kN Vheld_kN T_kNm d_mm tau_535_MPa'),null,null,r.over_4_MPa==='True'?'Yes':'No']),[0,null,0,0,null,num,num,num,2,2,4,4,4,null])
wall.getRange('M10').formulas=[['=(1.05*I10+2*J10)*1000/(800*K10)']]
wall.getRange('N10').formulas=[['=M10-4']]
wall.getRange('M10:N57').fillDown()
warn(wall,'M10:M57',4);warn(wall,'N10:N57',0)
freeze(wall)
memo(wall,59,'Frame/Public/corner.py    /    Stress uses an 800 mm beam width and 1.0 m depth for the torsion term. The effective depth d varies with each cage.')
memo(wall,60,'This support-plane sensitivity uses the existing force envelope. Confirm the load path and effective support before adopting either span.')
const rev=init(14,'Revised Fe500 beam ends and Fe550 columns    /    5.05 m wall-face trial',[70,83,68,73,81,88,88,82,105,97,95,94,87,64,82,80],'HOLD    This alternative clears all 24 shear flags. The peak is 3.99785 MPa at beam 387, level 13. Routing still fails across 804 of 1,800 lanes.')
hold(rev)
table(rev,7,'Frame/Face/Result.csv    /    Only the sway shear term uses 5.05 m. These trial cages use beam bars up to 40 mm.',
 ['Beam flags','Column flags','Joint flags','Beam use','Column use','Min. column to beam ratio','Lanes','Lane clashes','Under 25 mm','X–Y clashes','Min. gap (mm)'],[vals(near,'Bflags Cflags Jflags maxB maxC min_ratio joint_axis_faces geometric_clashes below_25 cross_conflicts min_cross_mm')],[0,0,0,6,5,5,0,0,0,0,1])
warn(rev,'I10:K10',0)
memo(rev,12,'The geometric and 25 mm checks overlap. The X–Y check assumes both sets of bars continue at each crossing. Do not add the counts.')
memo(rev,13,'The margin subtracts the revised stress from 4 MPa. The largest stress leaves about 0.00215 MPa. Confirm the support plane, bar placement and anchorage.')
memo(rev,14,'The prior stresses use the Balance cages at the same wall face. Level, beam and zone identify the matching row in Wall face.')
table(rev,17,'Frame/Face/NearEnds.csv    /    The link columns show the number of legs, bar diameter and pitch',
 ['Beam','Zone','Level','Top bars','Top Ø (mm)','Bottom bars','Bottom Ø (mm)','Depth d (mm)','Capacity V (kN)','Prior (MPa)','Revised (MPa)','Margin (MPa)','Use','Legs','Link Ø (mm)','Pitch (mm)'],nearrows.map(r=>[+r.beam,r.zone,...vals(r,'floor top top_db bottom bottom_db d_mm cap_kN before tau_MPa'),null,...vals(r,'use legs link_dia_mm pitch_mm')]),[0,null,0,0,0,0,0,2,num,5,5,5,6,0,0,0])
rev.getRange('M20').formulas=[['=4-L20']]
rev.getRange('M20:M67').fillDown()
warn(rev,'K20:K67',4)
function direct(range,rows){sm.getRange(range).formulas=rows.map(r=>r.map(c=>'='+c));links.push('Summary!'+range)}
direct('B10:I16',models.map((m,i)=>{const n=10+i,k=10+4*i;return ['Gravity!B'+n,'Gravity!J'+n,'Periods!I'+k,'Periods!I'+(k+1),'Periods!K'+k,'Periods!K'+(k+1),'Sources!D'+n,'Sources!F'+n]}))
direct('B21:I27',models.map((m,i)=>['Receivers!B','Receivers!C','Receivers!D','Receivers!E','Receivers!H','Receivers!I','Transfer!F','Transfer!I'].map(x=>x+(10+i))))
warn(sm,'H10:H16',13,'lessThan');warn(sm,'I10:I16',12,'lessThan')
if(Object.keys(plate).length)mark(sm,'H21:I27')
wb.recalculate()
assert(Math.abs(Number(sm.getRange('C10').values[0][0])-Number(weights.M0.active_Table5_kN))<1e-6)
const original=Number(g.getRange('I10').values[0][0])
g.getRange('I10').values=[[original+100]]
wb.recalculate()
assert(Math.abs(Number(sm.getRange('C10').values[0][0])-Number(weights.M0.active_Table5_kN)+100)<1e-6)
g.getRange('I10').values=[[original]]
wb.recalculate()
await fs.writeFile('meta.json',JSON.stringify({last,headers,long,bodies,links}))
console.log((await wb.inspect({kind:'table',range:'Summary!B9:I16',include:'values,formulas',maxChars:500})).ndjson)
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:20}})).ndjson)
for(const [i,t] of sheets.entries()){
 const pic=await wb.render({sheetName:t.name,range:'A1:'+last[t.name]+([37,30,19,19,19,routes.length?frame.length*2+25+routes.length:Math.min(43,18+frame.length*2),receivers.length?43:31,Math.max(39,Math.min(42,33+flags.length)),25,38,37,34,31,24,26][i]),scale:.92,format:'png'})
 await fs.writeFile('sheet'+i+'.png',new Uint8Array(await pic.arrayBuffer()))
}
await(await SpreadsheetFile.exportXlsx(wb)).save('Working.xlsx')

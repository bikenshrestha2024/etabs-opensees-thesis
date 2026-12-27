import {Workbook,SpreadsheetFile} from '@oai/artifact-tool'
import fs from 'node:fs/promises'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const {family,size_summary,plate_summary,stations,height,models,weights,components,floors,paths,periods,members,beams,cols,caps,heads,trials,receivers,contact,piers,jobs,factors,spec}=JSON.parse(readFileSync(0,'utf8'))
const wb=Workbook.create()
const tabs=['Summary','Gravity','Floors','Weights','Paths','Periods','Members','Beams','Columns','Diagonals','Receivers','Contact','Cases','Spectrum','Sources','Bearing','Trials']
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
    if(f==null){
       if(k>0 && formats[k-1]!=null)a.getColumn(k).format.horizontalAlignment='center'
       return
    }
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
const max=(a,k)=>Math.max(...a.map(r=>+r[k])),n=m=>m+10,block=(i,c)=>'SUM(Floors!'+c+(10+25*i)+':'+c+(34+25*i)+')'
const tableData=(s,cap,cols,data,formats)=>{table(s,7,cap,cols,data,formats);if(data.length>20)freeze(s)}
const end=rows=>9+rows.length
const sm=init(0,family+' research results for M0 to M6 with '+caps.width_mm+' × '+caps.depth_mm+' mm beams',[126,130,133,133,124,126,112,110],'HOLD    Earthquake histories await resolution of the member and connection checks. Receiver locations remain provisional.')
sm.getRange('B5').format.font=font({bold:true,color:'#943818'})
tableData(sm,'Gravity and seismic weights with ULS equivalent static comparisons',['Layout','Dead (kN)','D + L (kN)','Seismic (kN)','X time (s)','Y time (s)','X drift (%)','Y drift (%)'],models.map(()=>Array(8).fill(null)),[null,num,num,num,4,4,4,4])
table(sm,18,'Exceptions and completed analyses across the seven layouts',['Beam zones','Both ends','Columns at 4%','Diagonals','Net receivers','Short piers','Stages done','Cases'],[Array(8).fill(null)],Array(8).fill(0))
warn(sm,'B21:G21',0)
memo(sm,23,'Both beam counts cover the same zones. The second applies the maximum pull at both ends. The 4.4% column trial is for sensitivity only.')
memo(sm,24,'The receiver count uses net gravity bearing at 30 MPa. Short piers have a length-to-thickness ratio below four.')
table(sm,26,'Peak demand divided by capacity and outstanding detailing checks',['Beam','Column','Diagonal','Net receiver','Contact at 50%','IS shear flags','Wall gaps <25 mm','Faces on hold'],[[null,null,null,null,null,null,+caps.wall_under25,+caps.wall_terminal_faces_on_hold]],[6,6,6,6,6,0,0,0])
warn(sm,'B29:F29');warn(sm,'G29:I29',0)
memo(sm,31,'Frame/Result.csv supplies wall gaps and terminal faces. Contact uses half the effective length. Members lists the separate IS shear checks.')
memo(sm,32,'Beams, Columns and Diagonals list exceptions first. Bearing identifies the affected receiver nodes. Scenarios may overlap.')
table(sm,34,'Frame/Result.csv. Lower bounds on effective depth use the minimum sway forces.',['Support (mm)','Support >955','Support >1,000','Both ends (mm)','Both >955','Both >1,000','Joint flags','D cages'],[[...vals(caps,'SUPPORT_d_bound_mm SUPPORT_d_over955 SUPPORT_d_over1000 BOTH_MAX_d_bound_mm BOTH_MAX_d_over955 BOTH_MAX_d_over1000 Jflags'),null]],[2,0,0,2,0,0,0,0])
sm.getRange('I37').formulas=[['=COUNTIFS(Columns!D10:D'+end(cols)+',"D")']]
warn(sm,'C37:D37',0);warn(sm,'F37:H37',0)
memo(sm,39,'Depth counts refer to beam zones. The 955 mm and 1,000 mm comparisons use the same lower bound for each pull assumption.')
const g=init(1,'Gravity and active seismic weight in kN',[81,123,110,124,123,123,119,130,130,119],'NBC 105:2025 Table 5-1. Seismic weight includes 30% of occupied live load. The capacity check includes half of both live loads.')
tableData(g,'Build/Weights.csv    /    Reaction minus D + L gives the gravity residual',['Layout','D','L','D + L','D + 0.5L','D + 0.3L occupied','Base exclusion','Active weight','Reaction','Residual'],
models.map(m=>[m,null,null,null,null,null,+weights[m].removed_at_base_kN,null,+weights[m].reactions_kN,null]),[null,num,num,num,num,num,num,num,num,sci])
table(g,18,'Contributions from Floors and Weights in kN',['Layout','Self','Wall lines','Finish','Partitions','Occupied','Roof','Live for mass'],models.map(m=>[m,...Array(7).fill(null)]),[null,num,num,num,num,num,num,num])
memo(g,23+models.length,'The base exclusion removes horizontal mass on the original fixed nodes. The active base mesh remains in the model.')
const fl=init(2,'Load assignment at each level',[79,78,92,85,86,95,90,96,103,94,99,121],'Build/Assignments.csv. Each wall line spans 6 m. Floor finish and partition loads each equal 1.5 kN/m² on all 25 levels.')
tableData(fl,'Loads in kN    /    The total excludes structural self-weight. The mass column is the participating live load only.',
['Layout','Level','Area (m²)','7 kN/m lines','4 kN/m lines','Wall','Finish','Partition','Occupied','Roof','Live for mass','Superimposed D + L'],
floors.map(r=>[r.layout,...vals(r,'level area_m2 wall7_spans wall4_spans line_wall_kN finish_kN partition_kN occupied_kN roof_kN factored_live_for_mass_kN'),null]),[null,0,0,0,0,0,0,0,0,0,0,0])
fl.getRange('M10:M'+end(floors)).formulas=floors.map((_,i)=>['=SUM(G'+n(i)+':K'+n(i)+')'])
const wt=init(3,'Structural self-weight in kN',[77,115,116,116,105,110,112,103,103,102,95,120],'Build/Components.csv. The 600 mm wall has 564 mm net concrete and a 36 mm steel plate. Device host weight is a reserve.')
tableData(wt,'Total self-weight includes the embedded plate, studs and receiver allowances',
['Layout','Beams','Columns','Slabs','Coupling beams','Wall concrete','P36 steel','CHS','FVD reserve','Receivers','Studs','Total self'],
models.map(m=>[m,...vals(components[m],'Beams_kN Columns_kN Slabs_kN Coupling_beams_kN Wall_concrete_kN P36_kN CHS_kN Device_host_reserve_kN Receiver_kN Studs_kN'),null]),[null,num,num,num,num,num,num,num,num,num,num,num])
wt.getRange('M10:M16').formulas=models.map((_,i)=>['=SUM(C'+n(i)+':L'+n(i)+')'])
table(wt,18,'Plate substitution and mesh weight    /    The net increment is already in the structural total.',
['Layout','Plate gain (kN)','Active base (kN)','Mass nodes','Assignments'],models.map(m=>[m,...vals(components[m],'net_plate_increment_kN active_base_mesh_kN mass_nodes objects_patterns')]),[null,num,num,0,0])
table(wt,29,'Ends/Summary.csv. Receiver mass redistribution by layout. Heights are measured from the lower level.',
['Layout','Side (m)','Head (m)','Floor Δ (kN)','Moment Δ (kNm)','Receiver (kN)','Height Δ (m)'],
models.map(m=>[m,...vals(height[m],'side_m head_m peak_floor_shift_kN increase_kNm'),null,null]),[null,3,3,num,num,num,5])
wt.getRange('G32:H38').formulas=models.map((m,i)=>['=K'+n(i),'=IFERROR(F'+(32+i)+'/G'+(32+i)+',"n.a.")'])
memo(wt,40,'The floor change is the largest redistribution. M0 has no receivers, so it has no centre-of-mass shift.')
const path=init(4,'Unfactored loads at the supports',[78,138,95,119,119,119,109,104,104,104,91],'Build/Paths.csv. The area rate applies only to the loaded floors. Wall lines and structural weight have no area rate.')
tableData(path,'Residual equals reaction minus independent load    /    Shares describe the final transfer into upright members.',
['Layout','Pattern','Rate (kN/m²)','Applied (kN)','Independent (kN)','Reaction (kN)','Residual (kN)','Beams (%)','Braces (%)','Slab (%)','Result'],
paths.map(r=>[r.layout,r.pattern,r.floor_kN_m2?+r.floor_kN_m2:null,...vals(r,'applied_kN independent_kN supports_kN'),null,...vals(r,'beams_bring_percent braces_bring_percent slab_brings_percent'),r.status]),[null,null,1,num,num,num,sci,3,3,3,null])
path.getRange('H10:H'+end(paths)).formulas=paths.map((_,i)=>['=G'+n(i)+'-F'+n(i)])
const per=init(5,'ULS and SLS reference periods and drift',[85,70,80,110,104,102,112,100,94,105,108,110],'Build/Periods.csv. Equivalent static results are comparative only. The adopted period is the lesser of Rayleigh and the empirical cap.')
tableData(per,'Periods in seconds and drift in percent',['Layout','Axis','State','1.25 cap','Rayleigh','Adopted','ESM (kN)','Drift (%)','Limit (%)','Floor','P-Delta factor','Modal mass (%)'],periods.map(r=>[r.layout,r.axis,r.state,...vals(r,'cap_s rayleigh_s'),null,...vals(r,'ESM_kN drift_pct limit_pct floor pdelta mass_pct')]),[null,null,null,5,5,5,num,5,3,0,5,3])
per.getRange('G10:G'+end(periods)).formulas=periods.map((_,i)=>['=MIN(E'+n(i)+':F'+n(i)+')'])
const me=init(6,'Member strength and slab service checks',[92,115,110,211,130,98,131,115],'Build/Panels.csv, Braces.csv and PierSizing.csv. The separate IS shear counts do not enter the primary ratio.')
tableData(me,'Pier sizing varies by layout. The full brace length gives the separate work point ratio. Blank cells are inapplicable.',
['Layout','Group','Objects','Governing ID','Peak use','Flags','Work point use','IS shear flags'],members,[null,null,0,null,6,0,6,0])
warn(me,'F10:F30');warn(me,'G10:G30',0);warn(me,'I10:I30',0)
const be=init(7,'Fe550 beam zones for '+caps.width_mm+' × '+caps.depth_mm+' mm beams',[76,72,88,91,91,92,92,90,83,79,81,96,106,96,98,115,115],'Frame/Beams.csv. Top and bottom counts show outer + inner bars. The side count applies to each face. All bar dimensions are in mm.')
tableData(be,'Both ends applies the maximum pull at each end. Flags mark the exceptions recorded by the frame solver.',
['Level','Beam','Zone','Top bars','Top Ø','Bottom bars','Bottom Ø','Side bars','Side Ø','Legs','Link Ø','Pitch','Shear (MPa)','Peak use','Both ends','Source flag','Both ends flag'],
beams.map(r=>[+r.storey,r.beam,r.zone,r.top_outer+' + '+r.top_inner,+r.top_diameter_mm,r.bottom_outer+' + '+r.bottom_inner,...vals(r,'bottom_diameter_mm side_each side_mm links tie_mm pitch_mm tau_MPa use max_pull_use'),r.reason?'Flag':'',r.max_pull_reason?'Flag':'']),[0,null,null,null,0,null,0,0,0,0,0,0,5,6,6,null,null])
warn(be,'O10:P'+end(beams))
const col=init(8,'Fe550 columns and confinement',[70,77,80,79,79,86,99,84,83,87,89,103,108,93,106,102,98],'Frame/Columns.csv and ColumnSensitivity.csv. The 4.4% trial covers biaxial interaction only. Blank cells indicate no trial.')
tableData(col,'1,300 mm square section    /    Longitudinal counts include the corners once. Dimensions in mm.',
['Level','Column','Cage','Ø36','Ø40','Bars','Steel (%)','Hoop Ø','Legs','End pitch','Mid pitch','End length','Peak use','Biaxial','Trial steel (%)','Trial biaxial','Flag'],
cols.map(r=>[+r.storey,r.column,r.cage,...vals(r,'n36 n40 bars'),100*r.steel_ratio,...vals(r,'hoop_mm legs spacing_mm middle_spacing_mm confined_length_mm use bending_use'),trials[r.column]?100*trials[r.column].trial_ratio:null,trials[r.column]?+trials[r.column].trial_biaxial:null,r.reason?'Flag':'']),[0,null,null,0,0,0,5,0,0,0,0,0,6,6,5,6,null])
warn(col,'N10:O'+end(cols))
const di=init(9,'Coupling beam diagonals by opening',[73,63,209,74,72,88,91,107,110,94,85,92,92],'Plate/Headers.csv. Each group runs diagonally across a 600 × 1,500 mm beam. The assumed anchorage length needs independent verification.')
tableData(di,'Required and provided areas apply to each diagonal. Anchorage margins exclude adjacent jamb hooks.',
['Layout','Level','Beam','Face','Bars','Ø (mm)','Angle (°)','Required (mm²)','Provided (mm²)','Use','Link Ø (mm)','Pitch (mm)','Seat left (mm)'],
heads.map(r=>[r.layout,+r.floor,r.beam,...vals(r,'face bars_per_diagonal db_mm angle_deg As_req_mm2 As_mm2'),null,...vals(r,'link_mm link_pitch_mm seat_margin_mm')]),[null,0,null,0,0,0,3,num,num,6,0,3,3])
di.getRange('K10:K'+end(heads)).formulas=heads.map((_,i)=>['=IFERROR(I'+n(i)+'/J'+n(i)+',"n.a.")'])
warn(di,'K10:K'+end(heads))
const rec=init(10,'Receiver demand and bearing sensitivities',[255,100,109,97,110,98,98,117],'Ends/Checks.csv. Rows describe overlapping checks. The net gravity check at 30 MPa is the basis of the summary.')
tableData(rec,'Original check names identify the scenario. The layout and node locate the peak ratio.',['Scenario','Checks','Peak use','Over 1','Share over 1','Layout','Node','Status'],receivers.map(r=>[r.check,+r.count,+r.peak,+r.exceed,null,r.layout,r.node,r.status]),[null,0,6,0,'0.0%',null,null,null])
rec.getRange('F10:F'+end(receivers)).formulas=receivers.map((_,i)=>['=IFERROR(E'+n(i)+'/C'+n(i)+',"n.a.")'])
warn(rec,'D10:D'+end(receivers));warn(rec,'E10:E'+end(receivers),0)
const ct=init(11,'Concrete contact and short pier geometry',[85,254,122,134,130,129,117,125,105],'Plate/Contact.csv and Build/PierSizing.csv. Concrete contact remains under review. The two lengths describe the individual pier.')
const idx=new Map(piers.map(r=>[r.layout+'|'+r.pier,r]))
tableData(ct,'Demand divided by capacity for two effective contact lengths. L/t below four flags a short pier.',['Layout','Pier','Shear (kN)','Use at 75%','Use at 50%','Contact needed (mm)','L (mm)','t (mm)','L/t'],contact.map(r=>[r.layout,r.pier,...vals(r,'V_kN effective_75pct_use effective_50pct_use required_contact_mm'),...vals(idx.get(r.layout+'|'+r.pier),'length_mm thickness_mm'),null]),[null,null,num,6,6,3,0,0,4])
ct.getRange('J10:J'+end(contact)).formulas=contact.map((_,i)=>['=H'+n(i)+'/I'+n(i)])
warn(ct,'E10:F'+end(contact));warn(ct,'J10:J'+end(contact),4,'lessThan')
const ca=init(12,'Vertical load in each combination',[84,75,385,130,88,85,85,133,120,119],'Build/AppliedFactors.csv. Factors apply to dead, occupied live and roof live loads separately. All load totals are in kN.')
tableData(ca,'The residual compares the calculated load with the model input.',['Layout','State','Case','Action','Dead','Occupied','Roof','Total','Applied','Residual'],factors.map(r=>[r.layout,r.state,r.case,r.action,...vals(r,'dead_factor ordinary_factor roof_factor'),null,+r.vertical_kN,null]),[null,null,null,null,1,1,1,num,num,sci])
ca.getRange('I10:I'+end(factors)).formulas=factors.map((r,i)=>{const j=models.indexOf(r.layout);return ['=F'+n(i)+'*Gravity!$C$'+n(j)+'+G'+n(i)+'*Gravity!$G$'+(21+j)+'+H'+n(i)+'*Gravity!$H$'+(21+j)]})
ca.getRange('K10:K'+end(factors)).formulas=factors.map((r,i)=>['=I'+n(i)+'-J'+n(i)])
const sp=init(13,'Response spectrum drift and equilibrium',[90,80,129,129,146,146,155,122,139],'Build/Spectrum.csv. The relative difference compares corrected support shear with inertia shear after complete quadratic combination (CQC).')
tableData(sp,'Spectrum cases by limit state and eccentricity',['Layout','State','Case','Drift (%)','Inertia (kN)','Corrected (kN)','Difference (%)','Scale','Raw (kN)'],spec.map(r=>[r.layout,r.state,r.case,...vals(r,'peak_drift_pct inertia_CQC_kN corrected_support_CQC_kN'),null,+r.scale,+r.raw_support_CQC_kN]),[null,null,null,5,num,num,sci,5,num])
sp.getRange('H10:H'+end(spec)).formulas=spec.map((r,i)=>['=100*ABS(F'+n(i)+'-G'+n(i)+')/F'+n(i)])
const sr=init(14,'Model identities and study coverage',[90,585,107,111,104,97],'Build/Weights.csv, Components.csv and Jobs.csv. Model identifiers tie each layout to its completed stages.')
tableData(sr,'Each model includes the receiver and stud weights listed on Weights.',['Layout','Model SHA-256','Assignments','Mass nodes','Stages done','Cases'],models.map(m=>[m,weights[m].model_sha256,+components[m].objects_patterns,+components[m].mass_nodes,jobs.filter(r=>r.layout===m&&r.status==='DONE').length,null]),[null,null,0,0,0,0])
sr.getRange('G10:G16').formulas=models.map((m,i)=>['=COUNTIFS(Cases!$B$10:$B$'+end(factors)+',B'+n(i)+')'])
const bearing=init(15,'Column receiver bearing by layout and node',[82,86,90,79,83,82,103,101,107,109,118,127],'Ends/ColumnContact.csv. All ratios use the 30 MPa bearing sensitivity. Rows are sorted by net gravity demand divided by capacity.')
tableData(bearing,'The elastic estimate allows steel participation. Host and adverse loads are separate sensitivities.',
['Layout','Node','Column','Cage','CHS','FVD','Net gravity','Elastic','Host net','Adverse net','Diversion (kN)','Cylinder (MPa)'],
stations.map(r=>[r.layout,r.node,r.column,r.cage,...vals(r,'CHS FVD gravity_net_30 gravity_elastic_30 host_net_30 adverse_net_30 direct_diversion_required_kN minimum_cylinder_MPa')]),[null,null,null,null,0,0,6,6,6,6,num,3])
warn(bearing,'H10:K'+end(stations))
const trial=init(16,'Column size and wall reinforcement sensitivities',[129,182,94,91,97,115,93,356],'Frame/ColumnSizing.csv. The columns use the same signed action sets at each size. Only the 1,300 mm columns belong to the analysed model.')
if(size_summary.length){
 tableData(trial,'Biaxial interaction at cage D locations. The reduction applies uniformly to the actions at the governing column.',
 ['Size (mm)','Steel ratio','Columns','Above 1','Peak use','Reduction (%)','Column','Governing case'],size_summary,[0,'0.0000%',0,0,6,4,null,null])
 warn(trial,'E10:E'+end(size_summary),0);warn(trial,'F10:F'+end(size_summary))
}else{
 memo(trial,10,'The frame schedule has no cage D locations.')
}
memo(trial,14,'All size trials stay within 4% longitudinal steel. The separate 4.4% interaction trial appears on Columns.')
table(trial,16,'Plate/Summary.csv. Each row compares one source field with its own reference. Alternative reinforcement checks overlap.',
 ['Table','Source field','Group','Records','Peak','Above limit','Limit','Governing member'],
 plate_summary.map(r=>[r.table,r.field,r.group,...vals(r,'scope peak above reference'),[r.layout,r.member].filter(Boolean).join('  ')]),[null,null,null,0,6,0,5,null])
warn(trial,'G19:G'+(18+plate_summary.length),0)
memo(trial,20+plate_summary.length,'Stress uses MPa and enlarged vertical steel uses percent. Other fields show demand divided by capacity.')
sm.getRange('B21:I21').formulas=[['=COUNTIFS(Beams!O10:O'+end(beams)+',">1")+COUNTIFS(Beams!Q10:Q'+end(beams)+',"Flag",Beams!O10:O'+end(beams)+',"<=1")','=COUNTIFS(Beams!P10:P'+end(beams)+',">1")+COUNTIFS(Beams!R10:R'+end(beams)+',"Flag",Beams!P10:P'+end(beams)+',"<=1")','=COUNTIFS(Columns!N10:N'+end(cols)+',">1")+COUNTIFS(Columns!R10:R'+end(cols)+',"Flag",Columns!N10:N'+end(cols)+',"<=1")','=COUNTIFS(Diagonals!K10:K'+end(heads)+',">1")','=COUNTIFS(Bearing!H10:H'+end(stations)+',">1")','=COUNTIFS(Contact!J10:J'+end(contact)+',"<4")','=SUM(Sources!F10:F16)','=SUM(Sources!G10:G16)']]
sm.getRange('B29:G29').formulas=[['=MAX(Beams!O10:O'+end(beams)+')','=MAX(Columns!N10:N'+end(cols)+')','=MAX(Diagonals!K10:K'+end(heads)+')','=MAX(Bearing!H10:H'+end(stations)+')','=MAX(Contact!F10:F'+end(contact)+')','=SUM(Members!I10:I30)']]
g.getRange('C21:I27').formulas=models.map((m,i)=>['=Weights!M'+n(i),...['G','H','I','J','K','L'].map(k=>'='+block(i,k))])
links.push('Gravity!C21:C27')
g.getRange('C10:G16').formulas=models.map((m,i)=>['=SUM(C'+(21+i)+':F'+(21+i)+')','=SUM(G'+(21+i)+':H'+(21+i)+')','=SUM(C'+n(i)+':D'+n(i)+')','=C'+n(i)+'+0.5*D'+n(i),'=C'+n(i)+'+I'+(21+i)])
g.getRange('I10:I16').formulas=models.map((m,i)=>['=G'+n(i)+'-H'+n(i)])
g.getRange('K10:K16').formulas=models.map((m,i)=>['=J'+n(i)+'-E'+n(i)])
links.push('Summary!B10:I16')
sm.getRange('B10:I16').formulas=models.map((m,i)=>[...['B','C','E','I'].map(k=>'=Gravity!'+k+n(i)),...['G','I'].flatMap(c=>[0,1].map(j=>'=Periods!'+c+(10+i*2+j)))])
const count=rec.getRange('C10')
count.values=[[0]];wb.recalculate()
assert.equal(rec.getRange('F10').values[0][0],'n.a.')
count.values=[[+receivers[0].count]]
wb.recalculate()
assert(Math.abs(sm.getRange('E10').values[0][0]-weights.M0.active_Table5_kN)<1e-6)
fl.getRange('K34').values=[[0]];wb.recalculate()
assert(Math.abs(sm.getRange('D10').values[0][0]-weights.M0.full_D_L_kN+720)<1e-6)
assert(Math.abs(sm.getRange('E10').values[0][0]-weights.M0.active_Table5_kN)<1e-6)
fl.getRange('K34').values=[[720]];wb.recalculate()
await fs.writeFile('meta.json',JSON.stringify({last,headers,long,bodies,links}))
console.log((await wb.inspect({kind:'table',range:'Summary!B9:I16',include:'values,formulas',maxChars:500})).ndjson)
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:20}})).ndjson)
for(const [i,t] of sheets.entries()){
 const pic=await wb.render({sheetName:t.name,range:'A1:'+last[t.name]+([39,30,16,40,16,16,30,15,15,15,end(receivers),15,15,15,16,16,21+plate_summary.length][i]),scale:.92,format:'png'})
 await fs.writeFile('sheet'+i+'.png',new Uint8Array(await pic.arrayBuffer()))
}
await(await SpreadsheetFile.exportXlsx(wb)).save('Working.xlsx')

import {Workbook,SpreadsheetFile} from '@oai/artifact-tool'
import fs from 'node:fs/promises'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const {models,weights,components,sources,floors,paths,periods,members,beams,cols,caps,heads,jamb,trans,ex,rc,rw}=JSON.parse(readFileSync(0,'utf8'))
const wb=Workbook.create()
const tabs=['Summary','Gravity','Floors','Weights','Paths','Periods','Members','Beams','Columns','Diagonals','Jambs','Transfer','Receivers','Sources']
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
const sm=init(0,'U800 loading and reinforcement for M0 to M6',[110,132,141,141,113,113,110,110],'HOLD    Receiver anchorage, local plate transfer and jamb hooks remain open. Earthquake histories have not started.')
sm.getRange('B5').format.font=font({bold:true,color:'#943818'})
tableData(sm,'M45 concrete and Fe550 reinforcement    /    Weight and ULS period checks',['Layout','Dead (kN)','D + L (kN)','Seismic (kN)','X time (s)','Y time (s)','X drift (%)','Y drift (%)'],models.map(()=>Array(8).fill(null)),[null,num,num,num,4,4,4,4])
table(sm,18,'Common 800 × 1,000 mm beams and 1,300 mm square columns    /    Frame/Result.csv',
['Beam flags','Column flags','Joint flags','Peak beam use','Peak column use','Max shear (MPa)','Min. strength ratio','Max steel (%)'],
[[...vals(caps,'Bflags Cflags Jflags maxB maxC peak_tau min_ratio'),100*caps.max_steel_ratio]],[0,0,0,6,6,5,4,5])
text(sm,23,'The minimum strength ratio compares columns with beams. Member capacities exclude the proposed steel receivers.')
table(sm,25,'Conditions for starting the bidirectional earthquake records    /    Local checks remain independent',
['Jambs with clashes','Wall conflicts','X–Y below 25 mm','Local stud ratio','Column ratio¹','Wall ratio²','Steel paths','Rebar tracks'],
[[jamb.filter(r=>+r.tail_collisions>0).length,+caps.wall_conflicts,+caps.cross_under25,max(trans,'elastic_index'),max(rc,'transfer_adjacent_30'),max(rw,'full_cap'),trans.length,+caps.joint_axis_faces]],[0,0,0,4,4,4,0,0])
warn(sm,'B28:D28',0);warn(sm,'E28:G28')
memo(sm,30,'¹ The 30 MPa bearing sensitivity includes the adjacent host envelope. ² The wall sensitivity assigns all host stress to the plate.')
memo(sm,31,'Projected bar tracks fit the faces. Crossing and anchorage checks are separate. Counts can overlap.')
memo(sm,32,'Each layout uses the accessible roof at 1.5 kN/m² for gravity. The mass source excludes roof live load.')
const g=init(1,'Gravity and active seismic weight in kN',[81,123,110,124,123,123,119,130,130,119],'NBC 105:2025 Table 5-1. Seismic weight includes 30% of occupied live load. The capacity check includes half of both live loads.')
tableData(g,'Build/Weights.csv    /    Reaction minus D + L gives the gravity residual',['Layout','D','L','D + L','D + 0.5L','D + 0.3L occupied','Base exclusion','Active weight','Reaction','Residual'],
models.map(m=>[m,null,null,null,null,null,+weights[m].removed_at_base_kN,null,+weights[m].reactions_kN,null]),[null,num,num,num,num,num,num,num,num,sci])
table(g,18,'Contributions from Floors and Weights in kN',['Layout','Self','Wall lines','Finish','Partitions','Occupied','Roof','Live for mass'],models.map(m=>[m,...Array(7).fill(null)]),[null,num,num,num,num,num,num,num])
memo(g,23+models.length,'The base exclusion removes horizontal mass on the original fixed nodes. The active base mesh remains in the model.')
const fl=init(2,'Load assignment at each level',[79,78,92,85,86,95,90,96,103,94,99,121],'Build/Assignments.csv. Each wall line spans 6 m. Floor finish and partition loads each equal 1.5 kN/m² on all 25 levels.')
tableData(fl,'Loads in kN    /    The total excludes structural self-weight. The mass column is the participating live load only.',
['Layout','Level','Area (m²)','7 kN/m lines','4 kN/m lines','Wall','Finish','Partition','Occupied','Roof','Live for mass','Superimposed D + L'],
floors.map(r=>[r.layout,...vals(r,'level area_m2 wall7_spans wall4_spans line_wall_kN finish_kN partition_kN occupied_kN roof_kN factored_live_for_mass_kN'),null]),[null,0,0,0,0,0,0,0,0,0,0,0])
fl.getRange('M10:M184').formulas=floors.map((_,i)=>['=SUM(G'+n(i)+':K'+n(i)+')'])
const wt=init(3,'Structural self-weight in kN',[77,115,116,116,105,110,112,103,103,120],'Build/Components.csv. The 600 mm wall has 564 mm net concrete and a 36 mm steel plate. Device host weight is a reserve.')
tableData(wt,'Total self-weight includes the embedded plate and excludes unapproved receiver assemblies',
['Layout','Beams','Columns','Slabs','Coupling beams','Wall concrete','P36 steel','CHS','FVD reserve','Total self'],
models.map(m=>[m,...vals(components[m],'Beams_kN Columns_kN Slabs_kN Coupling_beams_kN Wall_concrete_kN P36_kN CHS_kN Device_host_reserve_kN'),null]),[null,num,num,num,num,num,num,num,num,num])
wt.getRange('K10:K16').formulas=models.map((_,i)=>['=SUM(C'+n(i)+':J'+n(i)+')'])
table(wt,18,'Plate substitution and mesh weight    /    The net increment is already in the structural total.',
['Layout','Plate gain (kN)','Active base (kN)','Mass nodes','Assignments'],models.map(m=>[m,...vals(components[m],'net_plate_increment_kN active_base_mesh_kN mass_nodes objects_patterns')]),[null,num,num,0,0])
const path=init(4,'Unfactored loads at the supports',[78,138,95,119,119,119,109,104,104,104,91],'Build/Paths.csv. The area rate applies only to the loaded floors. Wall lines and structural weight have no area rate.')
tableData(path,'Residual equals reaction minus independent load    /    Shares describe the final transfer into upright members.',
['Layout','Pattern','Rate (kN/m²)','Applied (kN)','Independent (kN)','Reaction (kN)','Residual (kN)','Beams (%)','Braces (%)','Slab (%)','Result'],
paths.map(r=>[r.layout,r.pattern,r.floor_kN_m2?+r.floor_kN_m2:null,...vals(r,'applied_kN independent_kN supports_kN'),null,...vals(r,'beams_bring_percent braces_bring_percent slab_brings_percent'),r.status]),[null,null,1,num,num,num,sci,3,3,3,null])
path.getRange('H10:H51').formulas=paths.map((_,i)=>['=G'+n(i)+'-F'+n(i)])
const per=init(5,'ULS reference periods, drifts and modal participation',[75,62,112,109,101,99,111,114,97,104,112],'Build/Periods.csv. Equivalent static results are comparative only. The adopted period is the lesser of Rayleigh and the empirical cap.')
tableData(per,'NBC 105:2025    /    All periods in seconds. Modal mass covers 40 modes.',
['Layout','Axis','Empirical','1.25 cap','Rayleigh','Adopted','ESM (kN)','Drift (%)','Storey','P-Delta factor','Modal mass (%)'],periods.map(r=>[r.layout,r.axis,...vals(r,'empirical_s cap_s rayleigh_s used_s ESM_kN drift_pct floor pdelta mass_pct')]),[null,null,5,5,5,5,num,5,0,5,3])
const me=init(6,'Member strength and slab service checks',[92,115,110,211,130,98,131,115],'Build/Panels.csv, Braces.csv and PierSizing.csv. The separate IS shear counts do not enter the primary ratio.')
tableData(me,'Pier sizing varies by layout. The full brace length gives the separate work point ratio. Blank cells are inapplicable.',
['Layout','Group','Objects','Governing ID','Peak use','Flags','Work point use','IS shear flags'],members,[null,null,0,null,6,0,6,0])
warn(me,'F10:F30');warn(me,'G10:G30',0);warn(me,'I10:I30',0)
const be=init(7,'Fe550 beam zones for all seven layouts',[76,72,88,91,91,92,92,90,83,79,81,96,106,96],'Frame/Beams.csv. Top and bottom counts show outer + inner bars. The side count applies to each face. All bar dimensions are in mm.')
tableData(be,'Common reinforcement for 750 beams    /    Confirm joint anchorage and intersections before detailing.',
['Level','Beam','Zone','Top bars','Top Ø','Bottom bars','Bottom Ø','Side bars','Side Ø','Legs','Link Ø','Pitch','Shear (MPa)','Peak use'],
beams.map(r=>[+r.storey,r.beam,r.zone,r.top_outer+' + '+r.top_inner,+r.top_diameter_mm,r.bottom_outer+' + '+r.bottom_inner,...vals(r,'bottom_diameter_mm side_each side_mm links tie_mm pitch_mm tau_MPa use')]),[0,null,null,null,0,null,0,0,0,0,0,0,5,6])
warn(be,'O10:O1795')
const col=init(8,'Fe550 columns and confinement',[70,77,80,79,79,86,99,84,83,87,89,103,108],'Frame/Columns.csv. Cage letters match ColumnCoordinates.csv. The hoop provisions require a physical routing check at each connection.')
tableData(col,'1,300 mm square section    /    Longitudinal counts include the corners once. Dimensions in mm.',
['Level','Column','Cage','Ø36','Ø40','Bars','Steel (%)','Hoop Ø','Legs','End pitch','Mid pitch','End length','Peak use'],
cols.map(r=>[+r.storey,r.column,r.cage,...vals(r,'n36 n40 bars'),100*r.steel_ratio,...vals(r,'hoop_mm legs spacing_mm middle_spacing_mm confined_length_mm use')]),[0,null,null,0,0,0,5,0,0,0,0,0,6])
warn(col,'N10:N459')
const di=init(9,'Coupling beam diagonals by opening',[73,63,209,74,72,88,91,107,110,94,85,92,92],'Plate/Headers.csv. Each group runs diagonally across a 600 × 1,500 mm beam. The assumed anchorage length needs independent verification.')
tableData(di,'Required and provided areas apply to each diagonal. Anchorage margins exclude adjacent jamb hooks.',
['Layout','Level','Beam','Face','Bars','Ø (mm)','Angle (°)','Required (mm²)','Provided (mm²)','Use','Link Ø (mm)','Pitch (mm)','Seat left (mm)'],
heads.map(r=>[r.layout,+r.floor,r.beam,...vals(r,'face bars_per_diagonal db_mm angle_deg As_req_mm2 As_mm2 use link_mm link_pitch_mm seat_margin_mm')]),[null,0,null,0,0,0,3,num,num,6,0,3,3])
warn(di,'K10:K709')
const ja=init(10,'Jamb reinforcement and closure',[62,202,91,86,79,90,100,89,97,103,99,105],'Plate/Jambs.csv. Negative gaps indicate interference. Straight links alone do not close the cage.')
tableData(ja,'Jambs requiring boundary reinforcement    /    The 135° hook tails need redesign. Dimensions in mm.',
['Level','Pier','Station','Bars per end','Bar Ø','Hoop Ø','Pitch','Stagger','End width','Tie use','Tail gap','Collisions'],
jamb.map(r=>[+r.floor,r.pier,...vals(r,'station_mm bars_at_each_end db_mm hoop_mm vertical_pitch_mm stagger_mm boundary_extent_mm Ash_use best_corner_tail_mm tail_collisions')]),[0,null,0,0,0,0,3,0,2,5,3,0])
warn(ja,'M10:M85',0)
const tr=init(11,'Wall plate shear transfer',[72,98,98,108,115,108,110,111,117,112],'Plate/Transfer.csv. The full expected steel shear sensitivity assumes idealized stud stiffness. Verified concrete resistance is still required.')
const unique=[...new Set(trans.map(r=>[r.width_mm,r.mode,r.active_RC_MPa].join('/')))]
tableData(tr,'By pier width, path and assumed concrete stress    /    The local ratio describes one stud. The collective ratio describes the group.',
['Width (mm)','Path','RC (MPa)','Piers','Max studs','Peak collective','Peak local','Local over 1','Max slip (mm)','Peak force (kN)'],
unique.map(k=>{let a=trans.filter(r=>[r.width_mm,r.mode,r.active_RC_MPa].join('/')===k);return [+a[0].width_mm,a[0].mode,+a[0].active_RC_MPa,a.length,max(a,'shanks'),max(a,'collective_full_index'),max(a,'elastic_index'),a.filter(r=>+r.elastic_index>1).length,max(a,'max_slip_mm'),max(a,'shank_kN')]}),[0,null,2,0,0,5,5,0,4,num])
warn(tr,'H10:H'+(9+unique.length))
const re=init(12,'Receiver capacity sensitivities',[84,106,124,105,113,117,98,106,110,118],'Ends/ColumnReserve.csv and WallReserve.csv. These checks combine adverse envelopes. Receiver masses and stiffness remain outside the baseline.')
tableData(re,'Bearing at 30 MPa and wall transfer    /    Full wall demand assumes the entire host stress acts in the steel.',
['Layout','Columns','Gravity use','Plain use','Adjacent use','Adjacent over 1','Wall arms','Elastic share use','Full wall use','Full over 1'],
models.slice(1).map(m=>{const a=rc.filter(r=>r.layout===m),b=rw.filter(r=>r.layout===m);return [m,a.length,...['transfer_gravity_30','transfer_plain_30','transfer_adjacent_30'].map(k=>max(a,k)),a.filter(r=>r.transfer_adjacent_30>1).length,b.length,b.length?max(b,'elastic_cap'):null,b.length?max(b,'full_cap'):null,b.filter(r=>r.full_cap>1).length]}),[null,0,5,5,5,0,0,5,5,0])
warn(re,'D10:F15');warn(re,'J10:J15')
memo(re,18,'The gravity, plain and adjacent checks combine receiver forces with different levels of host demand. A ratio above one requires review.')
const sr=init(13,'Model and load identities',[88,576,124,107,110],'Build/U800Gravity.csv, Components.csv and Frame/Sources.csv. Each layout uses 49 action files for the member design.')
tableData(sr,'Model SHA-256 identifies the exact layout behind each assignment and reaction.',
['Layout','Model SHA-256','Assignments','Mass nodes','Action files'],models.map(m=>[m,weights[m].model_sha256,+components[m].objects_patterns,+components[m].mass_nodes,+sources[m].folders]),[null,null,0,0,0])
memo(sr,18,'Build/assignments.py validates source IDs, element weights, the mass model and equilibrium by pattern.')
memo(sr,19,'Build/ledger.py checks each reference period and gravity reaction. The independent balance uses the downward load as positive.')
g.getRange('C21:I27').formulas=models.map((m,i)=>['=Weights!K'+n(i),...['G','H','I','J','K','L'].map(k=>'='+block(i,k))])
links.push('Gravity!C21:C27')
g.getRange('C10:G16').formulas=models.map((m,i)=>['=SUM(C'+(21+i)+':F'+(21+i)+')','=SUM(G'+(21+i)+':H'+(21+i)+')','=SUM(C'+n(i)+':D'+n(i)+')','=C'+n(i)+'+0.5*D'+n(i),'=C'+n(i)+'+I'+(21+i)])
g.getRange('I10:I16').formulas=models.map((m,i)=>['=G'+n(i)+'-H'+n(i)])
g.getRange('K10:K16').formulas=models.map((m,i)=>['=J'+n(i)+'-E'+n(i)])
links.push('Summary!B10:I16')
sm.getRange('B10:I16').formulas=models.map((m,i)=>[...['B','C','E','I'].map(k=>'=Gravity!'+k+n(i)),...['G','I'].flatMap(c=>[0,1].map(j=>'=Periods!'+c+(10+i*2+j)))])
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
 const pic=await wb.render({sheetName:t.name,range:'A1:'+last[t.name]+([33,30,16,28,16,23,30,15,15,15,15,22,19,20][i]),scale:.92,format:'png'})
 await fs.writeFile('sheet'+i+'.png',new Uint8Array(await pic.arrayBuffer()))
}
await(await SpreadsheetFile.exportXlsx(wb)).save('Working.xlsx')

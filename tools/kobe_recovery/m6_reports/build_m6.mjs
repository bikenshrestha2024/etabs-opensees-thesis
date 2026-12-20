import fs from "node:fs/promises";
import {Workbook,SpreadsheetFile} from "@oai/artifact-tool";
const d=JSON.parse(await fs.readFile("Results.json","utf8"));
const wb=Workbook.create(),font="Helvetica Neue",fmt="#,##0.000",pct="0.0000%",sci="0.000E+00";
const names=["Summary","Sizing","Trials","Devices","Storeys","Gauges","Gravity","History","Inputs"];
const review=d.joints;
const ends=d.runs.flatMap(r=>(r.joint_forces||[]).flatMap(([n,e,source,...vals])=>vals.map(([v,t],i)=>[r.axis,n,e,source,["Fx","Fy","Fz","Mx","My","Mz"][i],i<3?"kN":"kN m",v,t,Math.abs(v)])));
if(ends.length)names.splice(names.length-1,0,"Joint forces");
if(review)names.splice(names.length-1,0,"Joints","Openings","Wall tests");
if(review?.law)names.splice(names.length-1,0,"Crack check");
if(review?.controls)names.splice(names.length-1,0,"Recovery");
if(review?.controls?.matrix)names.splice(names.length-1,0,"Wall controls");
if(review?.controls?.beam829)names.splice(names.length-1,0,"Beam 829");
const [out,s,tr,dev,fl,ga,gr,h]=names.map(x=>wb.worksheets.add(x));
const inp=wb.worksheets.getItem("Inputs");
const letter=i=>String.fromCharCode(66+i);
function set(sheet,ref,v){sheet.getRange(ref).values=[[v]]}
function fx(sheet,ref,v){sheet.getRange(ref).formulas=[[v]]}
const ranges={};
function line(sh,row,words,head=false){
  let cells=sh.getRange('B'+row+':'+ranges[sh.name]+row);cells.merge();set(sh,'B'+row,words);
  if(head){cells.format.fill="#F2F2F2";cells.format.font={name:font,size:10,bold:true}}
}
function header(sh,n,cols){
  let a=sh.getRangeByIndexes(n-1,1,1,cols.length);a.values=[cols];a.format={fill:"#F2F2F2",font:{name:font,bold:true,size:10,color:'#111111'},rowHeight:14};
}
function table(sh,n,rows,formats=[]){
  let a=sh.getRangeByIndexes(n-1,1,rows.length,rows[0].length);a.values=rows;a.format.rowHeight=14;
  formats.forEach((f,i)=>{if(f)sh.getRangeByIndexes(n-1,i+1,rows.length,1).setNumberFormat(f)})
}
function init(sh,title,widths,last,note){
  sh.showGridLines=false;
  let end=letter(widths.length-1);ranges[sh.name]=end;
  sh.getRange('A:A').format.columnWidth=2.83203125;
  const all=sh.getRange("B2:"+end+last);all.format.font={name:font,size:10,color:"#111111"};all.format.verticalAlignment="center";
  widths.forEach((w,i)=>sh.getRange(letter(i)+'2').format.columnWidth=w);
  let t=sh.getRange('B2:'+end+2);t.merge();t.format={font:{name:font,size:14,bold:true},rowHeight:23,borders:{bottom:{style:"thin",color:"#343434"}}}
  set(sh,'B2',title);set(sh,'B3',sh.name);line(sh,5,note);sh.freezePanes.freezeRows(6)
}
const groups=[["C","13 X"],["D","13 Y"],["E","25 X"],["F","25 Y"]];
const one=d.selected.groups.C;
init(inp,'Model, device and record assumptions',[29,24,76],35,'Nominal properties apply to all 40 links for this research run. Changing a limit only recalculates the screen.');
header(inp,6,['Quantity','Value','Evidence or units']);
table(inp,7,[
['Force limit (kN)',one.force_limit_kN,'Taylor sizing workbook, candidate 20870. Connection design remains open.'],
['One-sided stroke (mm)',one.travel_limit_mm,'Project limit for the same model.'],
['Travel allowance (mm)',10,'Taylor workbook, Sizing row 10.'],
['Upper coefficient factor',1.15,'Sizing row 11. The lower trial uses 0.85.'],
['Velocity exponent',one.alpha,'Maxwell dashpot exponent.'],
['Spring K (kN/m)',one.K,'Device and HSS extender in series.'],
['Coefficient Cd',one.Cd,'kN/(m/s)^α per link. The initial 13 X group used 6,283.'],
['Target duration (s)',40.94,'4,095 samples including the first and last.'],
['Input step (s)',.01,'XY uses A and B. YX uses B and A.'],
['Conversion (m/s² per g)',9.81,'Additional spectral factor is 1.0. Scaling logs remain unverified.'],
['Damping ratio',d.damping.target_damping_ratio,'Structural Rayleigh damping excludes the 40 devices.'],
['Mass term (1/s)',d.damping.alpha_mass_per_s,'Gravity-loaded calibration.'],
['Initial stiffness term (s)',d.damping.beta_initial_stiffness_s,'Applied to structural regions.'],
['First period (s)',d.damping.fundamental_period_s,'From the nonlinear assembly after gravity.'],
['Mass captured X (%)',d.selected.modal_mass_pct[0],'96-mode linear replacement model.'],
['Mass captured Y (%)',d.selected.modal_mass_pct[1],'The steel CQC reference is a separate model.'],
['Supports',32,'23 intermediate stations transfer to the physical foundation.'],
['Steel diagonals retained',72,'36 belt members and 36 cap members remain steel.'],
['Core edge beams',50,'Two 600 × 800 mm beams per storey. Gross weight included once.'],
['Steel CQC X (%)',100*d.steel_mass.X,'Separate steel model for coupling demand.'],
['Steel CQC Y (%)',100*d.steel_mass.Y,'96 modes, first-order elastic reference.'],
['Hinge 474 samples',250,'Number of samples in the isolated cyclic check.'],
['Maxwell reversal steps',d.benchmark.steps,'Independent integration with 16 internal subdivisions.'],
['Maxwell difference (kN)',d.benchmark.max_force_difference_kN,'Peak absolute force discrepancy in the sign check.'],
['Clevis to base (mm)',d.sensitivity.cb_mm,'Catalog I13, model 20870, at midstroke.'],
['Device spring (kN/m)',d.sensitivity.k_device,'Before including extender flexibility.'],
['Assumed HSS length (mm)',d.sensitivity.trial_mm,'Full chord used as a trial. Installed length remains unverified.']
]);
inp.getRange('C7:C13').setNumberFormat('#,##0.00');inp.getRange('C17').setNumberFormat('0.0%');inp.getRange('C18:C22').setNumberFormat('0.000000');
init(tr,"Full-duration reduced-model trials for all 40 devices",[11,11,12,11,14,16,15,15,16,14,14],246,'One row per run and device. Peak piston speed and travel come from 1.25 ms integration. The comparison uses 2.5 ms.');
header(tr,6,['Case','Cd scale','Group','Tag','Cd','Force kN','Speed m/s','Travel mm','Work kJ','Step s','Δ force %']);
const trials=d.trials.slice().sort((a,b)=>a.group.localeCompare(b.group)||a.tag-b.tag);
table(tr,7,trials.map(t=>[t.direction,+t.coefficient_scale,t.group,+t.tag,+t.Cd,+t.force_kN,+t.speed_mps,+t.stroke_mm,+t.energy_kNm,+t.dt_s,+t.max_step_force_diff_ratio]),[null,'0%',null,'0',fmt,fmt,'0.000000',fmt,fmt,'0.00000',pct]);
init(s,"Damper forces and travel under the Kobe pair",[14,10,15,15,16,16,15,14,15],39,"The force screen uses the larger of computed force and the upper coefficient times peak piston speed raised to α.");
header(s,6,['Level / axis','Units','Old kN','Peak kN','Speed m/s','Screen kN','Force use','Travel mm','Stroke use']);
let first=7;
for (let i=0;i<4;i++){
 let n=7+i,[g,tag]=groups[i],end=first+d.selected.groups[g].count*6-1;
 set(s,'B'+n,tag);set(s,'C'+n,d.selected.groups[g].count);set(s,'D'+n,d.baseline.groups[g].screen_force_kN);
 s.getRange('E'+n+':J'+n).formulas=[['=MAX(Trials!G'+first+':G'+end+')','=MAX(Trials!H'+first+':H'+end+')','=MAX(E'+n+',Inputs!$C$13*Inputs!$C$10*F'+n+'^Inputs!$C$11)','=IFERROR(G'+n+'/Inputs!$C$7,"n.a.")','=MAX(Trials!I'+first+':I'+end+')+Inputs!$C$9','=IFERROR(I'+n+'/Inputs!$C$8,"n.a.")']];
 first=end+1;
}
s.getRange("D7:J10").setNumberFormat(fmt);s.getRange("H7:H10").setNumberFormat(pct);s.getRange("J7:J10").setNumberFormat(pct);s.getRange("B7:J10").format.rowHeight=14;
line(s,12,'Old kN uses the initial schedule. Travel includes the workbook allowance. Force use and stroke use are demand divided by limit.');
header(s,14,['Case','Cd scale','Roof X m','Roof Y m','Drift X','Drift Y','Δ force %']);
table(s,15,d.selected.histories.map(t=>[t.direction,t.scale,...t.roof_m,...t.drift,t.max_step_force_diff_ratio]),[null,'0%',fmt,fmt,pct,pct,pct]);
line(s,22,"Δ force is the largest relative change in a link peak for the stated orientation and coefficient scale.");
line(s,23,"The 13 X group exceeded the limit. Catalog I14 lacks the clevis-to-base dimension for 20880. A clevis-to-clevis length is listed.");
line(s,24,"The candidate schedule retains 20870 for all groups. Confirm installation geometry, force, travel, temperature and connection capacity.");
line(s,26,'Series stiffness sensitivity in the reduced model',true);
line(s,27,'The full 7,102 mm chord is a flexible trial. Subtracting the 1,575 mm body leaves clearance for the extender and fittings.');
header(s,28,['Extender','L mm','K kN/m','Peak kN','Screen kN','Force use','Travel mm','Stroke use','Δ force %']);
const sc=d.sensitivity;
const cases=[{label:'Full chord',length_mm:sc.trial_mm,K:one.K,groups:d.selected.groups,step_diff:d.selected.max_step_force_diff_ratio},...sc.cases];
table(s,29,cases.map(c=>[({'Clearance only':'Clearance','Illustrative 5 m':'5 m trial','Illustrative 4 m':'4 m trial','Rigid extender':'Rigid limit'})[c.label]||c.label,c.length_mm,c.K,...['peak_force_kN','screen_force_kN'].map(k=>Math.max(...Object.values(c.groups).map(g=>g[k]))),null,Math.max(...Object.values(c.groups).map(g=>g.screen_travel_mm)),null,c.step_diff]),[null,'#,##0.0',fmt,fmt,fmt,pct,fmt,pct,pct]);
for(let n=29;n<34;n++){fx(s,'G'+n,'=IFERROR(F'+n+'/Inputs!$C$7,"n.a.")');fx(s,'I'+n,'=IFERROR(H'+n+'/Inputs!$C$8,"n.a.")')}
line(s,35,'The 5 m and 4 m lengths are sensitivity cases. Zero length represents a rigid extender. The installed active length is unknown.');
line(s,36,'Each row covers both orientations and all three coefficient scales. The largest force and travel can occur on different devices.');
line(s,37,'The full-chord assumption keeps K = 362,478 kN/m in both nonlinear runs. Confirm HSS dimensions, end fittings and connection flexibility.');
init(out,"M6 Kobe response   /   "+d.attachment,[15,17,16,16,16,15,14,15],35,d.runs.some(r=>r.stage==="FAILED")?"Incomplete. Review the failed orientation in the live view. Values cover accepted increments only.":d.complete?"Both runs reached the endpoint. Review demand and capacity separately.":"Interim results only. Later response may govern. See the live view for status and forecasts.");
header(out,6,["Orientation","Accepted s","Complete %","Steps","Rejections","Max iter.","Min dt s","Energy err."]);
table(out,7,d.runs.map(r=>[r.axis,r.accepted_s,null,r.steps,r.retries,r.max_iter,r.min_dt,r.closure]),[null,'0.000000',pct,null,null,null,'0.000000',pct]);
for(let n of [7,8])fx(out,'D'+n,'=IFERROR(C'+n+'/Inputs!$C$14,"n.a.")');
header(out,10,['Peak |value|','Roof X m','Roof Y m','Drift X','Drift Y','Base X kN','Base Y kN','FVD kN']);
table(out,11,d.runs.map(({axis,peaks:p,max_force:f})=>[axis,p.roof_X_m,p.roof_Y_m,p.max_drift_X,p.max_drift_Y,p.base_Fx_kN,p.base_Fy_kN,f]),[null,'0.000000','0.000000',pct,pct,fmt,fmt,fmt]);
line(out,13,d.runs.some(r=>Math.max(r.force_ratio,r.travel_ratio)>1)?"A device exceeded a project limit. See Devices before using these demands.":"Device force and travel checks cover only the accepted interval. See Devices rows 51 to 90.");
line(out,14,"Reduced-model force screen for 40 dampers",true);
header(out,15,["Level / axis","Initial kN","Revised kN","Force use","Travel mm","Stroke use"]);
out.getRange('B16:G19').formulas=groups.map((_,i)=>['B','D','G','H','I','J'].map(col=>'=Sizing!'+col+(i+7)));
out.getRange('B16:G19').format.rowHeight=14;out.getRange('C16:D19').setNumberFormat(fmt);out.getRange('E16:E19').setNumberFormat('0.0%');out.getRange('F16:F19').setNumberFormat(fmt);out.getRange('G16:G19').setNumberFormat('0.0%');
let chart=out.charts.add("bar",out.getRange("B15:D19"));chart.setPosition("B21","I35");chart.title="Peak force screen by storey and axis (kN)";chart.titleTextStyle.fontSize=12;chart.titleTextStyle.typeface=font;chart.legend={position:"top",textStyle:{typeface:font}};chart.series.items[0].fill="#8B9AA9";chart.series.items[1].fill="#117363";chart.xAxis={axisType:"textAxis",textStyle:{typeface:font}};chart.yAxis={numberFormatCode:'#,##0',numberFormatSourceLinked:false,textStyle:{typeface:font}};
init(dev,"Modelled links and peak absolute response",[10,11,10,12,11,11,11,15,15,16,16,15,15],91,"Link movement includes the spring. Rows 51 to 90 separate piston travel and compare demands with the project limits.");
header(dev,6,['Level','Axis','Bay','Tag','Node i','Node j','Group','XY kN','YX kN','XY mm','YX mm','XY m/s','YX m/s']);
table(dev,7,d.links.map(l=>[l.level,l.axis,l.bay,l.tag,...l.nodes,l.group,...['signed_force_kN','relative_displacement_m','relative_velocity_m_s'].flatMap(k=>d.runs.map(r=>Math.abs(r.devices[l.tag][k][0])*(k==='relative_displacement_m'?1000:1)))]),[null,null,null,null,null,null,null,fmt,fmt,'0.000000','0.000000',sci,sci]);
line(dev,48,"Estimated piston travel after removing spring extension from each simultaneous link sample",true);
line(dev,49,"Use is the peak absolute force or estimated travel divided by its limit. Travel includes the allowance only in the use columns.");
header(dev,50,['Level','Axis','Bay','Tag','XY mm','YX mm','XY at s','YX at s','XY force use','YX force use','XY travel use','YX travel use','Review']);
table(dev,51,d.links.map(l=>[l.level,l.axis,l.bay,l.tag,...d.runs.map(r=>Math.abs(r.devices[l.tag].piston_mm[0])),...d.runs.map(r=>r.devices[l.tag].piston_mm[1])]),[null,null,null,null,fmt,fmt,'0.000000','0.000000']);
dev.getRange("J51:N90").formulas=d.links.map((_,i)=>[["=I"+(7+i)+"/Inputs!$C$7","=J"+(7+i)+"/Inputs!$C$7","=(F"+(51+i)+"+Inputs!$C$9)/Inputs!$C$8","=(G"+(51+i)+"+Inputs!$C$9)/Inputs!$C$8"].map(v=>'=IFERROR('+v.slice(1)+',"n.a.")'),'=IF(COUNT(J'+(51+i)+':M'+(51+i)+')<>4,"Check input",IF(MAX(J'+(51+i)+':M'+(51+i)+')>1,"Over limit","Within"))'].flat());
dev.getRange('J51:M90').setNumberFormat("0.0%");
dev.getRange('B51:N90').format.rowHeight=14;
init(fl,"Storey drift and absolute acceleration envelopes",[11,12,15,15,19,19,16,16],56,"Peaks apply to the accepted interval in Summary. Drift is relative to the level below at the floor reference point.");
header(fl,6,['Case','Storey','Drift X','Drift Y','Accel. X m/s²','Accel. Y m/s²','X drift at s','Y drift at s']);
table(fl,7,d.runs.flatMap(r=>Object.entries(r.floors).map(([i,g])=>[r.axis,+i,...Object.values(g).map(t=>Math.abs(t[0])),g.drift_X[1],g.drift_Y[1]])),[null,null,pct,pct,fmt,fmt,'0.000000','0.000000']);
init(ga,"Signed extrema at monitored locations and solver checks",[12,36,18,35,18,15],10+d.runs.reduce((n,r)=>n+Object.keys(r.gauges).length,0),"Owners and DOFs refer to the corresponding peak residual. Other values retain sign at maximum magnitude. Jamb strain is a gauge average.");
header(ga,6,['Case','Recorder','Tag or gauge','Quantity','Value','At s']);
table(ga,7,d.runs.flatMap(r=>Object.entries(r.gauges).map(([k,[v,t]])=>[r.axis,...k.split('/'),v,t])),[null,null,null,null,sci,'0.000000']);
init(gr,"Independent static load paths at 32 supports",[18,18,18,16,17,17,17,17],22,"Each line is a separate static load case. Including slab or edge checks again in the full case would double count those loads.");
header(gr,6,['State','Applied kN','Reaction kN','Error kN','Columns kN','Y walls kN','X walls kN','Direct kN']);
table(gr,7,Object.entries(d.gravity).map(([k,v])=>[k,v.applied_kN,v.reaction_kN,null,...['columns','wall_Y','wall_X','base_direct'].map(g=>v.cut_kN[g])]),[null,fmt,fmt,sci,fmt,fmt,fmt,fmt]);
gr.getRange("E7:E11").formulas=Object.keys(d.gravity).map((_,i)=>['=D'+(7+i)+'-C'+(7+i)]);
header(gr,14,["NLTHA preload","Applied kN","Reaction kN","Error kN","Steps","Shared nodes","Base gap m"]);
table(gr,15,d.runs.map(r=>[r.axis,r.gravity.applied_vertical_load_kN,r.gravity.support_vertical_reaction_kN,null,r.gravity.steps,r.wall_slab.shared_wall_joints,r.wall_slab.max_base_gap]),[null,fmt,fmt,sci,null,null,sci]);
gr.getRange("E15:E16").formulas=[['=D15-C15'],['=D16-C16']];
line(gr,18,'Preload before Kobe = 275,618.695 kN dead + 30% of 48,000 kN live. Level 25 at Z = 95 m is occupied.');
line(gr,19,'40 Taylor 20870 clevis-to-base units at 975 kg = 382.590 kN. The model retains 457.414 kN of source steel.');
line(gr,20,'Replace the proxy once installed weights include the extenders and connections. Check pin inclusion with Taylor.');
line(gr,21,'Source: Taylor Devices, metric dimensions, revision 2-2025, page 1. Midstroke length 1,575 mm.');
const hist=d.runs.flatMap(r=>r.records.map(v=>[r.axis,...v]));
init(h,"Accepted states from the nonlinear model",[10,13,15,15,14,14,16,16,16,16,16,15,15],6+hist.length,"Roof values are relative displacements. Base shears are signed. Energy terms are cumulative. Acceleration columns show the applied pair.");
header(h,6,["Case","Time s","Roof X m","Roof Y m","Drift X","Drift Y","Base X kN","Base Y kN","Input kJ","FVD kJ","Error kJ","ag X m/s²","ag Y m/s²"]);
table(h,7,hist,[null,'0.000000',sci,sci,pct,pct,fmt,fmt,fmt,sci,sci,fmt,fmt]);
tr.getRange("D7:D246").format.horizontalAlignment='center';dev.getRange("C7:C46").format.horizontalAlignment='center';
inp.getRange('C30').setNumberFormat(sci);inp.getRange('C32:C33').setNumberFormat(fmt);inp.getRange('C7:C33').format.horizontalAlignment='center';
for (const sh of [tr,dev,ga,gr,h,fl])sh.getRange("B7:B8").format.rowHeight=14;
if(ends.length){
  const jf=wb.worksheets.getItem("Joint forces");
  init(jf,"M6   /   Signed global member actions at shared joints",[10,11,13,25,15,12,19,16,18],ends.length+6,"Extrema by component and member end. Peaks occur at different times. Do not add them to check equilibrium.");
  header(jf,6,["Case","Node","Element","Source","Component","Unit","Signed peak","Time (s)","Magnitude"]);
  table(jf,7,ends,[null,null,null,null,null,null,sci,"0.0000000",sci]);
}
if(review){
  const j=wb.worksheets.getItem("Joints"),cb=wb.worksheets.getItem("Openings"),pi=wb.worksheets.getItem("Wall tests");
  init(j,"M6  /  Joint load transfer",[22,17,16,17,16,27,24],81+review.leads.length+review.corner.length+review.projections.length,"Guided jamb tests at opening 474 use the original spring backbone. Forces in kN. Only the attachment changes.");
  header(j,6,["Attachment","Stroke (mm)","Right force","Hinge","Outside hinge","Excess / total",""]);
  table(j,7,review.openings,[null,fmt,fmt,fmt,fmt]);
  review.openings.forEach((r,i)=>{const n=7+i;fx(j,"G"+n,'=IFERROR(F'+n+'/D'+n+',"n.a.")')});
  j.getRange("G7:G"+(6+review.openings.length)).setNumberFormat(pct);
  const base=8+review.openings.length;
  line(j,base,"Shared-node gravity recheck   /   All forces in kN",true);
  header(j,base+1,["State","Applied","Reaction","Storey error","Joint error","Reaction less load",""]);
  table(j,base+2,review.static,[null,fmt,fmt,sci,sci]);
  review.static.forEach((r,i)=>{const n=base+2+i;fx(j,"G"+n,"=D"+n+"-C"+n)});
  j.getRange("G"+(base+2)+":G"+(base+6)).setNumberFormat(sci);
  line(j,base+8,"Original attachment   /   Largest correction on each rejected attempt. A rejected step can recover.",true);
  header(j,base+9,["Orientation","From (s)","Target (s)","Step (ms)","Node","DOF","Reached later"]);
  if(review.leads.length)table(j,base+10,review.leads.map(r=>[r.axis,+r.start_s,+r.target_s,1000*r.dt_s,+r.node,r.dof,r.reached_target]),[null,"0.0000000","0.0000000","0.00000"]);
  const first=base+12+review.leads.length;
  line(j,first,"Shared joints   /   Reduced-model damper check, 40.94 s",true);
  header(j,first+1,["Storey / axis","Count","Original kN","Revised kN","Travel mm","Limit kN","Limit mm"]);
  const cases=review.screen.cases;
  table(j,first+2,[..."CDEF"].map((k,i)=>{
    const g=cases.Selected.groups[k];
    return [["13 X","13 Y","25 X","25 Y"][i],g.count,cases.Baseline.groups[k].screen_force_kN,g.screen_force_kN,g.screen_travel_mm,g.force_limit_kN,g.travel_limit_mm];
  }),[null,null,fmt,fmt,fmt,fmt,fmt]);
  const cr=first+8;
  line(j,cr,"East roof wall and slab   /   Recomputed forces at 2.59 s, in kN. Blank if stopped earlier.",true);
  header(j,cr+1,["Test","Split","Reached s","Retries","Test norm","4080 Y residual","Peak free force"]);
  if(review.corner.length)table(j,cr+2,review.corner,[null,null,"0.0000000",null,sci,fmt,sci]);
  const ac=cr+4+review.corner.length;
  line(j,ac,"Revised building   /   Member ends compared over overlapping windows. Work covers 40 devices.",true);
  header(j,ac+1,["Case","Through s","Records","FVD vectors","Error kN","Hinge error kN","Work error kJ"]);
  if(review.projections.length)table(j,ac+2,review.projections,[null,"0.0000000",null,null,sci,sci,sci]);
  if(review.cm){
    const z=ac+4+review.projections.length;
    line(j,z,"Wall 16 ConcreteCM   /   Same committed path. B adds one discarded trial. Stress in kN/m².",true);
    header(j,z+1,["Microstrain","Stress A","Stress B","A less B","Tangent A","Tangent B",""]);
    const c=review.cm;
    table(j,z+2,c.committed_microstrain.map((u,i)=>[u,c.A_stress_tangent_kN_m2[i][0],c.B_stress_tangent_kN_m2[i][0],null,c.A_stress_tangent_kN_m2[i][1],c.B_stress_tangent_kN_m2[i][1]]),[null,fmt,fmt,fmt,sci,sci]);
    c.committed_microstrain.forEach((u,i)=>{let n=z+2+i;fx(j,"E"+n,"=C"+n+"-D"+n)});
  }
  init(cb,"M6  /  Coupling shear demand",[17,16,15,24,22,17,22],110,"Steel reference CQC. The shared case removes the four extra attachment stations per opening. Demands in kN.");
  header(cb,6,["Level","Line","Header","Interpolated","Shared joints","Change","Shared Vn (kN)"]);
  table(cb,7,review.demands,[null,null,null,fmt,fmt]);
  review.demands.forEach((r,i)=>{const n=i+7; fx(cb,"G"+n,'=IFERROR(F'+n+'/E'+n+'-1,"n.a.")');fx(cb,"H"+n,"=F"+n+"/0.87")});
  cb.getRange("G7:G106").setNumberFormat(pct);cb.getRange("H7:H106").setNumberFormat(fmt);
  line(cb,108,"Vn uses the research factor 0.87. It is a trial spring strength. Reinforcement capacity has not been established.");
  init(pi,"M6  /  Wall cut sensitivity",[16,10,9,21,14,14,11,20,16],review.piers.length+20+(review.jambs?.length||0)+(review.dynamic?.length||0),"Static U-wall probes use imposed floor motion and an axial load proxy. Times refer to the input samples.");
  header(pi,6,["Case","Level","Side","Trial","Target (s)","Reached (s)","Retries","Free force (kN)","Peak node"]);
  table(pi,7,review.piers,[null,null,null,null,fmt,"0.0000000",null,sci]);
  line(pi,review.piers.length+8,"Elastic and damage variants isolate constitutive effects. They are excluded from the building model.");
  line(pi,review.piers.length+9,"Polish holds prescribed displacements to repeat equilibrium. It stops at the first unresolved correction.");
  if(review.dynamic?.length){
    let row=review.piers.length+12;
    line(pi,row,"Transient wall cuts with recorded relative motion   /   No ground acceleration imposed on the cut",true);
    header(pi,row+1,["Case","Level","Side","Damping","Step (ms)","Reached (s)","Retries","Free force (kN)","Target (s)"]);
    table(pi,row+2,review.dynamic,[null,null,null,null,fmt,"0.0000000",null,sci,fmt]);
  }
  if(review.jambs?.length){
    const r=review.piers.length+16+(review.dynamic?.length||0);
    line(pi,r,"Opening cuts   /   XY shared and YX original   /   Split 2 halves every accepted increment",true);
    header(pi,r+1,["Case","Level","Node","Wall law","Split","Reached (s)","Retries","Free force (kN)","Use"]);
    table(pi,r+2,review.jambs.map(([axis,floor,node,dof,law,split,end,time,retries,force,use])=>
      [axis+" · U"+dof,floor,node,law==="both"?"Peak fit":"Original",split,time,retries,force,use]),
      [null,null,null,null,null,"0.0000000",null,sci,null]);
    line(pi,r+2+review.jambs.length,"Free force is the maximum on the cut. Excluded runs exhausted retries. Peak fit changes the cyclic response.");
  }
  line(pi,review.piers.length+10,"Exclude the original YX 16th floor 10 ms cut. Its extreme force did not repeat. Compare alternate cores separately.");
}
if(review?.law){
  const sh=wb.worksheets.getItem("Crack check"), a=review.law, v=a.jump;
  init(sh,"Panel 106138   /   East core force transfer at 2.59 s",[18,14,15,15,15,16,16,16],65,"Roof wall cut only. The middle concrete layer formed a second crack at integration point 4. Values in kN.");
  header(sh,6,["Node","DOF","Predicted","Recorded","Difference","Fitted jump","Source","Time (s)"]);
  table(sh,7,[[4080,"Y",v.predicted_4080_y_kN,v.observed_4080_y_kN,null,v.fitted_4080_y_kN,"Current",2.59],[4074,"Z",v.predicted_4074_z_kN,v.previous_slab_4074_z_kN,null,v.fitted_4074_z_kN,"Prior trace",2.59]], [null,null,"0.000000","0.000000",sci,sci,null,"0.00"]);
  for (const n of [7,8])fx(sh,"F"+n,"=E"+n+"-D"+n);
  line(sh,10,"The signed Z reading is from the prior slab test. The latest control reports the largest absolute free force separately.");
  line(sh,12,"Compression check   /   Positive magnitudes. Stress in MPa. Strain in m/m.",true);
  header(sh,13,["Concrete","Target MPa","Target strain","Default MPa","Peak strain","Fitted MPa","Fit strain","Default error"]);
  table(sh,14,a.curves,[null,fmt,"0.000000",fmt,"0.000000",fmt,"0.000000"]);
  a.curves.forEach((r,i)=>fx(sh,"I"+(14+i),'=IFERROR(E'+(14+i)+'/C'+(14+i)+'-1,"n.a.")'));
  sh.getRange("I14:I21").setNumberFormat(pct);
  line(sh,23,"The current model uses default damage parameters for web and cover. The default boundary test is a sensitivity case.");
  line(sh,24,"The original boundary uses FSAM. Fitting peak compression does not reproduce cyclic shear or the tensile peak strain.");
  line(sh,26,"Mean shear loop work per unit volume   /   Two complete loops per integration point",true);
  header(sh,27,["Unit","Original","Fit","Change"]);
  table(sh,28,[["kJ/m³",a.loop[0],a.loop[1],null]],[null,"0.000000","0.000000",pct]);
  fx(sh,"E28",'=IFERROR(D28/C28-1,"n.a.")');
  line(sh,30,"Two-storey XY roof cuts   /   Peaks are signed, except the maximum imbalance. All forces in kN.",true);
  header(sh,31,["Matrix fit","Split","Run","Through (s)","Retries","Imbalance","Wall 16 Y","Wall 557 Y"]);
  table(sh,32,a.cuts,[null,null,null,"0.0000000",null,sci,fmt,fmt]);
  const n=33+a.cuts.length;
  line(sh,n,"Web changes the web and both cover layers. Core changes only the middle layer in the confined panels.");
  line(sh,n+1,"Both applies both changes. Split 2 halves the original increment. The local XY history ends at 2.8015625 s.");
  line(sh,n+2,"Use the separate PeakPair outputs for building sensitivity. The local cut cannot determine whole-building performance.");
  line(sh,n+4,"Sources   /   Load_Path/Law/Cyclic/Replay.json, Cuts, Calibrated.json and WebFit.json. See the Word note for references.");
  if(review.wall405){
    line(sh,n+6,"Revised XY building   /   Wall 405, panel 118473, global Z   /   Accepted steps",true);
    header(sh,n+7,["Time (s)","Node","Δ resisting kN","Residual kN","Sum (kN)"]);
    table(sh,n+8,review.wall405.map(r=>[...r.slice(0,4),null]),["0.00",null,"0.000000","0.000000",sci]);
    review.wall405.forEach((_,i)=>fx(sh,"F"+(i+n+8),"=D"+(i+n+8)+"+E"+(i+n+8)));
    line(sh,n+12,"The second crack activated at points 4 and 3 at 2.28 and 2.32 s. Three different initialization paths agreed.");
    line(sh,n+13,"Source   /   Load_Path/Law/Wall405_revised_24000000.json. Residual equals external minus resisting force.");
  }
}
if(review?.controls){
  const sh=wb.worksheets.getItem("Recovery"),v=review.controls;
  init(sh,"Recovery tests   /   Load transfer and integration",[16,16,14,15,16,16,15,15],48,"Local tests only. The building histories use their original time integrator. The acceleration change was rejected.");
  header(sh,6,["Node 24706","Restraint","Lift (mm)","RY (mrad)","Seat (kN)","Error"]);
  table(sh,7,v.unit,[null,null,fmt,fmt,fmt,sci]);
  line(sh,12,"Three actual slab panels vs four regular panels   /   Y rotation in microradians",true);
  header(sh,13,["Node","Patch","Step (s)","Known DOFs","Observed","Predicted","Low bound","High bound"]);
  table(sh,14,v.rotations,[null,null,fmt,null,fmt,fmt,fmt,fmt]);
  line(sh,20,"The bounds include omitted perimeter corrections. Both patches admit the observed values. The test is static.");
  line(sh,22,"Acceleration change in the isolated roof cut at 2.59 s   /   Subsequent peaks through 2.65 s",true);
  header(sh,23,["Trial","Six (kN)","All (kN)","Peak a (m/s²)","Peak R (kN)","Time (s)"]);
  table(sh,24,v.acceleration,[null,sci,fmt,fmt,fmt,fmt]);
  line(sh,26,"Six and All show peak imbalance immediately after the trial. The jump caused alternating acceleration at 4080 Y.");
  line(sh,28,"Original YX cuts   /   Recorded and half intervals   /   Target 2.90 s",true);
  header(sh,29,["Node","Method","Split","Reached (s)","Retries","Max R (kN)","Target"]);
  table(sh,30,v.scheme,[null,null,null,"0.0000000",null,fmt]);
  line(sh,39,"Do not compare partial peaks as full results. Node 19579 is on storey 15. Node 19352 is on storey 3.");
  line(sh,41,"Sources   /   Load_Path/Slab, Law/Jump, TRBDF2 and Jambs. The joint review lists source hashes.");
}
if(review?.controls?.matrix){
  const sh=wb.worksheets.getItem("Wall controls"), v=review.controls;
  init(sh,"Recorded YX floor motion   /   Wall controls",[16,16,12,16,12,18,15,16],69,"Original keeps FSAM. Web changes the web and covers. Core changes only the confined matrix. Both changes all three.");
  header(sh,6,["Node","Change","Split","Reached (s)","Retries","Max R (kN)","2.90 s","Cards"]);
  table(sh,7,v.matrix,[null,null,null,"0.0000000",null,sci]);
  line(sh,24,"Only the boundary change recovered storey 15 at both resolutions. Peak fitting changes the hysteresis.");
  line(sh,25,"The number of changes counts section cards. The web and covers share one material card.");
  if(v.strategies){
    line(sh,27,"Same original sections   /   Nonlinear algorithms   /   Split 2 halves each recorded interval",true);
    header(sh,28,["Node","Method","Split","Reached (s)","Retries","Max R (kN)","Elapsed (s)","Target (s)"]);
    table(sh,29,v.strategies,[null,null,null,"0.0000000",null,sci,"0.00","0.000"]);
    line(sh,48,"Baseline uses Newton then line search. Krylov uses current-tangent KrylovNewton then line search.");
    line(sh,49,"Search starts with NewtonLineSearch. Bisection allows 20 internal line-search iterations.");
    line(sh,50,"Wall-clock times include setup and reflect concurrent loads. Max R is peak absolute free translational imbalance.");
    line(sh,51,"A stopped case covers only part of the target interval. Compare results at matched durations.");
    if(v.paired){
      line(sh,55,"Largest absolute paired difference divided by peak absolute Newton response at common accepted times",true);
      header(sh,56,["Node","Split","Matches","Movement","Base X","Base Y","Base Z"]);
      table(sh,57,v.paired,[null,null,null,...Array(4).fill("0.00000%")]);
      line(sh,64,"No interpolation. Each percentage uses the peak at matching times of the corresponding node or base force.");
    }
    line(sh,53,"Evidence   /   Load_Path/Algorithms, Matrix and Jambs. Full-building settings remain unchanged.");
  }
}
if(review?.controls?.beam829){
  const sh=wb.worksheets.getItem("Beam 829"), v=review.controls.beam829, e=v.event;
  init(sh,"Beam 829 reversal tests at storey 19, bay W42",[16,16,15,16,16,16,16,16],45,
    "Revised XY, rejected Newton attempt "+e.attempt+". Values below are iteration corrections. They do not measure physical slip or yielding.");
  header(sh,6,["Start (s)","Target (s)","i Z (mm)","j Z (mm)","j − i (mm)","sy (mm)","(j − i) / sy","RY (mrad)"]);
  table(sh,7,[[e.committed_s,e.attempted_s,1000*e.i_UZ_m,1000*e.j_UZ_m,null,1000*e.sy_m,null,1000*e.adjacent_RY_rad]],
    ["0.00","0.00",...Array(4).fill("0.000000"),fmt,"0.000000"]);
  fx(sh,"F7","=E7-D7");fx(sh,"H7","=F7/G7");
  line(sh,8,"Spring nodes i and j are "+e.i+" and "+e.j+". The first backbone slip is sy. Rotation at slab node "+e.adjacent_node+" ranked first.");
  line(sh,10,"Completions out of 14 tests per method and peak magnitudes across all accepted samples",true);
  header(sh,11,["Motion","Newton","Line search","Initial → current","Shear (kN)","Slip (mm)","Free R (kN)","Balance (kN)"]);
  table(sh,12,v.summary,[null,null,null,null,fmt,"0.0000",sci,sci]);
  line(sh,14,"Each set includes static and transient tests with and without eight slab panels. Free R is the largest free force residual.");
  line(sh,15,"Balance measures the absolute difference between total vertical reactions and inertia. Both triangular histories matched exactly.");
  line(sh,16,"Initial → current means Newton starts with initial stiffness, then uses current stiffness. All tests retain the same spring law.");
  line(sh,18,"Completed paths with the slab and initial-then-current Newton",true);
  header(sh,19,["Motion","Analysis","Steps / leg","Step (ms)","Steps","Shear (kN)","Slip (mm)","Work (kJ)"]);
  const rows=[true,false].flatMap(isTransient=>v.slab.filter(r=>r[1]===isTransient)
    .map(([path,transient,...values])=>[path,transient?"Transient":"Static",...values]));
  table(sh,20,rows,[null,null,null,"0.00",null,fmt,"0.0000","0.0000"]);
  line(sh,35,"The right end moves from 0 to +5, −5, +5 and 0 mm. Each transient leg takes 0.4 s. Smooth uses a half cosine on each leg.");
  line(sh,36,"Shear and slip are absolute peaks. Work integrates signed spring shear against slip by trapezoids over the four legs.");
  line(sh,37,"The triangular work changes nonmonotonically as the step shrinks. Completing the path does not establish step convergence.");
  line(sh,38,"These prescribed end movements exclude the surrounding walls and the Kobe input. The building analysis remains separate.");
  line(sh,40,"Evidence   /   Load_Path/Reversals/Rejected_XY.csv and Reversal829_1, Reversal829_2 and Reversal829_smooth under Load_Path.");
  line(sh,41,"Triangle history SHA-256   /   "+v.triangle_sha256);
  line(sh,42,"OpenSees "+v.native+"   /   https://openseespydoc.readthedocs.io/en/latest/src/newton.html");
}
wb.recalculate();
if(review?.controls?.beam829){
  const r=wb.worksheets.getItem("Beam 829").getRange("H7").values[0][0];
  if(!Number.isFinite(r)||Math.abs(r-review.controls.beam829.event.correction_over_sy)>1e-9)throw Error("Beam 829 correction ratio");
}
const target=out.getRange("D16:D19").values.flat();
if(target.some((x,i)=>typeof x!=='number'||Math.abs(x-d.selected.groups[groups[i][0]].screen_force_kN)>1e-6))throw Error(JSON.stringify(target));
console.log((await wb.inspect({kind:"table",range:"Summary!B15:G19",include:"values,formulas",tableMaxRows:5,tableMaxCols:6})).ndjson);
console.log((await wb.inspect({kind:"match",searchTerm:"#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",options:{useRegex:true,maxResults:10}})).ndjson);
if(process.argv.includes('--render')){
await fs.mkdir('Proof',{recursive:true});
for(const name of names){
let blob=await wb.render({sheetName:name,range:"A1:"+ranges[name]+(name==='Summary'?36:name==='Inputs'?35:name==='Sizing'?39:name==='Gravity'?22:name==='Joints'?36:name==='Wall tests'?34:name==='Crack check'?56:name==='Recovery'?42:name==='Wall controls'?65:name==='Beam 829'?43:11),scale:1,format:"png"});
await fs.writeFile("Proof/"+name+".png",new Uint8Array(await blob.arrayBuffer()))}}
const file=await SpreadsheetFile.exportXlsx(wb);await file.save("M6_Kobe.xlsx");

// T1 worked example and source tables. Run with the project Node runtime.
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
import {homedir} from 'node:os';
import assert from 'node:assert/strict';
const dir=resolve(process.argv[2]||'../outputs/FVD_T1');
const deps=process.env.CODEX_DEPENDENCIES||join(homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies');
const {Workbook,SpreadsheetFile}=await import(pathToFileURL(join(deps,'node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const script='import csv,json,sys\nwith open(sys.argv[1],encoding="utf-8-sig",newline="") as f: print(json.dumps(list(csv.DictReader(f))))';
const read=k=>JSON.parse(execFileSync(join(deps,'python/python.exe'),['-B','-c',script,join(dir,k+'.csv')],{encoding:'utf8'}));
const book=Workbook.create(), navy='#19374E', teal='#09685F', mint='#E3F4EF', amber='#FFEAC0';
const col=i=>String.fromCharCode(66+i), get=(s,a)=>s.getRange(a), put=(s,a,x)=>get(s,a).values=[[x]];
const num=(s,a,fmt)=>get(s,a).setNumberFormat(fmt);
const calc=(s,a,f)=>get(s,a).formulas=[['='+f]];
const bold=(color,size=10)=>({name:'Calibri',size,bold:true,color});
function banner(s,n,i,label,dark=false){
 const r=get(s,'B'+i+':'+col(n-1)+i);r.merge();r.values=[[label]];
 r.format.fill=dark?navy:mint;r.format.font=bold(dark?'#FFFFFF':teal,dark?14:10);
 r.format.rowHeight=dark?29:23;
}
function create(name,title,widths,count){
 const s=book.worksheets.add(name);s.showGridLines=false;
 const r=get(s,'B2:'+col(widths.length-1)+count);
 r.format.font={name:'Calibri',size:10,color:navy};r.format.rowHeight=19;r.format.verticalAlignment='center';
 get(s,'A1').format.columnWidth=2;
 widths.forEach((w,i)=>get(s,col(i)+'2').format.columnWidth=w);
 banner(s,widths.length,2,title,true);return s;
}
function header(s,row,names){
 const r=get(s,'B'+row+':'+col(names.length-1)+row); r.values=[names];
 r.format.fill='#DCE8EF';r.format.font=bold(navy);r.format.wrapText=true;r.format.rowHeight=32;
}
function table(name,title,source,note,fields,wrap=false){
 const rows=read(source),n=fields.length;
 const s=create(name,title,fields.map(f=>f[2]),rows.length+6);
 banner(s,n,3,note);banner(s,n,4,'Source    '+source.split('/').at(-1)+'.csv');
 header(s,6,fields.map(f=>f[1]));
 const r=get(s,'B7:'+col(n-1)+(6+rows.length));
 r.values=rows.map(row=>fields.map(([k,,,fmt])=>{
   assert.ok(k in row,k);if(row[k]==='')return null;
   if(!fmt)return row[k];assert.ok(Number.isFinite(+row[k]));return +row[k];
 }));
 if(wrap){r.format.wrapText=true;r.format.rowHeight=46;}
 fields.forEach((f,j)=>{if(f[3])num(s,col(j)+'7:'+col(j)+(rows.length+6),f[3]);});
 if(name==='Members') rows.forEach((r,i)=>{
   if(['GAP','REVIEW','OVER'].includes(r.status))get(s,'E'+(7+i)).format.fill=amber;
 });
 s.freezePanes.freezeRows(6);s.freezePanes.freezeColumns(3);return s;
}
const dec='#,##0.00',ratio='0.00000',sec='0.0000',whole='0',pct='0.00%';
const sizes=read('Results/Sizing'),m=read('Results/Matched');
const s=create('Decision','Trial 1   /   Damper selection for the 25-storey frame',[16,13,15,16,16,15,16,16,17,16],35);
banner(s,10,3,'Keep Cd 5,200 on all 80 devices. Use α 0.4 and K 362,478.46 kN/m. Building validation remains open.');
banner(s,10,5,'01    M2 Loma Prieta XY   /   Completed 5.50 s nonlinear building interval');
header(s,6,['Metric','P36','Trial 1','Change','With margin','Limit','Use','Status','P36 states','T1 states']);
const cols=[['Force (kN)','force_kN'],['Travel (mm)','travel_mm'],['Speed (m/s)','speed_m_s'],['Work (kJ)','work_kJ']];
for(const [idx,[title,key]] of cols.entries()){
 const i=idx+7;assert.equal(m[idx].measure,key);put(s,'B'+i,title);
 for(const [f,k]of Object.entries({C:'P36',D:'T1',J:'P36_states',K:'T1_states'}))put(s,f+i,+m[idx][k]);
 calc(s,'E'+i,'D'+i+'/C'+i+'-1');
 if(idx<2){
  calc(s,'F'+i,idx?'D8*$C$29+$E$29':'D7*$B$29*$C$29^$D$29');
  calc(s,'G'+i,idx?'$G$29':'$F$29');calc(s,'H'+i,'F'+i+'/G'+i);
  calc(s,'I'+i,'IF(H'+i+'<=1,"Within","Over")');
 }
}
num(s,'C7:D10',dec);num(s,'C9:D9',ratio);num(s,'E7:E10',pct);num(s,'F7:G8',dec);num(s,'H7:H8',pct);
banner(s,10,11,'02    All eight pairs   /   Elastic T1 frame, 96 modes and nonlinear dampers. Stroke is piston travel.');
header(s,12,['Layout','Storey','Cd','Peak kN','Piston m/s','Piston mm','Check kN','Check mm','Max drift %','Device test']);
for(const [j,r]of sizes.entries()){
 const i=13+j;
 for(const [c,k] of Object.entries({B:'layout',C:'level',D:'Cd',E:'force_kN',F:'speed_m_s',G:'piston_mm',J:'drift_pct'}))
   put(s,c+i,c==='B'?r[k]:+r[k]);
 calc(s,'H'+i,'MAX(E'+i+',$B$29*D'+i+'*($C$29*F'+i+')^$D$29)');
 calc(s,'I'+i,'$C$29*G'+i+'+$E$29');
 calc(s,'K'+i,'IF(AND(H'+i+'<=$F$29,I'+i+'<=$G$29),"Within","Over")');
 if(j<4)get(s,'B'+i+':K'+i).format.fill=mint;
}
num(s,'E13:I24',dec);num(s,'F13:F24',ratio);num(s,'J13:J24','0.0000');
banner(s,10,26,'03    Project screening assumptions   /   Numerical study only');
header(s,28,['Force factor','Speed factor','Exponent','Extra mm','Limit kN','Limit mm']);
get(s,'B29:G29').values=[[1.15,1.3,.4,10,3000,125]];get(s,'B29:G29').format.font=bold('#0055AA');
banner(s,10,31,'Kocaeli YX governs the storey 13 force check. M6 storey 25 peaks in force under Kobe XY and in speed under Northridge XY.');
banner(s,10,32,'P36 and T1 use different frames and different mode counts. Only the first block compares building NLTHA.');
banner(s,10,33,'Plate interaction, sampled column PMM and other comparisons need review. See Members, Plates and Columns.');
banner(s,10,34,'Sources    Matched.csv, Sizing.csv, the project damper_sizing module and the T1 material card.');
s.freezePanes.freezeRows(3);
const l=['layout','Layout',10],z=['level','Storey',10,whole],factor=['factor','Cd factor',11,dec];
table('Members','M2   /   Loma Prieta XY member evidence','MembersFinal/MemberChecks',
 'A comparison above 1 needs review. Blank ratios are unavailable or inapplicable.',
 [['family','Member',17],['check','Check',29],['role','Type',15],['status','Status',13],['ratio','Ratio',13,ratio],['storey','Storey',10],['object','Location',30],['record_s','Record s',12,sec],['rows','Rows',11,whole],['above','Above',10,whole],['coverage','Scope',56]],true);
table('Plates','Bottom-storey plate interaction at matched times','Plate/PlateSummary',
 'The 70 / 60 mm columns reuse forces from the installed plate model. No changed plate was installed.',
 [l,['states','States',11,whole],['sampled_ref','Sampled',13,ratio],['peak_ref','All steps',13,ratio],['peak_record_s','Record s',12,sec],['pier','Pier',24],['axial_term','Axial term',13,ratio],['bending_term','Bending',13,ratio],['shear_at_peak','Shear ratio',14,ratio],['plate_pct','Plate share %',13,dec],['V_plate_kN','Plate kN',14,dec],['V_RC_kN','RC kN',13,dec],['V_total_kN','Total kN',14,dec],['S1_70_S2_60','70/60 at 345 MPa',15,ratio],['S1_70_S2_60_335','70/60 at 335 MPa',15,ratio]]);
table('Columns','Storey 25   /   Column axial force and biaxial moment','MembersFinal/ColumnSensitivity',
 'All alternatives hold 276 sampled actions fixed. Only the 20-bar cage is installed.',
 [['column','Column',13],['end','End',9],['variant','Basis',29],['bars','Bars',10,whole],['diameter_mm','Dia. mm',11,whole],['area_mm2','Steel mm²',16,dec],['added_mm2','Extra mm²',15,dec],['ratio','Peak PMM',14,ratio],['record_s','Record s',13,sec],['above','Above',12,whole]]);
table('Devices','M2   /   Twenty completed device histories','Results/Legs',
 'Independent absolute peaks from 2,249 accepted states. Times are seconds from the start of the studied interval.',
 [['device','Leg',12],['leg_axis','Axis',10],['bay','Bay',14],['force_kN','Force kN',15,dec],['force_time_s','Time s',12,sec],['travel_mm','Travel mm',15,dec],['travel_time_s','Time s',12,sec],['speed_m_s','Speed m/s',15,ratio],['work_kJ','Work kJ',15,dec],['sign','Work sign',18]]);
const base=[l,z,['Cd','Cd',10,whole],['event','Record',17],['axis','Axes',9],factor,['force_kN','Force kN',14,dec],['speed_m_s','Speed m/s',14,ratio],['piston_mm','Piston mm',14,dec],['work_kJ','Leg work kJ',15,dec]];
table('Motions','Trial 1   /   Full records on the elastic frame','Results/Motions',
 '432 distinct responses. Each M6 run has two device levels. Drift is shared across these levels.',
 [...base,['drift_x_pct','X drift %',12,sec],['drift_y_pct','Y drift %',12,sec],['seconds','Duration s',12,dec],['energy_error','Work error',14,'0.00E+00']]);
table('Refinement','Governing motions   /   Half-step checks','Results/Refined',
 '19 distinct responses. Changes are relative to the corresponding original step.',
 [...base,['step_s','Step s',12,ratio],['force_kN_change_pct','Force Δ %',15,'0.000000'],['piston_mm_change_pct','Piston Δ %',15,'0.00000000']]);
book.recalculate();
for(const [j,r]of sizes.entries()){
 assert.ok(Math.abs(get(s,'H'+(13+j)).values[0][0]-Number(r.force_check_kN))<1e-7);
 assert.ok(Math.abs(get(s,'I'+(13+j)).values[0][0]-Number(r.travel_check_mm))<1e-7);
}
for(const [i,row]of m.entries())assert.ok(Math.abs(get(s,'E'+(i+7)).values[0][0]*100-Number(row.change_pct))<1e-7);
await (await SpreadsheetFile.exportXlsx(book)).save(join(dir,'FVD_T1.xlsx'));
if(process.env.FVD_PREVIEW){
 const png=await book.render({sheetName:'Decision',range:'A1:K34',scale:1,format:'png'});
 (await import('node:fs')).writeFileSync(join(dir,'Decision.png'),new Uint8Array(await png.arrayBuffer()));
}

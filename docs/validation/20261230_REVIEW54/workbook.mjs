// Review 54. [REF docs/source/docs/validation/20261230_REVIEW54/workbook.mjs.md]
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
import {homedir} from 'node:os';
import assert from 'node:assert/strict';
const dir=resolve(process.argv[2]||'../outputs/Study54/Review');
const deps=process.env.CODEX_DEPENDENCIES||join(homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies');
const {Workbook,SpreadsheetFile}=await import(pathToFileURL(join(deps,'node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const script='import csv,json,sys\nwith open(sys.argv[1],encoding="utf-8-sig",newline="") as f: print(json.dumps(list(csv.DictReader(f))))';
const read=k=>JSON.parse(execFileSync(join(deps,'python/python.exe'),['-B','-X','utf8','-c',script,join(dir,k+'.csv')],{encoding:'utf8',maxBuffer:8*1024*1024}));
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

 s.freezePanes.freezeRows(6);s.freezePanes.freezeColumns(3);return s;
}
const dec='#,##0.00',ratio='0.000000',sec='0.0000',whole='0',pct='0.00%';


import {readFileSync,writeFileSync} from 'node:fs';
const ref='../../../kobe-y-drift-nltha-speed/REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/';
const s=table('Decision','54    /    Damped outrigger study     •     Candidate sizes under saved actions','Decision54',
 '59 completed windows   |   48 P36, 9 revised, 2 EA1 sensitivities. No revised steel or high strength building response.',
 [['id','ID',8],['member','Member',21],['level','Storeys',14],['option','Section or assignment in mm',38],['check','Comparison',42],['status','Use',34]]);
get(s,'G7:G18').format.fill=amber;
banner(s,6,20,'Controlling checks    /    A ratio below 1 applies only to the indicated comparison.',true);
const metrics=[
 ['C','Gross axial +5%','MAX(Columns!H7:H31)','S1 · M70','0.40 fck comparison plus weight','Fixed forces only'],
 ['C','PMM sensitivity','MAX(Columns!J7:J31)','S14 · M45','Reduced strain at 0.002 and +5%','Bounds and paired forces'],
 ['R','Box · 0%','MAXIFS(Boxes!K7:K506,Boxes!C7:C506,"Zero",Boxes!D7:D506,1,Boxes!E7:E506,"Offset",Boxes!F7:F506,950,Boxes!H7:H506,90,Boxes!I7:I506,60)','S13 · beam 331','Full horizontal force and offsets','Steel substitute'],
 ['H','I1200 section','Sections!J9','Independent maxima','600 mm gross wall','Section only'],
 ['H','I1200 seat','Sections!N9/Sections!O9','Expected transfer / resistance','1,920 mm available','Insufficient seat'],
 ['W','Outside elastic','SUM(Plate!J7:J65)','Shell and window pairs','Normal and shear strain bounds','Includes EA1 separately']];
header(s,21,['Ref','Measure','Value','Controls','Interpretation','Scope']);
metrics.forEach(([id,name,formula,where,basis,scope],i)=>{
 const r=i+22;get(s,'B'+r+':G'+r).values=[[id,name,null,where,basis,scope]];
 calc(s,'D'+r,formula);num(s,'D'+r,i===5?whole:'0.00000');
 get(s,'D'+r).format.fill=(i===4||i===5)?amber:mint;
});
banner(s,6,29,'Figures use synchronized histories. The red dot marks the largest absolute ordinate. A hollow circle marks the start.');
banner(s,6,30,'Curves54.zip holds 600 CSV traces. Trace lists their paths and extrema. Exchange54.csv maps existing IFC IDs to these options.');
banner(s,6,31,'No local plate or frame fibre stress–strain series was saved. Nominal and cut averages must stay separate from material data.');
for(const [tab,file,title,note] of [
 ['Kocaeli plots','kocaeli','M5    /    Kocaeli XY    •    Plate and pier at the same base cut','The two frames and cages differ. Gross stress uses 600 mm. Plate stress uses 36 and 55 mm. Local layer stress was unavailable.'],
 ['Wall plots','wall','M2 T1    /    Loma Prieta XY     •     Wall and plate','Panel 113133 is local. Other plots use X6 at 6–8 m, base cut. RC mean strain and cut stress are section quantities.'],
 ['Frame plots','frame','M2 T1    /    Loma Prieta XY     •     Beam and column','Nominal bending ignores axial force. End I uses reversed end action for internal bending. See Sample data.'],
 ['Link plots','links','Recorded RC coupling beam and steel brace','M2 T1 Loma Prieta XY at left. M5 B21 Gorkha XY at right. No steel receiver or steel coupling beam was installed.'],
 ['Building plots','building','M2 T1    /    Loma Prieta XY     •     Device and building','Reported signs retained. The terminal force direction has no independent verification. No loop energy inferred.'],
 ['Device plots','fvd','M2, M4 and M6    /    Device loops under earthquake loading','Blue = P36. Green = revised T1. Each device governs absolute force in its own window. Stroke maxima may occur elsewhere.']]){
 const sh=create(tab,title,[25,25,25,25,25,25],34);banner(sh,6,3,note);
 sh.images.add({dataUrl:'data:image/png;base64,'+readFileSync(join(dir,'art',file+'.png')).toString('base64'),
   anchor:{from:{row:4,col:1},extent:{widthPx:963,heightPx:693}}});
}
const tab=(name,title,file,note,spec,wrap=false)=>table(name,title,file,note,
 spec.split('|').map(a=>{const [key,h,w,fmt]=a.split(':');return [key,h,+w,({r:ratio,d:dec,n:whole,t:sec})[fmt]];}),wrap);
tab('Columns','01    /    Column schedule    •    8 effective Ø16 legs at 75 mm each way','AxialSchedule54',
 'PMM combines axial and biaxial bending. Reduced strain and 5% action sensitivity are separate from the nominal comparison.',
 'storey:S:7:n|size_mm:Side mm:11:n|fck_MPa:MPa:10:n|bars:Ø40 bars:10:n|compression_kN:Compression kN:18:d|ref040:Gross:13:r|ref040_plus:Gross +5%:13:r|pmm:PMM:13:r|pmm_002_plus:PMM +5%:13:r|steel_use_plus:Shear +5%:13:r|ash_use:Tie use:13:r|clear_mm:Clear mm:11:d|steel_pct:Steel %:13:d|axial_job:Axial source:49|axial_column:ID:11');
tab('Sections','02    /    Welded steel coupling beam candidates','SteelSections',
 'Depth, flange width, web and flange thickness in mm. The right-hand columns check load transfer separately.',
 'option:Option:13|d_mm:Depth:10:n|bf_mm:Width:10:n|tw_mm:Web:10:n|tf_mm:Flange:11:n|kg_m:kg/m:12:d|phiV_kN:Shear kN:15:d|signed_max:Sample:14:r|bound_max:Bound:14:r|ULS_max:ULS:14:r|Le_mm:Seat mm:14:d|stiff_max_mm:Stiffener mm:14:d|Vbe_kN:Transfer kN:15:d');
const st=book.worksheets.getItem('Sections');
put(st,'O6','Seat limit kN');get(st,'O6').format.columnWidth=16;
get(st,'O7:O9').values=read('SteelTransfer').filter(x=>+x.bw_mm===600 && +x.fc_MPa===36).map(x=>[+x.seat_kN]);
num(st,'O7:O9',dec);
tab('Seat','03    /    Coupling transfer over 1,920 mm','SteelTransfer','H5-1M comparison. Net wall widths and cylinder strengths are sensitivities.',
 'option:Option:14|bw_mm:Width mm:14:n|fc_MPa:MPa:11:n|g_mm:g mm:12:n|Vbe_kN:Expected kN:16:d|seat_kN:Available kN:17:d|Le_mm:Required mm:17:d|short_mm:Short mm:14:d|transfer_use:Ratio:14:r|status:Seat:25');
tab('Steel histories','04    /    Coupling actions by window','SteelWindows','Face actions projected from the saved RC beam. No steel link histories.',
 'option:Option:13|job:Window:50|object:ID:9|storey:S:8:n|record_s:Record s:13:t|N_kN:N kN:14:d|V_kN:V kN:14:d|M_kNm:M kN m:13:d|sampled_max:Sample:14:r|bound_max:Bound:14:r|over_bound:Over 1:10:n');
tab('Boxes','05    /    Receiver box comparison','ReceiverBox54','H share of 1 means all horizontal demand in one receiver. Offset includes 575 mm vertical and 25 mm transverse eccentricities.',
 'diameter_mm:CHS mm:12:d|case:Residual case:16|H_share:H share:11:d|mode:Position:13|width_mm:Width mm:12:n|depth_mm:Depth mm:12:n|flange_mm:Flange mm:12:n|web_mm:Web mm:11:n|kg_m:kg/m:13:d|peak:Peak use:13:r|over_beams:Over 1:10:n|beam:ID:9|storey:S:7:n|column_mm:Column mm:14:n|net_weight_kN_m:Net kN/m:14:d|governs:Controls:23');
tab('Apex','06    /    Brace action at the receiver','ReceiverLoads54','The zero comparison has no compression credit. Published research cases are sensitivities.',
 'diameter_mm:CHS mm:14:d|wall_mm:Wall mm:13:d|case:Case:19|KL_r:KL/r:13:d|leg_T_kN:T kN:17:d|leg_C_kN:C kN:17:d|vertical_kN:Vertical kN:18:d|horizontal_kN:Horizontal kN:18:d');
tab('Plate','07    /    Plate envelope audit','Plate54','Outside counts shell locations beyond the elastic strain bound. Independent force and strain extrema do not form a loop.',
 'job:Window:50|variant:Series:14|pairs:Pairs:10:n|low55:55 mm:10:n|eps22:Abs ε22:15:r|gamma:Abs γ12:15:r|normal_limit:ε bound:14:r|peak_ratio:Peak ratio:14:r|outside:Outside:12:n|peak_tag:Shell:14:n|storey:S:9:n|shear_ratio:γ ratio:14:r|separate_abs22_MPa:Abs σ22 MPa:17:d|separate_tau_MPa:Abs τ MPa:15:d');
tab('Shell flags','08    /    Strain evidence by shell','BeyondElastic54','GP is the in-plane Gauss point. Layer plastic strain and time are unavailable.',
 'job:Window:50|plate:Shell:14:n|rc:RC tag:13:n|storey:S:8:n|t_mm:mm:8:n|point:GP:9:n|channel:Strain:14|absolute:Peak:14:r|limit:Bound:14:r|ratio:Ratio:14:r');
tab('Dampers','09    /    Damper envelopes from Review 51',ref+'REVIEW_51/DamperEnvelope','Terminal movement includes spring movement. Piston travel has its own column. Full reduced motions and building windows differ.',
 'source:Series:24|layout:Case:10|level:Storey:12|force_kN:Force kN:15:d|force_event:Motion:22|stroke_mm:Piston mm:14:d|stroke_event:Motion:21|terminal_mm:Terminal mm:16:d|force_ratio:Force use:14:r|travel_basis:Travel basis:22');
tab('Trace','10    /    Path inside Curves54.zip and signed extrema','Trace54','Same-time pairs only. Each column peak has its own time. Units appear in channel names. Milli = per thousand.',
 'kind:Trace:19|location:Location:36|channel:Channel:23|points:Rows:11:n|max_gap_s:Gap s:12:t|min:Min:16:t|max:Max:16:t|record_s:Peak s:12:t|path:CSV in archive:72');
for (const [name,note] of [['Sample','M2 T1 wall and frame samples. Milli = per thousand. Curvature is in 1/km.'],
 ['P36','M5 Kocaeli XY. Base plate 36 mm. The last two columns are average stress in MPa.'],
 ['L5R40','M5 Kocaeli XY. Base plate 55 mm. The last two columns are average stress in MPa.'],
 ['Transfer','M2 T1 coupling L833 and X6 base actions. Positive pier axial force is compression.'],
 ['Building','M2 T1 damper 710013, terminal quantities and global response.'],['Brace','M5 B21 brace 1236. Gross stress uses the actual CHS 406.4 × 21.']]){
 const file='art/'+name;
 const fields=Object.keys(read(file)[0]).map(k=>[k,k.replaceAll('_',' '),17,k.endsWith('_s')?sec:ratio]);
 table(name+' data','Earthquake histories     /     '+name,file,note,fields);
}
tab('Sources','11    /    Technical references','Sources54','Read with README_steel, README_receiver, README_axial and README_probes in the review folder.',
 'reference:Source:32|section:Section:35|role:Purpose:51|url:Link:81',true);
tab('Inventory','Assignment inventory   /   All completed windows','Inventory54','Counts describe constitutive assignments before loading. Plate bindings were checked separately. Elastic arms transfer forces.',
 'job:Window:47|layout:Case:9|series:Series:12|motion:Motion:21|EA:EA ratio:12:r|beam:Beam parts:13:n|column:Columns:12:n|wall:RC walls:11:n|plate:Steel plates:13:n|hinge:Hinges:11:n|brace:Braces:10:n|FVD:FVDs:10:n|elastic_arms:Elastic arms:14:n|embedded:Ties to wall:13:n');
tab('Load split','Signed shear at peak total shear    /    375 cuts per revised window','Balance54','Separate peak per cut. Shares can exceed 100% if components oppose. Residuals in Balance54.csv cover all states.',
 'job:Window:48|pier:Pier:30|z_m:z m:9:d|t_s:Record s:12:t|V_kN:Total kN:15:d|plate_kN:Steel kN:15:d|rc_kN:RC kN:15:d|link_kN:Link kN:14:d|plate_signed:Steel share:14:r|rc_signed:RC share:14:r|link_signed:Link share:14:r');
book.recalculate();
const results=get(s,'D22:D27').values.flat();
console.log(results);
for(const [i,x] of [0.95409,0.94555,0.933225,0.97953,1.48609,903].entries())
 assert.ok(Number.isFinite(results[i])&&Math.abs(results[i]-x)<0.0001,JSON.stringify(results));
await (await SpreadsheetFile.exportXlsx(book)).save(join(dir,'Depth650_Review_54.xlsx'));
const png=await book.render({sheetName:'Decision',range:'A1:G31',scale:0.85,format:'png'});
writeFileSync(join(dir,'Decision.png'),new Uint8Array(await png.arrayBuffer()));

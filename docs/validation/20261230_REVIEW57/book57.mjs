// Review 57. [REF docs/source/docs/validation/20261230_REVIEW57/book57.mjs.md]
// [REF ../20261230_REVIEW56/workbook.mjs, README_wall.md, README_column.md, README_diagonal.md]
// Run from the repository root with the Review 57 CSV directory as the first argument.
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
import {homedir,setPriority,constants} from 'node:os';
import {existsSync,readdirSync,writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';

setPriority(0,constants.priority.PRIORITY_LOW);
const dir=resolve(process.argv[2]||'../outputs/Study57/Review');
const filename=join(dir,'Depth650_Review_57.xlsx');
const preview=process.argv.includes('--preview');
if(!preview) assert(!existsSync(filename),'Preserve the existing workbook. Supply a fresh output directory with the same CSVs.');
const deps=process.env.CODEX_DEPENDENCIES||join(homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies');
const py=join(deps,'python/python.exe');
const toolkit=process.env.SPREADSHEET_TOOLS||join(homedir(),'.codex/plugins/cache/openai-primary-runtime/spreadsheets/26.1130.10127/skills/spreadsheets/container_tools');
const {Workbook,SpreadsheetFile}=await import(pathToFileURL(join(deps,'node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const read=(name)=>JSON.parse(execFileSync(py,['-B','-X','utf8','-c',
 'import csv,json,sys\nwith open(sys.argv[1],encoding="utf-8-sig",newline="") as f:print(json.dumps(list(csv.DictReader(f))))',join(dir,name)],{maxBuffer:16*1024*1024}));
const files=readdirSync(dir).filter(n=>n.endsWith('57.csv')).sort();
const sources=Object.fromEntries(files.map(n=>[n.slice(0,-6),read(n)]));
const workbook=Workbook.create(), tabs=[], index=[], fmt={r:'0.00000',d:'#,##0.00',n:'#,##0',s:'0.0000',e:'0.0000000',p:'0.00%'};
const dark='#19374E',teal='#09685F',pale='#E3F4EF',outline='#81A2B5';
const font=(color=dark,bold=false,size=10)=>({name:'Calibri',size,bold,color});
const col=i=>String.fromCharCode(66+i);
const cell=(s,key)=>s.getRange(key);
const write=(s,key,val)=>cell(s,key).values=[[val]];
const formula=(s,key,fx)=>cell(s,key).formulas=[['='+fx]];
function banner(s,i,n,label,title=false){
 const target=cell(s,'B'+i+':'+col(n-1)+i);
 target.merge();target.values=[[label]];
 target.format.fill=title?dark:pale;
 target.format.font=font(title?'#FFFFFF':teal,true,title?14:10);
 target.format.rowHeight=title?28:20;
 target.format.horizontalAlignment='left';
 if(title)target.format.borders={bottom:{style:'thin',color:outline}};
}
function headings(s,i,headers){
 const target=cell(s,'B'+i+':'+col(headers.length-1)+i);
 target.values=[headers];target.format.fill='#DCE8EF';target.format.font=font(dark,true);
 target.format.horizontalAlignment='center';target.format.wrapText=true;target.format.rowHeight=30;
}
const red={fill:'#FBE1D9',font:{bold:true,color:'#923724'}};
function flag(target,bound=1){target.conditionalFormats.add('cellIs',{operator:'greaterThan',formula:bound,format:red});}
function sheet(name,title,widths,last,note){
 const s=workbook.worksheets.add(name);s.showGridLines=false;
 const end=col(widths.length-1);
 const box=cell(s,'A1:'+end+last);
 box.format.font=font();box.format.verticalAlignment='center';box.format.rowHeight=14;
 cell(s,'A1').format.columnWidth=2.71484375; // Normal Calibri 11, digit width 7 px, 5 px padding.
 widths.forEach((v,i)=>{cell(s,col(i)+'2').format.columnWidth=v;});
 banner(s,2,widths.length,title,true);
 write(s,'B3',name);cell(s,'B3').format.font=font(teal,true);
 cell(s,'B4').format.rowHeight=6;
 banner(s,5,widths.length,note);
 tabs.push({s,name,end,last});
 return s;
}
// One physical source row for each governing maximum in a group.
// Ties keep the earliest source row. This never combines independent extrema into synthetic records.
function peaks(rows,by,keys){
 const groups=new Map();
 for(const row of rows){
  const key=by.map(k=>row[k]).join('/');
  if(!groups.has(key))groups.set(key,{});
  const g=groups.get(key);
  for(const k of keys){
   assert(Number.isFinite(+row[k])&&row[k]!=='',k);
   if(!(k in g)||+row[k]>+g[k][k])g[k]=row;
  }
 }
 return [...groups.values()].flatMap(g=>[...new Set(Object.values(g))]);
}
function table(name,title,source,note,definition,subset=null,mode='All rows',wrap=false){
 const raw=sources[source], rows=subset||raw;
 assert(raw?.length&&rows.length,source);
 const fields=definition.split('|').map(part=>part.split(':'));
 const n=fields.length,last=6+rows.length;
 const s=sheet(name,title,fields.map(f=>+f[2]),last,note);
 headings(s,6,fields.map(f=>f[1]));
 const body=cell(s,'B7:'+col(n-1)+last);
 body.values=rows.map(row=>fields.map(([k,,,type])=>{
   assert(k in row,k);const value=row[k];if(value==='')return null;
   if(!type)return value;
   assert(Number.isFinite(+value),value);return +value;
 }));
 if(wrap){body.format.wrapText=true;body.format.rowHeight=30;}
 fields.forEach(([key,,w,kind,highlight],j)=>{
   const c=col(j),range=cell(s,c+'7:'+c+last);
   if(kind) {
    assert(fmt[kind],key);range.setNumberFormat(fmt[kind]);range.format.horizontalAlignment='right';
    if(highlight)flag(range);
   }
 });
 if(name!=='Decision'){s.freezePanes.freezeRows(6);s.freezePanes.freezeColumns(2);}
 index.push({source:source+'57.csv',rows:raw.length,shown:rows.length,tab:name,selection:mode});
 return s;
}
const summary=table('Decision','Review 57    /    Trial 3 assignments and outstanding checks','Decision',
 'Hold final acceptance. The seven short T3 tests target earlier peaks. Separate options have no matched T3 history.',
 'id:ID:15|member:Member:23|level:Storeys:15|option:Assignment or option (mm):43|check:Evidence:47|status:Result:15',null,'All rows',true);
cell(summary,'G7:G19').format.horizontalAlignment='center';
for(const status of ['EXCEEDS','HOLD','OPEN','CONCEPT']){
 cell(summary,'G7:G19').conditionalFormats.add('containsText',{text:status,format:['HOLD','EXCEEDS'].includes(status)?red:{fill:'#FFEAC0',font:{color:'#804914',bold:true}}});
}
summary.tabColor=teal;
const rank=table('Windows','Earthquake selection    /    Previous nonlinear building results','Critical',
 'Rank uses the P36 peak per layout. A blank rank means no comparable P36 result. Reduced T1 peaks cover the entire record.',
 'layout:Layout:12|event:Motion:18|axis:Axis:9|part:Part:8:n|start_s:Start (s):12:s|end_s:End (s):12:s|rank:Rank:9:n|selected:Chosen (1):11:n|common:Common (1):13:n|P36_peak:P36 D/C:13:r:!|P36_kind:Historical screen:28|P36_over:Over:9:n|P36_references_above:Refs > 1:11:n|P36_gaps:Gaps:10:n|seven_mean_screen:Mean of 7:13:r|other_closed:Other jobs:11:n|reduced_T1_full_force_kN:T1 full (kN):16:d|reduced_T1_full_stroke_mm:T1 full (mm):15:d|P36_run:Archived run:57');
cell(rank,'I7:I139').conditionalFormats.add('cellIs',{operator:'equal',formula:1,format:{fill:pale,font:{bold:true,color:teal}}});
const selected=sources.Critical.map((v,i)=>+v.selected?i+7:null).filter(Boolean);
assert.equal(selected.length,7);
tabs[0].last=31;
cell(summary,'B20:G31').format.font=font();
cell(summary,'B20:G31').format.rowHeight=14;
cell(summary,'B20:G31').format.verticalAlignment='center';
banner(summary,21,6,'Each T3 test uses part 1 in XY. Gorkha XY is the common comparison across all seven earlier layouts.');
headings(summary,22,['Case','Motion','Start (s)','Previous governing check','P36 peak D/C','End (s)']);
selected.forEach((row,j)=>{
 ['B','C','F','L','K','G'].forEach((c,k)=>formula(summary,col(k)+(23+j),'Windows!'+c+row));
});
for(const c of ['D','G'])cell(summary,c+'23:'+c+'29').setNumberFormat(fmt.s);
cell(summary,'E23:E29').format.horizontalAlignment='center';
cell(summary,'F23:F29').setNumberFormat(fmt.r);flag(cell(summary,'F23:F29'));
banner(summary,31,6,'Ratios above one require review. Results from earlier buildings and untested alternatives remain separate.');

const job='job:Source run:53|', level='storey:Storey:11:n|', pier='pier:Wall pier:30|', cut=job+level+pier+'z_m:Elevation (m):13:d|';
const plate='t_mm:Plate (mm):12:n|fy:Yield (MPa):13:n|';
const demand='elastic:Elastic:13:r:!|independent:Independent:15:r:!|sample:Sampled:13:r:!|';
const details='each_n:Bars per diagonal:12:n|db_mm:Bar Ø (mm):12:n|pitch_mm:Pitch (mm):12:n|';
const when='object:Member:13|record_s:Time (s):12:s|sample_V_kN:V (kN):14:d|sample_N_kN:N (kN):14:d|sample_M_face_kNm:M (kNm):14:d|';
table('Wall elastic','T3 walls    /    Governing elastic sections by layout','WallElastic',
 'Mesh ratios compare a capacity target with the bar contribution. The shear ratio compares elastic demand with resistance.',
 'layout:Layout:16|'+level+pier+'net_mm:Net RC (mm):13:n|plate_mm:Plate (mm):12:n|V_kN:V (kN):13:d|shear_use:Shear:12:r:!|bending_use:Bending:13:r:!|end_use:End:12:r:!|plate_use:Plate:12:r:!|use:Envelope:13:r:!|ceiling_use_415:Mesh 415:13:r:!|ceiling_use_500:Mesh 500:13:r:!|ceiling_use_550:Mesh 550:13:r:!|shear_case:Shear combination:48',
 peaks(sources.WallElastic,['layout'],['shear_use','bending_use','end_use','plate_use','ceiling_use_415','ceiling_use_500','use']),'Peaks by layout');
table('Wall forces','Earlier nonlinear runs    /    Governing wall cuts','WallComponents',
 'Shears and signed percentages coincide at the RC peak. End and plate references have their own times. Negative shares indicate opposing actions.',
 cut+'old_t:Plate (mm):12:n|record_s:RC time (s):12:s|V:Total (kN):13:d|Vp:Plate (kN):13:d|Vr:RC (kN):13:d|Vl:Link (kN):13:d|RC_pct:RC (%):13:d|plate_pct:Plate (%):13:d|M45_RC:RC M45:13:r:!|M50_RC:RC M50:13:r:!|T3_RC_end:End ref.:13:r:!|T3_RC_end_s:End time (s):12:s|old_plate_NMV:Plate ref.:13:r:!|old_plate_NMV_s:Plate time (s):13:s',
 peaks(sources.WallComponents,['job'],['M45_RC','old_plate_NMV','T3_RC_end']),'Peaks by run');
table('Wall lines','Earlier nonlinear runs    /    X wall line checks','WallLines',
 'The signed sum includes three piers at a common instant. Local excess remains a separate check.',
 job+level+'line:Line:10|at_s:Time (s):12:s|sum_cap:Total cap (kN):15:d|Vrc_sum:RC (kN):15:d|Vp_sum:Plate (kN):15:d|signed_ratio:Signed ratio:14:r:!|sum_abs_ratio:Absolute ratio:14:r:!|outside_kN:Excess (kN):14:d|sum_individual_excess:Local excess (kN):16:d|excess_s:Local time (s):14:s');
table('Wall stiffness','Separate plate option    /    Sensitivity to assumed shear stiffness','WallTangent',
 'G and G/2 refer to RC shear stiffness. The origin model resets the force split. The incremental model preserves earlier signed actions. Neither verifies sharing.',
 cut+'new_t:Plate (mm):12:n|plate_fy:Yield (MPa):13:n|cap_RC:RC cap (kN):15:d|min_possible_M45:Lower bound M45:15:r:!|min_possible_M50:Lower bound M50:15:r:!|G_zero_105:G origin +5%:14:r:!|half_zero_105:G/2 origin +5%:14:r:!|G_signed_105:G incremental +5%:17:r:!|half_signed_105:G/2 incremental +5%:18:r:!|G_signed:G incremental:16:r:!|half_signed:G/2 incremental:17:r:!',
 peaks(sources.WallTangent,['job'],['min_possible_M45','G_signed_105','half_signed_105','G_zero_105','half_zero_105']),'Peaks by run');
table('Column checks','Column demands    /    Nine earlier building runs','ColumnClaude',
 'Design and confined references use different resistance assumptions. Base actions are simultaneous at the reported base instant.',
 'run:Source run:53|states:States:11:n|ends:Ends:10:n|samples:Samples:12:n|design_use:Design:13:r:!|axial_use:Axial:13:r:!|M45_plain_use:M45 plain:13:r:!|M45_confined_use:M45 confined:14:r:!|sample_080P0_use:Sampled 0.8 P₀:14:r:!|all_axial_080P0_use:All axial 0.8 P₀:15:r:!|base_net002:Base 0.002:13:r:!|base_column:Base ID:12|base_time_s:Time (s):12:s|base_kN:P (kN):14:d|base_My_kNm:My (kNm):14:d|base_Mz_kNm:Mz (kNm):14:d');
table('Base actions','Column bases    /    Response under saved forces','ColumnBase',
 'Each row identifies a base column and cage assumption. Axial and interaction peaks can govern at different times.',
 job+'column:Column:12|geometry:Geometry:24|card:Cage ID:23|fco_MPa:Unconfined (MPa):14:n|Pmax_kN:Peak P (kN):14:d|axial_record_s:P time (s):12:s|My_at_Pmax_kNm:My at P (kNm):14:d|Mz_at_Pmax_kNm:Mz at P (kNm):14:d|pmm_at_Pmax:PMM at P:13:r:!|net_uniform_002_use:Net 0.002:13:r:!|pmm_reference:PMM ref.:13:r:!|record_s:PMM time (s):14:s|compression_kN:P (kN):14:d|My_kNm:My (kNm):14:d|Mz_kNm:Mz (kNm):14:d');
table('Column cages','Column sections    /    Confinement assumptions','ColumnCards',
 'The peak is reachable only when it lies within the strain cutoff. Compare effective core pressure and stress at the actual saved strain.',
 'card:Cage ID:23|geometry:Geometry:24|columns:Count:11:n|size_mm:Side (mm):12:n|bars:Bars:10:n|grade_MPa:Grade (MPa):13:n|pitch_mm:Pitch (mm):12:n|link_mm:Hoop (mm):12:n|cross_mm:Cross (mm):13:n|legs:Legs:10:n|fco_MPa:Unconfined (MPa):15:d|pressure_MPa:Pressure (MPa):14:d|fcc_MPa:Confined (MPa):14:d|eps_cc:Peak strain:15:e|eps_cu:Cutoff:15:e|peak_reachable:Reachable (1):14:n|max_saved_strain:Saved strain:14:e|MPa_at_saved_strain:Saved stress (MPa):15:d');
table('Column levels','Column options    /    Governing members by study and storey','ColumnMembers',
 'The 0.40 fck reference uses the gross area. Separate cage options have no matching nonlinear building response.',
 'study:Study:20|'+level+'column:Column:12|card:Cage ID:23|size_mm:Side (mm):12:n|bars:Bars:10:n|grade_MPa:Grade (MPa):13:n|hoop_mm:Hoop (mm):12:n|cross_mm:Cross (mm):12:n|pitch_mm:Pitch (mm):12:n|P_kN:P (kN):14:d|ref040_fck:0.40 fck:13:r:!|Ash_use:Ties:13:r:!|vt_use:V and T:13:r:!|V_clear_kN:V (kN):13:d|T_kNm:T (kNm):13:d|peak_job:Source run:53',
 peaks(sources.ColumnMembers,['study','storey'],['vt_use','ref040_fck','Ash_use']),'Peaks by study and storey');
table('Diagonals','T3 coupling beams    /    Elastic checks and earlier actions','DiagonalChecks',
 'Independent maxima and simultaneous samples are separate checks. Negative margins show space conflicts at the pier.',
 'opening:Opening:27|'+level+details+'plate_mm:Plate (mm):13:n|V_capacity_kN:V cap (kN):14:d|N_capacity_kN:N cap (kN):14:d|detail_margin_mm:Detail margin (mm):15:d|trim_margin_mm:Trim margin (mm):16:d|'+demand+when+job+'status:Finding:25');
table('Diagonal repair','RC coupling option    /    Revised reinforcement at each opening','DiagonalRepair',
 'Margins include the available anchorage and cage width. Retain transfer and pitch checks even where elastic demand is low.',
 'opening:Opening:27|'+level+details+'seat_margin_mm:Seat (mm):13:d|tip_margin_mm:Tip (mm):13:d|face_margin_mm:Face (mm):13:d|lane_margin_mm:Lane (mm):13:d|trim_margin_mm:Trim (mm):13:d|confinement_415:Ties 415:13:r:!|'+demand+when+'status:Finding:58');
table('Diagonal options','RC coupling alternatives    /    Geometry and demand','DiagonalRemedy',
 'These options use saved actions. Width fit covers the available lane only. End transfer and seismic performance remain open.',
 level+'arrangement:Arrangement:20|depth_mm:Depth (mm):13:n|columns:Columns:12:n|pitch_basis:Pitch basis:15|width_fit:Fit (1):10:n|available_mm:Space (mm):13:d|lane_mm:Lane (mm):12:d|margin_mm:Margin (mm):14:d|'+details+demand+'box:Box:13:r:!|status:Finding:46|'+job+'object:Member:13|record_s:Time (s):13:s');

table('Steel transfer','Separate steel transfer option    /    Saved actions and protected mechanism','Jamb',
 'A conditional calculation. The 150 mm plate uses 440 MPa. Thinner plates use 335 MPa. This geometry does not represent the T3 assignment.',
 level+'basis:Basis:18|'+plate+'V_kN:Shear (kN):14:d|M_kNm:Moment (kNm):15:d|N_kN:Axial (kN):14:d|linear_N:Linear N (kN):15:d|linear_V:Linear V (kN):15:d|panel:Panel:13:r:!|bottom:Lower end:13:r:!|top:Upper end:13:r:!|arm:Arm:13:r:!|control:Maximum:14:r:!');
const jamb='required_share:Required share:16:p|elastic_share:Elastic share:15:p|RC_saved:Saved RC:13:r:!|RC_G:RC at G:13:r:!|RC_half:RC at G/2:13:r:!|rc_NM:RC N and M:14:r:!|plate_VM:Plate VM:13:r:!|full_cut_VM:Full cut VM:13:r:!|full_cut_shear:Full shear:13:r:!|end_RC:RC end:13:r:!|end_plate:Plate end:13:r:!';
table('Jamb levels','Separate steel transfer option    /    Governing pier by level and axis','JambLevels',
 'The elastic share depends on ideal bond and assumed stiffness. Actual dynamic load sharing remains unverified.',
 'axis:Axis:16|'+level+pier+plate+'Vtotal_kN:V (kN):15:d|RC_limit_kN:RC cap (kN):14:d|'+jamb+job+'total_time:V time (s):14:s');
table('Jamb cuts','Separate steel transfer option    /    Governing cuts from each earlier run','JambCuts',
 'VM denotes the von Mises reference. Each utilization may govern at a different time. See JambCuts57.csv for every section.',
 cut+plate+jamb+'record_s:Plate time (s):14:s|plate_N:Plate N (kN):16:d|plate_M:Plate M (kNm):17:d|plate_V:Plate V (kN):16:d',
 peaks(sources.JambCuts,['job'],['plate_VM','RC_G','RC_half','full_cut_VM']),'Peaks by run');
table('Column sources','Earlier nonlinear evidence    /    Column history coverage','ColumnEvidence',
 'Each earlier run has its own receipt. See ColumnEvidence57.csv for every file digest.',
 job+'identical_columns:Matched columns:15:n|states:States:12:n|max_core_strain:Core strain:14:e|max_cover_strain:Cover strain:14:e|max_core_stress_MPa:Core (MPa):15:d|peak_core_ratio:Core ratio:13:r:!|max_cutoff_use:Cutoff use:14:r:!|finished_sha256:Finished receipt · SHA-256:79|native_sha256:Native data · SHA-256:79');
table('Diagonal sources','T3 elastic evidence    /    Coupling beam files','DiagonalSources',
 'The five digests identify each model, configuration, source record, native force file and reinforcement schedule.',
 'layout:Layout:20|case:Combination:55|model_sha256:Model · SHA-256:79|config_sha256:Configuration · SHA-256:79|source_sha256:Source · SHA-256:79|actions_sha256:Actions · SHA-256:79|bars_sha256:Bars · SHA-256:79');
table('Wall sources','T3 elastic evidence    /    Wall files','WallSources',
 'WallSources57.csv also records the source directory for each combination.',
 'layout:Layout:18|combination:Combination:52|model:Model · SHA-256:79|config:Configuration · SHA-256:79|source:Source · SHA-256:79|actions:Actions · SHA-256:79');
for(const file of files)if(!index.some(x=>x.source===file)){
 index.push({source:file,rows:sources[file.slice(0,-6)].length,shown:0,tab:'Companion CSV',selection:'See the complete file'});
}
const listing=sheet('File index','Review 57    /    Companion data and worksheet coverage',[30,32,18,18,36],6+index.length,
 'Each sheet shows selected columns. Use the named CSV for full precision, additional fields and all section rows.');
headings(listing,6,['Worksheet','Companion CSV','Source rows','Displayed rows','Row selection']);
cell(listing,'B7:F'+(6+index.length)).values=index.map(v=>[v.tab,v.source,v.rows,v.shown,v.selection]);
cell(listing,'D7:E'+(6+index.length)).setNumberFormat(fmt.n);
listing.freezePanes.freezeRows(6);
workbook.recalculate();
const summaryValues=cell(summary,'B23:G29').values;
selected.forEach((j,i)=>{
 const r=sources.Critical[j-7];
 assert.deepEqual(summaryValues[i],[r.layout,r.event,+r.start_s,r.P36_kind,+r.P36_peak,+r.end_s]);
});
console.log(JSON.stringify(summaryValues));
console.log('Selection',JSON.stringify(index.map(x=>[x.tab,x.shown,x.rows])));
for(const {s,end,last,name} of tabs){
 const values=cell(s,'B2:'+end+last).values.flat();
 assert(!values.some(v=>typeof v==='string'&&/^#(DIV\/0!|REF!|VALUE!|NAME\?|N\/A|NUM!|NULL!)/.test(v)),name);
}
if(preview){
 for(const {name,end} of tabs) {
  const range=name==='Decision'?'A1:G31':name==='File index'?'A1:F25':'A1:'+end+'8';
  const png=await workbook.render({sheetName:name,range,scale:name==='Decision'?0.9:0.55,format:'png'});
  console.log('PREVIEW '+name+' '+Buffer.from(await png.arrayBuffer()).toString('base64'));
 }
}else{
 writeFileSync(filename,(await SpreadsheetFile.exportXlsx(workbook)).data,{flag:'wx'});
 const print=tabs.flatMap(({name})=>[name==='Decision'?'--print-output':'--print-input',name]);
 function tool(file,args=[]){
  // On Windows the temporary file inherits its directory's ACL. The POSIX permission-copy API is absent.
  const runner='import runpy,sys,os\nif os.name=="nt" and not hasattr(os,"fchmod"):os.fchmod=lambda fd,mode:None\nsys.argv.pop(0)\nrunpy.run_path(sys.argv[0],run_name="__main__")';
  const out=execFileSync(py,['-B','-X','utf8','-c',runner,join(toolkit,file+'.py'),filename,...args],{encoding:'utf8',maxBuffer:1024*1024});
  console.log(out.trim().slice(0,600));
 }
 tool('set_default_font',['--middle','--font','Calibri',...print]);
 tool('check_formulas',['--direct-link','Decision!B23:G29']);
 tool('check_style',['--middle','--font','Calibri','--gutter-digit-px','7',...print,...tabs.flatMap(({name,end})=>['--title',name+'!B2:'+end+'2','--gutter',name+'!A'])]);
}

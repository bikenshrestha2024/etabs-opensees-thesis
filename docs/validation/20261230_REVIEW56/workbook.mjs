// Review 56. [REF docs/source/docs/validation/20261230_REVIEW56/workbook.mjs.md]
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
import {homedir} from 'node:os';
import assert from 'node:assert/strict';
const dir=resolve(process.argv[2]||'../outputs/Study56/Review');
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

const tab=(name,title,file,note,spec,wrap=false)=>table(name,title,file,note,
 spec.split('|').map(a=>{const [key,h,w,fmt]=a.split(':');return [key,h,+w,({r:ratio,d:dec,n:whole,t:sec})[fmt]];}),wrap);

const s=tab('Decision','56   /   M50 concrete and confinement    •    Hold the revised assignments','Decision56',
 'The project maps M50 to 40 MPa unconfined cylinder strength. The direct 50 MPa comparison is separate. No model or run changed.',
 'id:ID:7|member:Member:23|level:Storeys:12|option:Candidate in mm:40|check:What governs:46|status:Result:15',true);
get(s,'B7:G19').format.rowHeight=32;
read('Decision56').forEach((x,i)=>{get(s,'G'+(7+i)).format.fill=['EXCEEDS','HOLD'].includes(x.status)?'#FADBD4':x.status==='SCREEN'?'#E4EFF6':amber;});
banner(s,6,20,'SCREEN applies only to the listed calculation. The next sheets separate core stress, code limits, stored actions and assumed redistribution.');
const refs=[
 ['C1','S1 stress','MAX(Floors!E7:E31)','0.4 fck supplementary comparison','Gross compression',1.263858],
 ['R2','RC receiver','MAX(Floors!I7:I31)','Original geometry · zero residual','No brace compression retained',1.737394],
 ['W1','RC shear','MAX(Wall!C7:C43)','Recorded RC force · new net area','M2 at 8.365 seconds',1.9351726],
 ['W1','Composite end','MAX(Wall!G7:G43)','Adverse load plus gravity','Ideal compatible compression',.98123],
 ['H2','Steel link','MAX(Link!K7:K31)','Short segment · 500 mm','Selected force and geometry checks',.9489274],
 ['H2','Elastic','MAX(Transfer!K7:K56)','Projected wall forces · linear stress','Protected end transfer',1.1962],
 ['H2','Plastic','MAX(Transfer!K57:K106)','Projected wall forces · plastic block','Requires inelastic redistribution',.939035]];
header(s,22,['Ref','Ratio','Maximum','Location or assumption','Interpretation','Limit']);
refs.forEach(([id,k,f,l,m],i)=>{
 const a=23+i;
 get(s,'B'+a+':G'+a).values=[[id,k,null,l,m,1]];
 calc(s,'D'+a,f);num(s,'D'+a,'0.00000');
 get(s,'D'+a).format.fill=refs[i][5]>1?'#FADBD4':mint;
});
banner(s,6,31,'The two stress blocks represent the same resultants. The lower plastic estimate requires restraint and redistribution that remain unverified.');
tab('Core','Columns   /   Concrete04 peak, cutoff and common strain','ConfinedFrame56',
 'Cut = 1 means crushing precedes the calculated peak. Hoop stress 415 and 550 are alternative assumptions. All stresses in MPa.',
 'source:Basis:23|size_mm:Size:9:n|bars:Ø40 bars:9:n|pitch_mm:Tie pitch:11:n|hoop_MPa:Hoop:10:n|grade_MPa:Grade:10:n|fco_MPa:Unconfined:14:d|fcc_MPa:Math peak:13:d|eps_cc:Peak strain:14:r|eps_cu:Cutoff:14:r|cut_before_peak:Cut:7:n|core_002_MPa:Core at .002:14:d|cover_002_MPa:Cover at .002:14:d|net_002_kN:Net axial kN at .002:19:d');
tab('Wall cores','Wall boundary zones   /   Stress in confined and plain concrete at a common strain','ConfinedWallCards56',
 'Confined cores lie inside the rectangular hoops. Peak extrapolations lie well beyond the strains seen in the nine saved windows.',
 'storey:S:6:n|axis:Axis:7|length_mm:L:9:n|plate_mm:t:7:n|bar_mm:Ø:7:n|hoop_depth:Hoop depth:11:n|fco_MPa:Plain MPa:11:n|hoop_MPa:Hoop MPa:12:n|core_pct:Core %:11:d|fcc_MPa:Math peak:13:d|eps_cc:Peak strain:13:r|eps_cu:Energy limit:13:r|web_at_002:Plain .002:13:d|confined_at_002:Core .002:13:d|increment_kN:Gain kN:13:d');
tab('End stress','Wall end compression   /   Material comparisons at 0.002 strain','ConfinedWall56',
 'Overall and S2 rows overlap. The split credits only the confined core at this strain. Frozen RC retains the archived partition.',
 'scope:Scope:16|fco_MPa:Plain MPa:12:n|fyh_MPa:Hoop MPa:12:n|plain_ref:Unconfined:14:r|split_ref:Split:14:r|frozen_rc_split:Frozen RC:14:r|time_s:Time s:12:t|job:Interval:47|pier:Pier:28');
tab('Saved wall','Recorded M45 end panels   /   Nine revised building intervals','ConfinedWallSaved56',
 'The S2 material and peak axial strain relate to the critical 4 m pier. The strain envelope and the maximum shear have independent clocks.',
 'job:Interval:47|states:Steps:10:n|end_panels:Ends:9:n|web_cylinder:Plain MPa:11:n|core_min:Min MPa:11:d|core_max:Max MPa:11:d|core_peak_strain:Max strain:14:r|S2_vertical_strain:S2 strain:14:r|S2_fcc:S2 peak MPa:14:d|S2_eps_cc:S2 peak strain:14:r|S2_eps_cu:S2 limit:13:r');
tab('Beam cores','Main beam confinement   /   Candidate and archived M2 beam strains','ConfinedBeam56',
 'The 16 mm generic hoop allowance requires fibre coordinates to be checked when actual links differ. Check cutoff before using any peak.',
 'storey:S:6:n|beam:ID:9|cage:Cage:8|link_mm:Tie:8:n|pitch_mm:Pitch:9:n|fco_MPa:Plain MPa:11:d|fcc_MPa:Core MPa:12:d|eps_cc:Peak strain:14:r|eps_cu:Cutoff:13:r|fcc_if_tie415_MPa:415 MPa case:14:d|generic_minus_detail_edge_mm:Offset mm:12:d|M2_core_strain:M2 strain:14:r|M2_core_limit_use:M2 ratio:14:r');
tab('Base','Base sections   /   Concurrent saved actions at an outer strain of 0.002','ConfinedBase56',
 'Net deducts the concrete displaced by bars. Overlay is a material-model convention. No load factors or code approval implied.',
 'job:Interval:50|column:ID:9|basis:Basis:25|concrete:Section:11|fco_MPa:Plain MPa:10:n|hoop_MPa:Tie MPa:10:n|states:Steps:10:n|pmm_reference:Interaction:15:r|record_s:Time s:12:t|compression_kN:N kN:14:d|My_kNm:My kNm:14:d|Mz_kNm:Mz kNm:14:d');
tab('Wall','Portal walls   /   600 mm gross with continuous central plate','WallPortal56',
 'Rows include the same actions grouped by system, direction, interval and storey. Do not sum them. Transfers and weight are in kN.',
 'selection:Group:48|frozen_RC:Saved RC shear:14:r|base_rc_NM:Saved RC N–M:14:r|base_rc_end:RC end:12:r|load_NM:Composite N–M:15:r|load_end:Composite end:15:r|base_required_transfer:Min. shift:15:d|base_V_shift:Shift to 98%:15:d|load_V_shift:Adverse shift:15:d|load_transfer:Plate after:14:r|load_rc_after_NM:RC N–M after:15:r|load_plate_after_end:Steel end after:14:r|shear_s:Shear time s:13:t|shear_pier:Critical pier:28');
tab('Mesh','Portal walls   /   One vertical and horizontal mesh per face, two curtains in total','WallPortalCages56',
 'Fe550 throughout. Diameters and pitches in mm. End bars replace web bars locally. The 2 m piers need a separate aspect-ratio justification.',
 'storey:S:6:n|axis:Axis:8|length_mm:Length:10:n|plate_mm:Plate:9:n|leaf_mm:One leaf:10:d|vertical_mm:V bar:8:n|vertical_pitch:V pitch:10:d|horizontal_mm:H bar:8:n|horizontal_pitch:H pitch:10:d|Av2_mm2_m:2V mm²/m:14:d|Ah2_mm2_m:2H mm²/m:14:d|bars_each_end:Each end:12:n|tie_mm:Tie:8:n|tie_pitch:Tie pitch:10:n|cover_mm:Cover:9:n|min_clear_mm:Min gap:10:d|ash_use:Hoop ratio:13:r|L_t:L / t:10:d');
tab('Diameters','Independent wall option   /   Diameter fit up to Ø40','WallDiameters56',
 'This is the lighter plate comparison. Mesh diameters on the steel link option are on Mesh.',
 'storey:S:7:n|length_mm:Length:10:n|plate_mm:Plate:10:n|dia_mm:Bar:8:n|max_leaf_mm:Leaf limit:13:d|web_pitch:Pitch:11:d|end_clear:Clear:11:d|net_pct:End net %:12:d|constraints:Constraints:66');
tab('History','M2 Loma Prieta XY   /   Storey 2, X12 four-metre pier at z = 4 m','M2Shear56',
 'Forces in kN. Saved totals include residual elements. The last three columns apply an assumed transfer at each step to leave 2% reserve.',
 'record_s:Time s:12:t|Vcut:Section:15:d|Vrc:Saved RC:15:d|Vplate:Saved plate:15:d|Vother:Other:12:d|cap_kN:RC limit:13:d|min_move:Min. shift:14:d|Vrc98:RC at 98%:14:d|Vplate98:Steel at 98%:15:d|Vplate_adverse:Steel adverse:15:d');
tab('Link','Short I-section shear link   /   400 × 80 flanges and 1,800 mm end panel','Link56',
 'Recorded hinge forces are capped by the previous model. The protected mechanism is a sensitivity. No cyclic qualification or bypass credit.',
 'storey:S:7:n|web_mm:Web h:9:n|tw_mm:Web t:9:n|link_mm:Gap:9:n|jamb_mm:Wall plate:11:n|V_kN:Shear kN:13:d|Vp_kN:Vp kN:13:d|Vprotect_kN:Protected kN:15:d|shear:Shear ratio:14:r|link_ref:Max ratio:14:r|web_elastic_ref:Web onset:14:r|web_ratio:Web class:14:r|stiff_max_mm:Stiff. max:12:d');
tab('Transfer','Projected wall actions   /   Capacity required in the 1,920 mm end zone','ProjectedTransfer56',
 'The plastic solution assumes yielding across the wall plate. Ratios over one indicate insufficient section in that stress field.',
 'law:Background:15|basis:Link action:15|storey:S:7:n|t_mm:Actual t:10:n|panel_mm:Panel t:13:d|lower:Below:12:r|upper:Above:12:r|panel:Panel:12:r|arm:Arm:12:r|control:Max ratio:13:r|equivalent_strength_MPa:Equivalent MPa:16:d');
tab('Diagonal','Diagonal RC   /   Anchorage inside the first 1,920 mm','DiagonalLevels56',
 'Two concrete leaves with an intact wall plate. A low ratio does not establish a clear cage route.',
 'storey:S:7:n|depth_mm:Depth:9:n|arrangement:Layout:14|columns:Cols:8:n|pitch_basis:Confinement:21|each_slope_total:Bars:9:n|db_mm:Bar:8:n|box_ratio:Envelope:14:r|seat_projection_mm:Anchor:12:d|crossing_width_mm:Crossing:12:d|span_margin_mm:Margin:12:d|status:Review:54');
tab('Floors','Columns and main beams   /   Original transition above S12','FrameFloors56',
 'Gross 0.4 fck is supplementary. See Transition for 1,400 mm through S13. The beam comparison with 0% residual governs the receivers.',
 'storey:S:7:n|size_mm:Size:10:n|bars:Ø40 bars:10:n|ref040:Gross ref:14:r|pmm:Nominal:14:r|pmm_002_plus:Low strain +5%:15:r|beam:Beam:14:r|receiver0:0% residual:14:r|receiver30:30% residual:14:r|compression_kN:Max N kN:15:d|excess_kN:Excess kN:15:d|job:Interval:49');
tab('Transition','Storey 13   /   1,400 square M50 with eight legs per direction','FrameTransition56',
 'One entry per column. Clear storey height governs this comparison.',
 'storey:S:8:n|column:ID:10|size_mm:Size:10:n|bars:Ø40:9:n|link_mm:Tie Ø:10:n|pitch_mm:Pitch:10:n|V_clear_kN:Shear kN:15:d|T_kNm:T kNm:14:d|vt75:At 75:14:r|vt60:At 60:14:r|ash_use:Hoops:13:r');
tab('Main beams','M45 main beam candidates   /   Fe550 throughout','FrameBeams56',
 'Four Ø16 side bars per face. Zero residual results use the original S13 column width. See FrameTransitionBeams56 for the wider support.',
 'beam:ID:10|storey:S:6:n|receiver:Receiver 1:12:n|width_mm:b:9:n|depth_mm:h:9:n|bar_mm:Ø:8:n|bars_per_face:Bars / face:12:n|layers:Layers:10:n|link_mm:Link:8:n|legs:Legs:8:n|pitch_mm:Pitch:9:n|peak:Screen:14:r|zero_peak:Zero residual:14:r');
tab('Envelopes','Column stress and strain   /   1,400 mm square with Ø16 at 75','Envelopes56',
 'Material laws only. Compression positive. Units MPa. A drop to zero marks the assumed cutoff.',
 'eps:Strain:20:r|cover40:Cover 40:22:d|core40:Core 40:22:d|cover50:Cover 50:22:d|core50:Core 50:22:d');
tab('Sources','Evidence   /   Codes, material models and supporting research','Sources56',
 'External links identify the source. Research comparisons require separate applicability checks.',
 'reference:Source:27|section:Section:34|role:Use:46|url:Reference:78',true);
const fig=create('Profiles','Material envelopes, recorded shear and transfer assumptions',[24,24,24,24,24,24],73);
for(const [file,start,name] of [['cores',4,'Column compression   /   Calculated envelope only. The vertical line marks the common outer strain comparison.'],['shear',26,'M2 signed shear   /   The curves are archived. The dashed reference is for the revised net concrete area.'],['transfer',48,'Jamb transfer   /   Both fields assume the revised steel force share. The plastic block requires redistribution.']]){
 banner(fig,6,start,name);
 fig.images.add({dataUrl:'data:image/png;base64,'+readFileSync(join(dir,'art',file+'.png')).toString('base64'),
   anchor:{from:{row:start+1,col:1},extent:{widthPx:930,heightPx:363}}});
}
book.recalculate();
const vals=get(s,'D23:D29').values.flat(); console.log(vals);
refs.forEach((row,j)=>assert.ok(Number.isFinite(vals[j])&&Math.abs(vals[j]-row[5])<.00001));
await (await SpreadsheetFile.exportXlsx(book)).save(join(dir,'Depth650_Review_56.xlsx'));
const png=await book.render({sheetName:'Decision',range:'A1:G31',scale:0.8,format:'png'});
writeFileSync(join(dir,'Decision.png'),new Uint8Array(await png.arrayBuffer()));

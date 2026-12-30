// Review 53. [REF docs/source/docs/validation/20261230_REVIEW53/workbook.mjs.md]
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
import {homedir} from 'node:os';
import assert from 'node:assert/strict';
const dir=resolve(process.argv[2]||'../outputs/Study53/Review');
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

const s=create('Decision','Review 53      |      Outrigger members under the 1,400 mm and Ø40 limits',[10,22,14,35,44,34],30);
banner(s,6,3,'Saved actions only     /     No new building runs     /     Amber marks unresolved comparisons. All dimensions in mm.');
header(s,5,['ID','Member','Storey','Section or setting','Comparison','Decision']);
const data=read('Decision53');
assert.equal(data.length,14);
const body=get(s,'B6:G19');body.values=data.map(r=>[r.id,r.member,r.level,r.option,r.check,r.status]);
body.format.wrapText=true;body.format.rowHeight=31;
data.forEach((r,i)=>{if(i%2)get(s,'B'+(i+6)+':G'+(i+6)).format.fill='#EFF4F8';
 if(r.status.startsWith('Open'))get(s,'G'+(i+6)).format.fill=amber;});
banner(s,6,21,'Worst values from the detailed tabs     /     Ratios above one are flagged. These quantities use different denominators.');
header(s,22,['','Quantity','Maximum','Basis','Meaning','Source']);
const specs=[
 ['C1','Base PMM','MAX(Base!E7:E15)','1,400 square, 56Ø40','Concurrent support states','Base'],
 ['B1','Compression','MAX(Tubes!G7:G33)','All 27 section choices','Includes rejected tubes','Tubes'],
 ['R1','Receiver use','MAX(Residual!G7:G10)','Four groups, zero residual','All four still exceed unity','Residual'],
 ['H1','Turn / plateau','MAX(Headers!H7:H65)','59 building histories','Includes two EA1 sensitivities','Headers'],
 ['H1','Sampled NVM','MAX(Headers!I7:I65)','59 building histories','Includes two EA1 sensitivities','Headers']];
specs.forEach(([id,q,f,b,m,k],i)=>{let n=23+i;get(s,'B'+n+':G'+n).values=[[id,q,null,b,m,k]];calc(s,'D'+n,f);num(s,'D'+n,ratio)});
banner(s,6,29,'The file Exchange53.csv links the existing Studio and IFC geometry. A receiver comparison does not validate its joints or the horizontal load path.');
s.freezePanes.freezeRows(5);
const label=(k,title,w=18)=>[k,title,w], v=(k,title,w=15,fmt=ratio)=>[k,title,w,fmt], level=v('storey','Storey',10,whole);
const options=[label('option','Cage',26),v('size_mm','Square mm',13,whole)];
const bases=read('ColumnBounds53').filter(r=>r.option==='1400-56Ø40');assert.equal(bases.length,9);
const base=create('Base','S1     /     1,400 mm square     /     56Ø40',[50,14,14,15,15,14,15,16],16);
banner(base,8,3,'I is the base. The simultaneous support forces remove the independent peak penalty. J retains the conservative bound.');
header(base,6,['Job','Columns','I states','I PMM','I member','J samples','J PMM bound','J member']);
get(base,'B7:I15').values=bases.map(r=>[r.job,+r.columns,+r.i_all_states,+r.i_max,r.i_column,+r.j_samples,+r.j_bound,r.j_column]);
num(base,'E7:E15',ratio);num(base,'H7:H15',ratio);
table('Columns','Columns by floor     /     Nine matched input and result pairs','ColumnFloor53','Independent extreme bound before resolving concurrent S1 support forces. See Base and ColumnBounds53.csv.',
 [level,...options,v('sample_max','Sampled PMM'),v('upper_bound','Initial bound'),v('axial_ref','Gross M45'),v('steel_only_use','Ties only'),v('beam_margin_mm','Depth margin mm',16,whole),label('column','Column',12),label('job','Sample source',50)]);
table('Ties','Confinement and shear     /     Existing vs Ø40 options','ColumnTies53','Ø16 options at 75 mm. Steel shear resistance is capped. Verify actual leg support and joint congestion.',
 [...options,v('steel_pct','Steel %',13,sec),v('link_mm','Tie mm',11,whole),v('pitch_mm','Pitch mm',13,whole),v('legs','Legs',9,whole),v('ash_use','Area ratio'),v('clear_mm','Clear mm',14,dec),v('steel_only_kN','Steel cap kN',16,dec)]);
const tube=[v('diameter_mm','Tube OD mm',14,dec),v('wall_mm','Wall mm',12,dec)];
table('Tubes','Tube diameter     /     Common envelope of 41 braced intervals','BraceOptions53','Diameter and thickness vary. The force envelope stays unchanged. Screening only.',
 [...tube,v('D_t','D/t'),v('D_t_limit','D/t comparison'),v('tension_ref','T ratio'),v('compression_ref','C ratio'),v('KLr','KL/r'),v('apex30_kN','30% down kN',15,dec),v('apex0_kN','0% down kN',15,dec),label('reference_and_geometry_within','Within filters',14),label('project30','30% option',34),label('project0','0% option',21)]);
table('Residual','Receiver sensitivity     /     Six-leg Ø16 at 75 mm','ReceiverResidual53','Required residual is the crossing of the shear and torsion comparison. No residual strength is guaranteed.',
 [...tube,v('column_mm','Column mm',13,whole),v('width_mm','Beam width mm',14,whole),v('peak30','At 30%'),v('peak0','At 0%'),v('threshold_pct','At unity %',14,sec),v('threshold_kN','Unity kN',14,dec),level,label('beam','Member',12),label('zone','Zone',14)]);
table('Pins','End releases     /     First half of each bowed fibre brace','PinEnds53','Peak components in kNm. Local J corresponds to the middle. The physical upper end was not independently recorded.',
 [label('variant','Model'),label('layout','Layout',10),label('event','Motion'),label('axis','Dir',9),v('legs','Legs',9,whole),v('foot_max_kNm','Foot I'),v('middle_max_kNm','Midpoint J'),v('section_max_kNm','Section 3'),label('middle_source','Midpoint ID')]);

table('Headers','Coupling beams     /     48 P36, nine revised windows and two EA1 sensitivities','CouplingWindows','Original plateau and force checks. Trial geometry ratios use the same sampled demands. The two EA1 runs are separate sensitivities.',
 [label('variant','Series'),label('layout','Layout',10),label('event','Motion',17),label('axis','Dir',9),v('design_ratio','Shear'),v('turn_rad','Turn rad'),v('turn_ratio','Turn / plateau'),v('sampled_NVM','Sampled NVM'),label('sampled_NVM_id','NVM ID',10),v('same_depth_fixed','1500 option'),v('deeper_fixed','Deeper option'),label('job','Job',49)]);
table('Detail','Diagonal packets     /     600 mm wall and local widening comparisons','CouplingPitch','Each count is per diagonal. The gross IS ratio is a lower bound. A projected fit carries no approval.',
 [label('study','Option',32),label('levels','Storeys',13),v('width_mm','Width mm',12,whole),v('depth_mm','Depth mm',12,whole),v('count','Bars',9,whole),v('diameter_mm','Bar mm',10,whole),v('degrees','Angle °',10,dec),v('tie_mm','Tie mm',9,whole),v('pitch_mm','Pitch mm',11,whole),v('pitch_max_mm','Max mm',12,dec),v('Ash_ratio','Hoop use'),v('recorded_NVM','Sampled'),v('IS_gross_min','Gross IS'),label('geometry','Fit',25)]);
const baseline=resolve('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_52');
const current=create('Baseline','Trial 1     /     Baseline sizes by storey from Review 52',[11,59,16,16,16,17,15,18],31);
banner(current,8,3,'Elastic beam use across M0–M6. Installed and option plate interaction use nine recorded intervals with fixed actions.');
header(current,6,['Storey','Installed beam sizes and counts','Beam use','Installed plate mm','Plate ref.','Option mm','Option ref.','Stress case']);
const prior=file=>JSON.parse(execFileSync(join(deps,'python/python.exe'),['-B','-X','utf8','-c',script,join(baseline,file+'.csv')],{encoding:'utf8'}));
const walls=prior('WallLevels52'), beams=prior('BeamLevels');
assert.equal(walls.length,25);assert.equal(beams.length,25);
const floor=get(current,'B7:I31');floor.format.wrapText=true;floor.format.rowHeight=35;
floor.values=beams.map((b,i)=>{const w=walls[i];assert.equal(+b.storey,i+1);assert.equal(+w.storey,i+1);
 return [i+1,b.sizes,+b.use,+w.installed_mm,+w.ref,+w.grid_mm,+w.grid_ref,+w.grid_stress]});
for(const column of ['D','F','H','I'])num(current,column+'7:'+column+'31',ratio);
current.freezePanes.freezeRows(6);
table('Sources','Methods and limits     /     Literature and standards','Sources53','Source links and scope. For the official project basis see the repository governing code matrix.',
 [label('reference','Source',30),label('section','Section',33),label('use','Role',56),label('link','URL',77)],true);
book.recalculate();
const results=get(s,'D23:D27').values.flat();
for(const [i,x] of [0.835806,1.252842,1.375944,0.420899,1.531106].entries())assert.ok(Math.abs(results[i]-x)<1e-6,JSON.stringify(results));
await (await SpreadsheetFile.exportXlsx(book)).save(join(dir,'Depth650_Review_53.xlsx'));
const png=await book.render({sheetName:'Decision',range:'A1:G29',scale:0.9,format:'png'});
(await import('node:fs')).writeFileSync(join(dir,'Decision.png'),new Uint8Array(await png.arrayBuffer()));
console.log(results);

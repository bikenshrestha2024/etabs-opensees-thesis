// Common damper sizing and source tables. Run with the project Node runtime.
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
import {homedir} from 'node:os';
import assert from 'node:assert/strict';
const dir=resolve(process.argv[2]||'../outputs/Study51');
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
const summary=create('Decision','Damper sizing   /   M2, M4 and M6     •     Review 51',[23,16,15,15,15,16,17],31);
banner(summary,7,3,'Research model     /     Retain Cd 5,200 and α 0.4 at both levels. Building verification remains open.');
header(summary,5,['Per device','Force limit kN','± travel mm','Cd','α','K kN/m','Layout']);
get(summary,'B6:H6').values=[['Model settings',3000,125,5200,0.4,362478.46104403114,'All']];
num(summary,'G6',dec);get(summary,'C6:D6').format.font=bold('#0052B4');
banner(summary,7,8,'Trial 1   /   96 elastic modes with nonlinear devices   •   Full records with half-step checks',true);
header(summary,9,['Location','Checked kN','Force use','Checked mm','Travel use','Work kJ / leg','Force driver']);
const envelope=table('Envelope','Device checks   /   Separate evidence by study','DamperEnvelope',
'Building intervals include spring travel. Full records use piston stroke. Older geometry is shown separately.',
[['source','Study',23],['layout','Case',10],['level','Storey',10],['force_check_kN','Check kN',15,dec],['travel_check_mm','Check ±mm',16,dec],
['force_ratio','Force use',12,pct],['travel_ratio','Travel use',14,pct],['force_event','Force driver',21],['work_kJ','Work kJ',14,dec],
['travel_basis','Travel basis',15],['upper120_kN','1.20 test kN',19,dec],['upper120_status','1.20 test',14],['scope','Model type',29]]);
const inputs=read('DamperEnvelope');
for(let i=0;i<4;i++){
 const j=i+7,a=i+10,r=inputs[i];assert.equal(r.source,'T1 full');
 put(summary,'B'+a,r.layout+'   /   S'+r.level);
 for(const [k,v]of Object.entries({C:'Envelope!E'+j,D:'C'+a+'/$C$6',E:'Envelope!F'+j,F:'E'+a+'/$D$6',G:'Envelope!J'+j,H:'Envelope!I'+j}))calc(summary,k+a,v);
}
for(const c of ['C','E','G'])num(summary,c+'10:'+c+'13',dec);
for(const c of ['D','F'])num(summary,c+'10:'+c+'13',pct);
banner(summary,7,15,'Building intervals    /    M2 Loma Prieta XY is the only completed damped common Trial 1 interval here.',true);
header(summary,16,['Case','Force kN','Force use','Travel mm','Travel use','Plate N–M–V','Col. 193 PMM']);
put(summary,'B17','M2   /   S13');
const checks=read('Checks51');
for(const [k,v]of Object.entries({C:'Envelope!E14',D:'C17/$C$6',E:'Envelope!F14',F:'E17/$D$6',G:'Checks!G'+(7+checks.findIndex(r=>r.check==='Concurrent N, M and V')),H:'Checks!G'+(7+checks.findIndex(r=>r.check==='Sampled axial and biaxial bending'))}))calc(summary,k+'17',v);
for(const c of ['C','E'])num(summary,c+'17',dec);
for(const c of ['D','F'])num(summary,c+'17',pct);
num(summary,'G17:H17',ratio);get(summary,'G17:H17').format.fill=amber;
banner(summary,7,19,'Kocaeli YX    /    Separate 2.125–7.625 s tests for M2, M4 and M6. Live results are excluded.');
banner(summary,7,20,'Northridge XY governs piston travel, Gorkha XY governs work and Kobe XY governs M6 cap force.');
banner(summary,7,21,'Earlier P36 building intervals reach 2,684.40 kN and 48.89 mm. See Envelope for individual cases.');
banner(summary,7,23,'Read the results',true);
banner(summary,7,24,'Reviews and Flags cover eight intervals. Review means the checks were evaluated. Open items remain.');
banner(summary,7,25,'Members and Checks separate elastic calculations, nonlinear screens, comparisons and missing channels.');
banner(summary,7,26,'Sections lists assigned cages by storey. Full member IDs are in Sections.csv. Counts use the unit shown.');
banner(summary,7,27,'Only Decision ratios respond to the blue limits. Other sheets preserve the original project limits.');
banner(summary,7,28,'Earlier M2 at 1.20 × Cd reaches 3,065.51 kN at fixed speed. This sensitivity uses a different structure.');
get(summary,'B28:H28').format.fill=amber;
table('Checks','Member limits and comparisons','Checks51','Read the role and scope before comparing ratios. A blank means no ratio was available.',
[['layout','Case',9],['family','Member',20],['source','Source',16],['role','Role',18],['check','Check',40],['ratio','Ratio',15,ratio],['count','Count',11,whole],['above','Above',10,whole],['where','Location',27],['case','Combination',29],['scope','Scope',55]],true);
table('Members','Installed members   /   Common Trial 1','Schedule','The column titled Reference is independent of the formal screens.',
[['layout','Case',9],['family','Family',19],['assignment','Section or device',38],['count','Count',10,whole],['unit','Unit',14],['elastic_max','Elastic',13,ratio],['screen_max','Building screen',15,ratio],['reference_max','Reference',14,ratio],['reference_check','Comparison',32],['scope','Scope',45],['gaps','Coverage',43]],true);
table('Reviews','All verified intervals before the critical tests','Reviews','Kocaeli gap counts were unpublished. Its sampled column ratio is separate from the comparison count.',
[['trial','Trial',20],['motion','Motion',22],['receipt','Receipt',14],['screens','Screens',11,whole],['over','Over',9,whole],['references_above','Refs over 1',13,whole],['gaps','Gaps',9],['plate_NMV','Plate ref.',13,ratio],['sampled_PMM','PMM ref.',13,ratio]]);
table('Flags','Open comparisons and gaps','Flags','Separate indicates Kocaeli PMM outside the historical comparison counts.',
[['trial','Trial',18],['motion','Motion',20],['family','Family',18],['check','Check',37],['status','Status',15],['ratio','Ratio',15,ratio],['location','Location',37],['basis','Basis',63]],true);
table('Coefficients','Sensitivity to a common coefficient','Coefficients','Original time step. The two M6 levels share one building drift. Worst includes device factors 0.85 to 1.15.',
[['Cd','Cd',11,whole],['layout','Case',10],['level','Storey',10],['force_check_kN','Force kN',16,dec],['travel_check_mm','Travel mm',15,dec],['work_kJ','Work kJ',14,dec],['nominal_pct','Nominal drift %',15,sec],['worst_pct','Max drift %',15,sec],['motion','Driver',17],['factor','Factor',11,dec]]);
table('Peaks','Individual leg peaks   /   Independent maxima','DamperEnvelope','Blank cells indicate unavailable observations. Terminal measurements include elastic movement.',
[['source','Model',23],['layout','Case',9],['level','Floor',10],['force_kN','Force kN',13,dec],['force_event','Motion',20],['speed_m_s','Piston m/s',15,ratio],['speed_event','Motion',20],['stroke_mm','Piston mm',14,dec],['stroke_event','Motion',20],['work_kJ','Work kJ',13,dec],['work_event','Motion',20],['terminal_mm','End mm',13,dec],['terminal_event','Motion',20],['terminal_m_s','End m/s',12,ratio],['terminal_speed_event','Motion',20]]);
table('Sections','Member assignments by storey','Sections','One row per size and cage group. Member identities are in the companion CSV.',
[['layout','Layout',10],['family','Family',19],['storey','Storey',11],['size_mm','Size mm',31],['cage','Cage group',22],['steel','Steel',46],['links','Links',46],['count','Count',10,whole]]);
table('Interfaces','Model exchange checks','Interfaces','The Studio and IFC checks cover file identity and model assignments. No design approval follows.',
[['layout','Layout',10],['braces','CHS',10,whole],['devices','FVD',10,whole],['physical_supports','Supports',13,whole],['mesh_restraints','Mesh',12,whole],['model_sha256','Model SHA-256',76],['ifc_sha256','IFC SHA-256',76]]);
table('Sources','Damper data sources','DamperSources','Source files are relative to the repository. See the companion evidence manifest for additional tables.',
[['file','Path',95],['rows','Rows',12,whole],['authority','Verification',27],['sha256','SHA-256',77]],true);
book.recalculate();
for(const [cell,value]of [['C10',2643.651658],['C17',2322.73355],['H17',1.02997449],['G17',1.3434246]])assert.ok(Math.abs(get(summary,cell).values[0][0]-value)<1e-5,cell);
await (await SpreadsheetFile.exportXlsx(book)).save(join(dir,'Depth650_Review_51.xlsx'));
const png=await book.render({sheetName:'Decision',range:'A1:H29',scale:1,format:'png'});
(await import('node:fs')).writeFileSync(join(dir,'Decision.png'),new Uint8Array(await png.arrayBuffer()));

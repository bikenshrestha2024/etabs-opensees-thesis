// Fixed-action comparisons and source tables. Run with the project Node runtime.
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
import {homedir} from 'node:os';
import assert from 'node:assert/strict';
const dir=resolve(process.argv[2]||'../outputs/T1_INTERACTION');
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
const dec='#,##0.00',ratio='0.000000',sec='0.0000',whole='0',pct='0.00%';
const closed=read('ClosedRuns'), options=read('WallOptions'), ends=read('CommonEnds');
const t=create('Decision','Trial 1    /    Plate and column interaction at saved forces',[28,17,17,17,17,20,20],32);
banner(t,7,3,'OFFLINE REVIEW     •     The building queue is held. Neither option has been applied to the model.');
banner(t,7,5,'01     STEEL PLATE    /    600 mm gross wall, fixed axial force, moment and shear');
header(t,6,['Plate S1 / S2 / S6 mm','M2 at 345 MPa','Max 345 MPa','Max 335 MPa','335 MPa +5%','Added kN','Smallest skin mm']);
const ranges=(indices,column,sheet)=>'MAX('+indices.map(i=>sheet+'!'+column+(7+i)).join(',')+')';
const match=(a,f)=>a.map((r,i)=>f(r)?i:-1).filter(i=>i>=0);
for(const [i,x] of [...new Set(options.map(p=>p.option))].entries()){
 const ids=match(options,p=>p.option===x), n=i+7, j=ids.find(k=>options[k].layout==='M2');
 assert.equal(ids.length,4);
 for(const [k,c] of ['C','D','E','F','G','H'].entries())calc(t,c+n,k===0?'Plates!I'+(7+j):
 k<=3?ranges(ids,'IJK'[k-1],'Plates'):'Plates!'+(k===4?'H':'L')+(7+j));
 const p=options[j];
 put(t,'B'+n,[p.S1_mm,p.S2_mm,p.S6_mm].join(' / '));
}
num(t,'C7:F12',ratio);num(t,'G7:H12',dec);
banner(t,7,13,'The other plates stay at 55 mm on S3–5 and 36 mm on S7–25. Maxima cover the four common Loma Prieta XY intervals.');
banner(t,7,15,'02     STOREY 25 COLUMNS    /    1,300 mm square, both ends, 36 mm bars');
header(t,16,['Column and bar count','M2 sample','M2 bound','Max sample','Max bound','Area mm²','Steel fraction']);
for(const [i,key] of ['193 20','193 24','193 28','199 20','199 24','199 28'].entries()){
 const [id,bars]=key.split(' '), ids=match(ends,x=>x.column===id&&x.bars===bars), n=i+17;
 assert.equal(ids.length,8);
 put(t,'B'+n,id+'    /    '+bars+'Ø36');
 for(const [k,c] of ['C','D','E','F'].entries())calc(t,c+n,ranges(k<2?ids.filter(i=>ends[i].layout==='M2'):ids,'GHGH'[k],'Columns'));
 calc(t,'G'+n,'Columns!F'+(7+ids[0]));calc(t,'H'+n,'G'+n+'/($C$24*$D$24)');
}
header(t,23,['Geometry source','Width mm','Depth mm','Grade MPa','Bar fy MPa','Storey','Pitch mm']);
get(t,'B24:H24').values=[['T1 column cards',1300,1300,45,550,25,75]];
num(t,'C17:F22',ratio);num(t,'G17:G22',whole);num(t,'H17:H22',pct);
banner(t,7,26,'03     NEXT MATCHED TEST    /    Subject to release of the queue');
banner(t,7,27,'Trial option    •    S1 75 mm, S2 65 mm, S6 40 mm. Use the existing 28Ø36 cage on columns 193 and 199 at S25.');
banner(t,7,28,'M2 has one completed common building window. M4 and M6 have only elastic and isolated device evidence.');
banner(t,7,29,'A bound above one is inconclusive. Independent moment maxima need not occur at the same step.');
banner(t,7,30,'The 335 MPa and +5% columns test sensitivity. The installed model uses 345 MPa. All changed sections need new response.');
for(const n of [12,19,22])get(t,'B'+n+':H'+n).format.fill='#CDECE1';
t.freezePanes.freezeRows(6);
const sd=[['layout','Layout',11],['variant','Series',14],['event','XY motion',18],['states','States',10,whole],['samples','Samples',11,whole],['screens','Screens',11,whole],['over','Over',9,whole],['references_above','Refs >1',10,whole],['gaps','Gaps',9,whole],['largest_screen','Top screen',14,ratio],['plate','Plate ref.',14,ratio],['pmm','Column ref.',15,ratio]];
table('Intervals','Completed intervals    /    Checks at publication','ClosedRuns',
'Common M0–M3 use the same bars. M5 Gorkha variants are separate. A reference above one prompts review.',sd);
table('Plates','Plate schedules    /    M0 to M3 at fixed forces','WallOptions',
'The three ratios use 345 MPa, 335 MPa and 335 MPa with all forces multiplied by 1.05.',
[['layout','Layout',10],['option','Option',18],['S1_mm','S1 mm',10,whole],['S2_mm','S2 mm',10,whole],['S6_mm','S6 mm',10,whole],
['extra_steel_m3','Added m³',12,dec],['net_added_kN','Net kN',12,dec],['ref_345','345',13,ratio],['ref_335','335',13,ratio],['ref_335_plus5pct','335 +5%',13,ratio],['min_skin_mm','Skin mm',12,dec],['storey_345','Peak S',11,whole],['record_s_345','Time s',11,sec]]);
table('Columns','Column alternatives    /    S25 at saved actions','CommonEnds',
'Bounds use the two moment envelopes at every axial state. The sample columns use simultaneous components.',
[['layout','Layout',10],['column','Column',11],['end','End',8],['bars','Bars',8,whole],['area_mm2','Area mm²',13,whole],['sample_max','Max sample',14,ratio],['upper_bound','Upper bound',14,ratio],['record_s','Record s',13,sec],['compression_kN','N kN',14,dec],['My_kNm','My kNm',14,dec],['Mz_kNm','Mz kNm',14,dec],['above','Over',9,whole]]);
table('Coverage','M2, M4 and M6    /    Installed members','Coverage',
'Blank ratios lack separate evidence. Only M2 has a completed common nonlinear interval among these three layouts.',
[['layout','Layout',10],['family','Family',19],['assignment','Assignment',36],['elastic_count','Elastic rows',12,whole],['elastic_max','Elastic peak',13,ratio],['screen_max','NL screen',13,ratio],['reference_max','NL ref.',13,ratio],['scope','Evidence',50],['gaps','Gaps',42]],true);
const audit=table('Checks','Completed intervals    /    Governing member checks','ClosedChecks',
'OVER indicates a numerical screen exceedance. REVIEW flags a comparison. GAP indicates missing evidence. NA means absent.',
[['job','Run',44],['family','Member',18],['check','Check',35],['status','Result',14],['role','Role',16],['ratio','Ratio',14,ratio],['storey','Storey',9,whole],['object','Location',27],['record_s','Time s',10,sec],['coverage','Coverage',43]],true);
for (const [i,r] of read('ClosedChecks').entries()){
 if(['GAP','REVIEW','OVER'].includes(r.status))get(audit,'E'+(7+i)).format.fill=r.status==='OVER'?'#FFCFC8':amber;
}
table('Storeys','Thickness comparison    /    All fixed cut actions','WallLevels',
'Required thickness is specific to the archived actions. The 5% sensitivity uses 335 MPa.',
[['layout','Layout',11],['storey','Storey',11,whole],['T1_mm','T1 mm',11,whole],['min_345_mm','Min 345 mm',15,dec],['min_335_mm','Min 335 mm',15,dec],['min_335_plus5pct_mm','Min +5% mm',15,dec],['T1_ref_345','T1 ratio',14,ratio],['75-60_ref_345','75/60',14,ratio],['75-65-S6x40_ref_345','75/65/40',14,ratio]]);
table('Actions','Peak plate interactions    /    Signed actions at one time','WallEvidence',
'The four shear channels describe one concurrent cut. A negative value follows the recorder sign convention.',
[['layout','Layout',10],['pier','Pier',26],['record_s','Time s',11,sec],['peak_ref','Ratio',14,ratio],['plate_N_kN','N steel kN',16,dec],['plate_M_kNm','M steel kNm',17,dec],['plate_V_kN','V steel kN',15,dec],['RC_V_kN','V RC kN',13,dec],['link_V_kN','V link kN',12,dec],['total_V_kN','V total kN',15,dec]]);
book.recalculate();
for(const [address,expected] of [['C7',1.343425],['C12',0.844139],['F12',0.993888],['C17',1.029974],['C19',0.765114],['F22',0.876872]]){
 assert.ok(Math.abs(get(t,address).values[0][0]-expected)<1e-6,address);
}
await (await SpreadsheetFile.exportXlsx(book)).save(join(dir,'T1_INTERACTION.xlsx'));
const png=await book.render({sheetName:'Decision',range:'A1:H30',scale:1,format:'png'});
(await import('node:fs')).writeFileSync(join(dir,'Decision.png'),new Uint8Array(await png.arrayBuffer()));

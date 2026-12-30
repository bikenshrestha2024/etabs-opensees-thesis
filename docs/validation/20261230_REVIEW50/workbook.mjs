// M5 Gorkha XY paired diagnostic and source tables. Run with the project Node runtime.
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
import {homedir} from 'node:os';
import assert from 'node:assert/strict';
const dir=resolve(process.argv[2]||'../outputs/Study50');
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
 s.freezePanes.freezeRows(6);s.freezePanes.freezeColumns(3);return s;
}
const dec='#,##0.00',ratio='0.000000',sec='0.0000',whole='0',pct='0.00%';
const runs=read('Building'), rows=read('PairChecks'), pmm=read('ColumnSummary'), pairs=read('BracePairs');
assert.equal(rows.length,38);
const summary=create('Decision','Review 50    /    M5 Gorkha XY     •     41.785 to 49.285 s',[32,17,17,17,17,33],32);
banner(summary,6,3,'HOLD     •     Each model clears 18 screens. Eleven references exceed one, including sampled column interaction.');
banner(summary,6,4,'Both models use 55 mm plates at levels 1–5 and 36 mm above. Original T1 changes 56 receivers and 110 pier cages.');
header(summary,6,['Building response','L5R40','Original T1','T1 less L5','Change','Measure']);
const show=(i,key,a,b,format,meaning)=>{
 put(summary,'B'+i,key);
 [a,b].forEach((z,j)=>{
  const addr=(j?'D':'C')+i;
  if(typeof z==='string'&&z.startsWith('='))calc(summary,addr,z.slice(1));
  else put(summary,addr,Number(z));
 });
 calc(summary,'E'+i,'D'+i+'-C'+i);
 calc(summary,'F'+i,'D'+i+'/C'+i+'-1');
 num(summary,'C'+i+':E'+i,format);num(summary,'F'+i,pct);
 put(summary,'G'+i,meaning);
 if(i%2===1)get(summary,'B'+i+':G'+i).format.fill='#F2F6F9';
};
const building=[
 ['Gravity load, kN','gravity_kN',dec],['Peak drift X','max_floor_edge_drift_X','0.0000%'],
 ['Peak drift Y','max_floor_edge_drift_Y','0.0000%'],['Base shear X, kN','peak_base_shear_X_kN',dec],
 ['Base shear Y, kN','peak_base_shear_Y_kN',dec],['Roof Y, m','peak_roof_UY_m',sec]];
building.forEach(([title,key,fmt],j)=>show(7+j,title,runs[0][key],runs[1][key],fmt,j?'Building response':'Assigned load'));
banner(summary,6,13,'Member ratios     /     Each peak keeps its own location and time. Amber marks references above one.');
const checks=[
 ['Whole pier shear','pier'],['Plate shear','plate_shear'],['Beam shear with torsion','beam_shear_torsion'],
 ['Coupling rotation','coupling_turn'],['Plate interaction','plate_NMV'],['Net concrete stress','net_RC_stress'],
 ['Column interaction','column_pmm_sample'],['Beam yield proxy','beam_yield'],['Brace compression','brace_design_compression']];
checks.forEach(([title,key],j)=>{
 const r=rows.findIndex(a=>a.key===key);assert.ok(r>=0);
 show(14+j,title,'=Members!F'+(7+r),'=Members!K'+(7+r),ratio,rows[r].role);
 if(rows[r].role==='Comparison')get(summary,'C'+(14+j)+':D'+(14+j)).format.fill=amber;
});
banner(summary,6,23,'Brace pairs     /     Peak vertical projection of simultaneous leg forces, positive down. Each model uses its own clock.');
for(const [i,s] of [[24,13],[25,25]]){
 const peaks=runs.map(run=>pairs.filter(x=>x.model===run.model&&Number(x.storey)===s).sort((a,b)=>Math.abs(b.down_kN)-Math.abs(a.down_kN))[0]);
 show(i,'Storey '+s+' projection, kN',peaks[0].down_kN,peaks[1].down_kN,dec,'Receiver '+peaks[0].beam);
}
banner(summary,6,26,'Coverage     /     375 signed cuts per model • 3,011 shared instants • 376 sampled frame states per model • no M5 dampers');
show(27,'Accepted states',runs[0].states,runs[1].states,whole,'No relaxed steps');
show(28,'PMM samples above one',pmm[0].above_one_samples,pmm[1].above_one_samples,whole,'Of 338,400 per model');
show(29,'Flagged columns',pmm[0].flagged_columns,pmm[1].flagged_columns,whole,'Of 450 per model');
banner(summary,6,30,'Interpretation     /     The lower column peak comes with greater beam strain and higher projections at both receiver levels.');
banner(summary,6,31,'Sources     /     Building.csv, PairChecks.csv, ColumnSummary.csv and BracePairs.csv. PMM combines axial force and biaxial bending.');
summary.freezePanes.freezeRows(6);
const m=table('Members','Member checks    /    Screens, comparisons and coverage','PairChecks','18 screens • 16 comparisons including column interaction • 3 gaps • FVD absent. Blank times are unavailable.',[
 ['family','Family',16],['check','Governing measure',34],['role','Basis',15],
 ...['L5','T1'].flatMap(tag=>[[tag+'_status',tag+' status',12],[tag+'_ratio',tag+' ratio',14,ratio],[tag+'_storey',tag+' level',10],
 [tag+'_object',tag+' object',25],[tag+'_record_s',tag+' time s',11,sec]]),
 ['L5_above','L5 above',10],['T1_above','T1 above',10],['L5_coverage','L5 scope',38],['T1_coverage','T1 scope',38]
],true);
// Labels start at B. The two ratio columns are F and K.
rows.forEach((r,i)=>{for(const [tag,col1,col2] of [['L5','E','F'],['T1','J','K']]){
 const state=r[tag+'_status'];
 get(m,col1+(7+i)+':'+col2+(7+i)).format.fill=state==='REVIEW'?amber:state==='GAP'?'#EDE2F8':state==='NA'?'#E8EBEE':state==='WITHIN'&&r.role==='Screen'?mint:'#EDF3F8';
}});
table('Wall balance','Signed shear    /    Same cut and instant in both models','PairedCuts','Forces in kN. The final pair has the largest signed shear difference. Shares are local to each row.',[
 ['instant','Peak source',22],['model','Model',9],['cut','Pier and cut',26],['time_s','Record s',13,sec],['total_kN','Total',16,dec],['plate_kN','Steel',16,dec],['net_RC_kN','Net RC',16,dec],['link_kN','Link',12,dec]]);
const wall=book.worksheets.getItem('Wall balance');
headerAt(wall,'J6:K6',['Steel share','Residual kN']);
function headerAt(s,r,t){const a=get(s,r);a.values=[t];a.format.fill='#DCE8EF';a.format.font=bold(navy);a.format.columnWidth=17;}
for(let i=7;i<=12;i++){calc(wall,'J'+i,'G'+i+'/F'+i);calc(wall,'K'+i,'F'+i+'-SUM(G'+i+':I'+i+')');}
num(wall,'J7:J12','0.000%');num(wall,'K7:K12','0.000000');
table('PMM flags','Column interaction    /    All 74 samples above one','ColumnFlags','Column 1009, end I at level 2 governs at 47.125 s in both models. Unsampled times remain open.',[
 ['variant','Model',23],['storey','Level',9],['column','Column',11],['end','End',9],['record_s','Record s',13,sec],['compression_kN','Compression kN',19,dec],['My_kNm','My kN m',15,dec],['Mz_kNm','Mz kN m',15,dec],['PMM','PMM ratio',15,ratio]]);
table('Brace pairs','Brace force projection    /    56 receivers per model','BracePairs','The two leg forces share the peak clock. The sampled peak uses the separate receiver clock.',[
 ['model','Model',10],['storey','Level',9],['beam','Beam',9],['leg_a','Leg A',10],['leg_b','Leg B',10],['time_s','Peak s',13,sec],['leg_a_kN','Leg A kN',14,dec],['leg_b_kN','Leg B kN',14,dec],['down_kN','Down kN',15,dec],['sampled_s','Sample s',13,sec],['sampled_down_kN','Sample kN',15,dec]]);
table('Receiver forces','Receiver segments    /    Local actions at sampled projection peaks','ReceiverActions','Two segments per receiver. Local shears use end I and torsion uses end J. Forces in kN and moments in kN m.',[
 ['model','Model',10],['storey','Level',10],['beam','Beam',10],['element','Segment',12],['record_s','Record s',12,sec],...['N','VY','VZ','T','MY_I','MZ_I','MY_J','MZ_J'].map(k=>[k,k,14,dec])]);
table('L5 cuts','L5R40    /    All 375 signed cuts','L5Cuts','The forces share the peak total shear time. Individual ratios use independent envelopes.',[
 ['storey','Level',8],['cut','Cut',28],['plate_mm','Plate mm',10,whole],['total_record_s','Record s',12,sec],['total_V_kN','Total kN',15,dec],['plate_V_kN','Steel kN',14,dec],['rc_V_kN','Net RC kN',14,dec],['link_V_kN','Link kN',12,dec],['pier_screen','Pier',13,ratio],['plate_screen','Steel shear',14,ratio],['NMV_reference','Plate N–M–V',15,ratio],['RC_stress_reference','RC stress',15,ratio]]);
book.recalculate();
for(const [a,e]of [['C14',.740233],['D14',.726142],['C20',1.298226],['D20',1.026672],['C21',11.5832],['D21',17.5067]])assert.ok(Math.abs(get(summary,a).values[0][0]-e)<1e-6,a);
await (await SpreadsheetFile.exportXlsx(book)).save(join(dir,'Depth650_Review_50.xlsx'));
const png=await book.render({sheetName:'Decision',range:'A1:G31',scale:1,format:'png'});
(await import('node:fs')).writeFileSync(join(dir,'Decision.png'),new Uint8Array(await png.arrayBuffer()));

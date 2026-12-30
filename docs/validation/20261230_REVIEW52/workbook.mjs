// Review 52 from saved histories. [REF docs/source/docs/validation/20261230_REVIEW52/workbook.mjs.md] Run with the project Node runtime.
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
import {homedir} from 'node:os';
import assert from 'node:assert/strict';
const dir=resolve(process.argv[2]||'../outputs/Study52/Review');
const deps=process.env.CODEX_DEPENDENCIES||join(homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies');
const {Workbook,SpreadsheetFile}=await import(pathToFileURL(join(deps,'node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const script='import csv,json,sys\nwith open(sys.argv[1],encoding="utf-8-sig",newline="") as f: print(json.dumps(list(csv.DictReader(f))))';
const source=join(process.cwd(),'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_51');
const read=k=>JSON.parse(execFileSync(join(deps,'python/python.exe'),['-B','-X','utf8','-c',script,join(['DamperEnvelope','Coefficients','Schedule','Checks51'].includes(k)?source:dir,k+'.csv')],{encoding:'utf8',maxBuffer:8*1024*1024}));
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

const s=create('Decision','M0–M6   /   Sizing from saved results     •     Review 52',[23,17,16,16,16,16,18],30);
banner(s,7,3,'Research model   /   Hold member acceptance. No new building response or changes to assignments.');
banner(s,7,5,'01    Evidence included',true);
header(s,6,['Group','Windows','Screens','Over','Refs > 1','Gaps','Scope']);
const w=read('Windows');
for(const [i,label,items,scope] of [[7,'P36',w.filter(x=>x.variant==='P36'),'Earlier'],[8,'Revised',w.filter(x=>x.status==='Closed interval' && x.variant!=='P36'),'9 intervals']]){
 const total=key=>items.reduce((a,r)=>a+(+r[key]||0),0);
 get(s,'B'+i+':H'+i).values=[[label,items.length,total('screens'),total('over'),total('references_above'),total('gaps'),scope]];
}
get(s,'E7').format.fill=amber;
for (const area of ['H7:H8','F14:F18','H23:H26'])get(s,area).format.horizontalAlignment='center';
banner(s,7,9,'Two extra M6 axial sensitivities are separate. Three interrupted Kocaeli YX checks are excluded.');
banner(s,7,10,'Two earlier Kocaeli PMM flags sit outside the reference count. Their gap counts are unavailable.');
banner(s,7,12,'02    Governing comparisons     /     Values above unity need attention',true);
header(s,13,['Location','As modelled','Option','Stress case','Source','Meaning','Decision']);
const lines=[
 ['Beam S13','=Beams!G19',null,null,'M2','Bending','Retain'],
 ['Beam S25','=Beams!G31',null,null,'M6','Hoops','Retain'],
 ['Plate N–M–V','=MAX(Walls!D7:D31)','=MAX(Walls!I7:I31)','=MAX(Walls!J7:J31)','9 windows','Fixed forces','Open'],
 ['Column PMM','=MAX(Reviewed!N7:N15)',null,null,'9 windows','Sampled','Open'],
 ['B21 brace','=Gorkha!H9',null,null,'Gorkha XY','Compression','Open']];
lines.forEach((row,i)=>row.forEach((v,j)=>{if(v!=null){let a=col(j)+(i+14);if(v.startsWith('=')){calc(s,a,v.slice(1));num(s,a,ratio)}else put(s,a,v)}}));
get(s,'C16:C18').format.fill=amber;
banner(s,7,19,'Plate option, S1 to S7 in mm    80 / 70 / 65 / 55 / 55 / 40 / 40. Keep 36 above. No revised NLTHA.');
banner(s,7,21,'03    Damper model     /     5,200 kN·(s/m)^0.4, α 0.4     •     96 modes with nonlinear devices',true);
header(s,22,['Layout / floor','Force kN','Force use','Travel mm','Travel use','Work kJ','Force driver']);
for(let i=0;i<4;i++){
 const r=read('DamperEnvelope')[i];
 put(s,'B'+(23+i),r.layout+' / S'+r.level);
 for(const [j,c,f]of [[1,'E',dec],[2,'F',pct],[3,'G',dec],[4,'H',pct],[5,'J',dec]]){
  let a=col(j)+(23+i);calc(s,a,'Devices!'+c+(7+i));num(s,a,f);
 }
 put(s,'H'+(23+i),r.force_event);
}
banner(s,7,27,'3,000 kN / ±125 mm per leg. Travel includes the project margin. Work is the largest individual value.');
banner(s,7,28,'See Sizing and Beams for counts, Receivers for brace forces, Columns and Axial for remaining risks.');
banner(s,7,29,'Only M2 has a finished common damped building interval. M4 and M6 lack that evidence.');
const txt=(k,l,n=17)=>[k,l,n], n=(k,l,width=14,f=ratio)=>[k,l,width,f], integer=(k,l,width=10)=>n(k,l,width,whole);
const flags=(sheet,cell)=>get(sheet,cell).conditionalFormats.add('cellIs',{operator:'greaterThan',formula:1,format:{fill:'#FDE2CA',font:{color:'#963D12',bold:true}}});
table('Sizing','Common T1   /   Dimensions in mm','Sizing52','Counts precede width/depth. Read the comparison column separately from the model input.',
[txt('member','Member',22),txt('level','Storeys',17),txt('assignment','Model input',32),txt('decision','Decision or comparison',35),txt('evidence','Evidence',46)],true);
const b=table('Beams','All 750 beam positions   /   1,778 zones × 7 layouts','BeamLevels','Common bars. Bending and hoop maxima can occur at different zones. The action case is for bending only.',
[integer('storey','Storey'),txt('sizes','Width × depth (count)',37),txt('layout','Case',9),txt('beam','Beam',9),txt('zone','Zone',10),n('use','Use'),txt('governs','Governs',11),n('bending','Bending'),n('hoop','Hoop'),txt('bending_case','Bending case',44),integer('checks','Checks'),...Array.from({length:7},(_,i)=>n('M'+i,'M'+i))],true);
for(let r of [19,31])get(b,'B'+r+':H'+r).format.fill=amber;
const rec=table('Receivers','S13 and S25   /   56 receiver beams at 950 × 1,150 mm','Receivers','30% and 0% are residual compression scenarios. B21 includes the recorded 75 mm link changes at S25.',
[integer('storey','Storey'),txt('beam','Beam',9),n('clear_m','Clear m',11,dec),integer('depth_limit_mm','Max depth mm',13),integer('zones75','75 mm zones'),n('flex20_30','20 flex 30%'),n('link20_30','20 links 30%'),n('link21_before','21 before'),n('link21_30','21 links 30%'),n('flex20_0','20 flex 0%'),n('link20_0','20 links 0%'),n('flex21_0','21 flex 0%'),n('link21_0','21 links 0%'),n('b21_down_kN','B21 pull kN',15,dec),n('b21_shear_torsion','B21 V + T'),n('b21_yield_ref','Yield ref.')]);
flags(rec,'G7:N62');
const wall=table('Walls','Wall plate   /   Nine revised windows • 375 cuts each','WallLevels52','Earlier option changes S1, S2 and S6. New option uses the 5 mm grid. Stress case uses 335 MPa and 5% higher actions.',
[integer('storey','Storey'),integer('installed_mm','Plate mm'),n('ref','As modelled'),n('uniform55','55 all'),n('prior','Earlier option'),n('prior_stress','Earlier stress'),integer('grid_mm','Option mm'),n('grid_ref','Option ref.'),n('grid_stress','Stress ref.'),integer('grid_net_mm','Net RC mm'),n('stress_min_mm','Stress min mm',16,dec),txt('governor','Governing run',26),txt('pier','Pier',27),n('min_share','Steel low',13,pct),n('max_share','Steel high',13,pct)]);
flags(wall,'D7:G31');flags(wall,'I7:J31');
table('Sharing','Signed shear at the largest absolute pier shear on each storey','WallActions','Each row uses a single cut and time. Plate interaction can peak elsewhere. Shares are calculated from the total signed shear.',
[txt('trial','Trial'),txt('motion','Motion',18),integer('storey','Storey'),txt('shear_pier','Shear pier',25),n('shear_z_m','Cut m',10,dec),n('shear_time_s','Time s',13,sec),...['total','steel','concrete','link'].map(k=>n(k+'_kN',k+' kN',16,dec)),...['steel','rc','link'].map(k=>n(k+'_share',k+' share',14,pct)),n('max_closure_kN','Max error kN',17,'0.00E+00'),txt('pier','N–M–V pier',26),n('time_s','N–M–V time',14,sec),n('reference','N–M–V ref.')]);
const review=table('Reviewed','Nine revised windows   /   Reviewed intervals are still subject to member checks','Reviewed52','PMM is sampled. Kocaeli reports its PMM separately from Refs > 1 and has no recorded gap count.',
[txt('trial','Trial'),txt('motion','Motion',19),integer('states','States'),integer('samples','Samples'),integer('screens','Screens'),integer('over','Over'),integer('refs','Refs > 1'),txt('gaps','Gaps',8),n('plate','Plate'),n('grid','Option'),n('stress','Stress'),txt('column','Column',13),n('pmm','PMM ref.'),integer('ends_over','Ends > 1'),integer('samples_over','Samples > 1',13)]);
flags(review,'J7:L15');flags(review,'N7:N15');
const g=table('Gorkha','M5 Gorkha XY   /   41.785–49.285 s','Gorkha52','Cages or dimensions differ. No M5 variant contains a damper. The observed changes cannot isolate brace thickness.',
[txt('variant','Variant'),integer('brace_mm','CHS wall mm',12),integer('states','States'),n('drift_x','X drift',12,'0.0000%'),n('drift_y','Y drift',12,'0.0000%'),n('base_y_kN','Base Y kN',15,dec),n('compression_ref','CHS comp.'),n('tension_ref','CHS tension'),n('plate_ref','Plate ref.'),n('pmm','PMM ref.'),n('yield_ref','Yield ref.'),n('share','Steel at peak',15,pct)]);
flags(g,'H7:L9');
const c=table('Columns','Column interaction   /   900 ends per interval','ColumnSummary52','End checks use simultaneous samples. Independent maxima give a conservative bound. Residual counts use the largest existing cage assessed.',
[txt('variant','Variant'),txt('layout','Case',8),txt('event','Event'),txt('axis','Dir',7),txt('column','Column',10),txt('end','End',8),n('sample_max','Peak PMM'),integer('samples_over','Samples > 1',13),integer('ends_over','Ends > 1'),integer('bounds_over','Bounds > 1'),n('residual_peak','Residual'),integer('residual_ends','Residual ends',13),integer('residual_bounds','Residual bounds',14)]);
flags(c,'H7:H15');flags(c,'L7:L15');
const axial=table('Axial','Cross-model axial reference   /   0.40 fck Ag','BaseAxial52','50 mm rounding is arithmetic only. It does not establish a taper. Common T1 span constraints are shown separately.',
[integer('storey','Storey'),txt('column','Column',11),n('compression_kN','Peak kN',15,dec),n('axial_ref','Use at 1300'),integer('columns_over','Positions > 1',14),n('min_side_mm','Side mm',14,dec),integer('ceil_50_mm','Grid mm'),integer('t1_cap_mm','T1 max mm',13),integer('t1_conflicts','Conflicts'),txt('job','Source interval',50)]);
flags(axial,'E7:E31');
const base=table('Base','Storey 1   /   Column alternatives at saved forces','BaseOptions52','The larger square sections use a 56-bar perimeter arrangement. No mass or stiffness redistribution is included.',
[txt('variant','Variant'),txt('layout','Case',9),txt('event','Event'),txt('axis','Axis',8),integer('size_mm','Side mm'),txt('cage','Cage',25),n('sample_max','PMM'),n('upper_bound','PMM bound'),n('axial_ref','Axial ref.'),n('other_axial_ref','S2–25 axial'),integer('s1_depth_margin_mm','Depth margin mm',15)]);
flags(base,'H7:K60');
table('Devices','M2, M4 and M6   /   Individual device checks','DamperEnvelope','Review 51 • Piston travel for reduced models, terminal travel for building intervals. Legacy cases are distinct.',
[txt('source','Study',23),txt('layout','Case',9),txt('level','Level',10),n('force_check_kN','Checked kN',16,dec),n('force_ratio','Force use',13,pct),n('travel_check_mm','Travel mm',14,dec),n('travel_ratio','Travel use',13,pct),txt('force_event','Force driver',20),n('work_kJ','Work kJ',14,dec),txt('travel_basis','Travel',15),n('upper120_kN','1.20 kN',14,dec),txt('upper120_status','1.20 test',14)]);
table('Members','Installed damped layouts   /   Review 51','Schedule','M2 has one common building result. The M4 and M6 building checks were interrupted.',
[txt('layout','Case',9),txt('family','Family'),txt('assignment','Assignment',40),n('elastic_max','Elastic'),n('screen_max','NLTHA'),n('reference_max','Reference'),txt('reference_check','Reference basis',35),txt('gaps','Coverage',54)],true);
table('B21','M5 B21   /   Native member results and missing evidence','ClosedChecks','Comparisons over 1 stay open. Blank ratios include absent components and measures without a scalar test.',
[txt('family','Family'),txt('check','Check',40),txt('role','Role',16),txt('status','Status',15),n('ratio','Ratio'),txt('storey','Storey',10),txt('object','Object',33),txt('coverage','Basis',61)],true);
table('Inventory','Source intervals   /   Distinct receipts and interrupted attempts','Windows','Two axial sensitivities and three interrupted runs stay outside the 57 closed-window total. See Windows.csv for file hashes.',
[txt('variant','Variant'),txt('layout','Case',9),txt('event','Event'),txt('axis','Axis',8),txt('status','Status',29),n('start_s','Start s',12,sec),n('length_s','Length s',12,sec),n('last_progress_s','Partial s',12,sec),txt('source','Source',26),txt('job','Job',52)]);
table('Exchange','Reference geometry   /   Distinct model hashes','Interfaces52','Each export uses the tested geometry. Proposed sections have no corresponding analysis or BIM change.',
[txt('study','Study',15),txt('layout','Case',10),txt('sync','Readback',25),integer('braces','Braces'),integer('devices','FVD'),integer('physical_supports','Supports'),txt('model_sha256','Model SHA-256',76)]);
const old=table('Earlier','P36   /   Governing values by check','P36Peaks52','The earlier structure is a control. Gaps and absent elements are counted in the source inventories.',
[txt('family','Member'),txt('role','Role'),txt('check','Check',44),integer('entries','Rows'),integer('above','Over 1'),n('peak','Peak'),txt('layout','Layout',10),txt('motion','Motion',20),txt('storey','Storey',9),txt('object','Object',30)]);
flags(old,'G7:G'+(6+read('P36Peaks52').length));
table('AxialPairs','M6 Loma Prieta   /   Beam axial stiffness sensitivity','AxialPairs52','Earlier P36 frame. The EA = 1 runs are separate sensitivities. Each EA = 0.00001 baseline already counts as a P36 interval.',
[txt('axis','Axis',9),txt('metric','Metric',29),txt('unit','Unit',9),n('EA_0_00001','EA × 0.00001',17),n('EA_1','EA × 1.0',17),n('change_pct','Change %',15,dec),txt('basis','Basis',60)],true);
book.recalculate();
for(const [cell,value] of [['C14',.98672081],['C15',.99660517],['C16',1.6433334],['D16',.86956389],['E16',.99187579],['C17',1.298226],['C18',1.19693061],['C23',2643.651658]])assert.ok(Math.abs(get(s,cell).values[0][0]-value)<1e-5,cell);
await (await SpreadsheetFile.exportXlsx(book)).save(join(dir,'Depth650_Review_52.xlsx'));
const png=await book.render({sheetName:'Decision',range:'A1:H29',scale:1,format:'png'});
(await import('node:fs')).writeFileSync(join(dir,'Decision.png'),new Uint8Array(await png.arrayBuffer()));

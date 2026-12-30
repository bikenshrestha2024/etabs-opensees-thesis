// Build from the repository root with bundled Node, one idle process.
// Pass the directory containing Native and Review as the first argument.
// The optional second argument is the reduced study CSV path without .csv, relative to that directory.
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
import {homedir} from 'node:os';
import assert from 'node:assert/strict';

const dir=resolve(process.argv[2]||'../outputs/DamperM246');
const deps=process.env.CODEX_DEPENDENCIES||join(homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies');
const py=join(deps,'python/python.exe');
const {Workbook,SpreadsheetFile}=await import(pathToFileURL(join(deps,'node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href);
function csv(key) {
  const script='import csv,json,sys\nwith open(sys.argv[1],encoding="utf-8-sig",newline="") as f: print(json.dumps(list(csv.DictReader(f))))';
  return JSON.parse(execFileSync(py,['-B','-c',script,join(dir,key+'.csv')],{encoding:'utf8',maxBuffer:8000000}));
}
const legs=csv('Native/Replay'), joints=csv('Native/Apex'), groups=csv('Review/Summary'),
      members=csv('Review/Members'), trial=csv('Review/Trial'), tests=csv('Review/Tests');
const cmp=(a,b)=>a.layout.localeCompare(b.layout)||Number(a.level)-Number(b.level);
for (const items of [legs,joints,groups]) items.sort(cmp);
assert.deepEqual(groups.map(r=>r.layout+'/'+r.level),['M2/13','M4/13','M6/13','M6/25']);
assert.equal(legs.length,520);
assert.equal(joints.length,260);
assert.equal(members.flatMap(r=>[...r.nonlinear.matchAll(/(\d+) (?:within|review|gap|absent)/g)]).reduce((n,m)=>n+Number(m[1]),0),732);
assert.equal(members.find(r=>r.layout==='M2' && r.family==='Beam').nonlinear,'P36 21 within, 7 review');
assert.equal(tests.filter(r=>r.event==='Kocaeli' && r.axis==='YX' && r.trial_priority==='1 Reverse force test').length,3);
assert.equal(new Set(legs.map(r=>r.run+'/'+r.device)).size,520);
assert.equal(new Set(joints.map(r=>r.run+'/'+r.joint)).size,260);
assert.ok(groups.every(r=>+r.cd===5200 && +r.alpha===0.4 && Math.abs(+r.K_kN_m-362478.461044)<0.001));
const book=Workbook.create();
const tabs={}, limits={};
for (const name of ['Decision','Members','Trial','Tests','Legs','Joints','Reduced']) tabs[name]=book.worksheets.add(name);
const blue='#233B50',teal='#336B87', pale='#E8F2F7',gray='#F2F2F2';
const font=(color=blue,bold=false,size=10)=>({name:'Helvetica Neue',size,bold,color});
const fmt={dec:'#,##0.00',whole:'#,##0',vel:'0.00000',sec:'0.00000',error:'0.00E+00',ratio:'0.0%',small:'0.000',coef:'#,##0.000'};
function col(n){return (n>=26?col(Math.floor(n/26)-1):'')+String.fromCharCode(65+n%26);}
function put(s,a,value){s.getRange(a).values=[[value]];}
function calc(s,a,value){s.getRange(a).formulas=[['='+value]];}
function line(s,i,msg,title=false) {
  const end=limits[s.name], range=s.getRange('B'+i+':'+end+i);
  put(s,'B'+i,msg);
  range.format.rowHeight=title?19:16;
  range.format.font=font(title?blue:teal,title);
  if(title){range.format.fill=pale;put(s,'A'+i,'x');s.getRange('A'+i).format.font=font('#ADBFC8');}
  else range.format.font.italic=true;
}
function start(name,title,widths,height){
  const s=tabs[name],end=col(widths.length);
  limits[name]=end;
  s.showGridLines=false;
  s.getRange('A1').format.columnWidth=2.83203125;
  const r=s.getRange('B2:'+end+height);
  r.format.font=font();r.format.rowHeight=14;r.format.verticalAlignment='center';
  for(const [i,w] of widths.entries())s.getRange(col(i+1)+'5').format.columnWidth=w;
  put(s,'B2',title);put(s,'B3',name);
  s.getRange('B3').format.font=font(teal,true);
  const h=s.getRange('B2:'+end+'2');
  h.format.font=font(blue,true,14);h.format.rowHeight=23;
  h.format.borders={bottom:{style:'thin',color:'#9FBBC9'}};
  s.getRange('B4').format.rowHeight=6;
  return s;
}
function header(s,i,titles){
  const h=s.getRange('B'+i+':'+col(titles.length)+i);
  h.values=[titles];h.format.fill=gray;h.format.font=font(blue,true);
  h.format.horizontalAlignment='center';h.format.verticalAlignment='center';
  h.format.rowHeight=32;h.format.wrapText=true;
}
function body(s,pos,type){
  const r=s.getRange(pos);r.setNumberFormat(fmt[type]||type);
  r.format.horizontalAlignment='right';
}
function raw(name,title,note,src,fields,rows,wrap=false){
  const s=start(name,title,fields.map(x=>x[2]),7+rows.length);
  line(s,5,note);line(s,6,'Source file   '+src);
  header(s,7,fields.map(x=>x[1]));
  const data=rows.map(row=>fields.map(([key,,,type])=>{
    assert.ok(key in row, 'Missing field '+key);
    const value=row[key];
    if(value===''||value===null)return null;
    if(!type)return value;
    assert.ok(Number.isFinite(Number(value)),key+' is not numeric');
    return Number(value);
  }));
  const r=s.getRange('B8:'+limits[name]+(7+rows.length));
  r.values=data;
  if(wrap){
    r.format.wrapText=true;
    for(const [i,row] of data.entries()){
      const lines=Math.max(...row.map((v,j)=>String(v??'').split('\n').reduce((n,t)=>n+Math.max(1,Math.ceil(t.length/(fields[j][2]*0.8))),0)));
      s.getRange('B'+(i+8)).format.rowHeight=14*lines+(lines>1?6:0);
    }
  }
  for(const [i,f] of fields.entries()){
    const c=col(i+1);
    if(f[3])body(s,c+'8:'+c+(7+rows.length),f[3]);
  }
  rows.forEach((row,i)=>{
    if(i&&name!=='Tests'&&row.layout!==rows[i-1].layout)
      s.getRange('B'+(8+i)+':'+limits[name]+(8+i)).format.borders={top:{style:'thin',color:'#A2BEC8'}};
  });
  s.freezePanes.freezeRows(7);
  if(!wrap)s.freezePanes.freezeColumns(4);
}
raw('Legs','Damper peaks in the completed P36 intervals',
    'Each row represents one damper in one short interval. The dashpot values come from the Maxwell model. Times follow the original record.',
    'Replay.csv',[
      ['layout','Layout',10],['level','Storey',10,'whole'],['event','Earthquake and axes',21],['device','Device',13],['axis','Leg axis',10],
      ['force_kN','Force (kN)',14,'dec'],['travel_mm','Terminal travel (mm)',15,'dec'],['speed_m_s','Terminal speed (m/s)',16,'vel'],
      ['work_kJ','Dashpot work (kJ)',15,'dec'],['terminal_work_kJ','Terminal work (kJ)',15,'dec'],['dashpot_mm','Dashpot travel (mm)',15,'dec'],
      ['dashpot_speed_m_s','Dashpot speed (m/s)',16,'vel'],['power_kW','Peak power (kW)',15,'dec'],['force_clock_s','Force peak (s)',14,'sec'],
      ['travel_clock_s','Travel peak (s)',14,'sec'],['replay_peak_kN','Replay peak (kN)',15,'dec'],['max_error_kN','Replay error (kN)',15,'error'],
      ['states','States',11,'whole'],['host','Host ID',12],['part','Part',8,'whole'],['run','Interval ID',58]],legs);
raw('Joints','Simultaneous damper pair forces at the apex',
    'H and V are absolute horizontal and vertical peaks. Adjacent columns give the magnitude of the other component at that same instant. Times follow the original record.',
    'Apex.csv',[
      ['layout','Layout',10],['level','Storey',10,'whole'],['event','Earthquake and axes',21],['joint','Joint',12],['axis','Axis',10],
      ['horizontal_kN','Peak H (kN)',14,'dec'],['vertical_at_H_kN','V at peak H (kN)',16,'dec'],['H_record_s','H peak (s)',14,'sec'],
      ['vertical_kN','Peak V (kN)',14,'dec'],['horizontal_at_V_kN','H at peak V (kN)',16,'dec'],['V_record_s','V peak (s)',14,'sec'],
      ['leg1','Leg 1',12],['leg2','Leg 2',12],['part','Part',8,'whole'],['run','Interval ID',58]],joints);
raw('Members','Section assignments and member checks',
    'The 732 P36 rows cover nonlinear time histories only. Trial 1 elastic checks use the revised sections. Missing demand remains open.',
    'Members.csv', [['layout','Layout',12],['family','Member',20],['assignment','Trial 1 assignment',42],['elastic','Trial 1 elastic checks',36],
      ['nonlinear','P36 NLTHA checks',42],['governing','Governing result or gap',43]],members,true);
raw('Trial','Trial 1 damper response with common reinforcement',
    'Partial rows end at the last shared recorder time in the snapshot. Times are elapsed seconds. Work uses signed force and terminal motion.',
    'Trial.csv',[
      ['layout','Layout',11],['level','Storey',10,'whole'],['motion','Earthquake',18],['axis','Axes',10],['device','Device',12],
      ['stage','Status',20],['time','Elapsed (s)',13,'sec'],['duration_s','Target (s)',13,'sec'],['force_kN','Force (kN)',14,'dec'],
      ['travel_mm','Terminal travel (mm)',15,'dec'],['speed_m_s','Terminal speed (m/s)',16,'vel'],['work_kJ','Terminal work (kJ)',14,'dec'],
      ['leg_axis','Leg axis',12],['bay','Bay',12],['states','States',12,'whole'],['max_ledger_error_kJ','Ledger error (kJ)',15,'error'],['run','Interval ID',55]],trial);
raw('Tests','Common reinforcement trial schedule',
 'The priority column reflects damper demand. The original sequence and saved queue status are separate. A prepared case has no result until it runs.',
 'Tests.csv',[
  ['layout','Layout',11],['event','Earthquake',19],['axis','Axes',10],['part','Part',8,'whole'],['trial_priority','Priority and reason',28],
  ['sequence','Queue order',13,'whole'],['state','State at review',19],['prepared','Prepared',13],['start_s','Start (s)',13,'sec'],
  ['duration_s','Length (s)',13,'sec'],['job','Job ID',58]],tests);
for (const area of ['E8:E64','H8:I64'])tabs.Tests.getRange(area).format.horizontalAlignment='center';
const reduced=csv(process.argv[3]||'../Depth650_4000/Cases/REPORTS/ALL_LAYOUTS/FVD_SIZING/Dampers_20261229_195631/FVD_Sizing');
assert.equal(reduced.length,18);
assert.equal(new Set(reduced.map(r=>r.layout+'/'+r.cd)).size,18);
for(const r of reduced){
  assert.equal(+r.records,8);assert.equal(+r.runs,48);
  const force=Math.max(+r.peak_force_kN,1.15*r.cd*(1.30*r.peak_speed_m_s)**0.4);
  const travel=1.30*r.peak_stroke_mm+10;
  assert.ok(Math.abs(force-r.design_force_kN)<1e-7 && Math.abs(travel-r.design_stroke_mm)<1e-7);
  assert.ok(Math.abs(force/3000-r.force_use)<1e-8 && Math.abs(travel/125-r.stroke_use)<1e-8);
  assert.equal(String(force<=3000 && travel<=125),r.passes.toLowerCase());
  if(+r.cd===5200)assert.equal(r.event+' '+r.orientation,r.layout==='M2'?'Kobe YX':'Kocaeli YX');
}
raw('Reduced','P36 full records with a 96-mode elastic building and nonlinear dampers',
  'Each row covers eight motion pairs, XY and YX, with coefficient factors of 0.85, 1.00 and 1.15. The named motion governs piston speed.',
  'FVD_Sizing.csv from the 29 December 2026 study at 19:56:31. These archived screens use fixed project limits.',
  [['layout','Layout',10],['cd','Cd per leg',11,'whole'],['event','Speed record',15],['orientation','Axes',9],
   ['peak_speed_m_s','Piston speed (m/s)',15,'vel'],['peak_force_kN','Peak force (kN)',15,'dec'],
   ['design_force_kN','Adjusted force (kN)',15,'dec'],['force_use','Force use',12,'ratio'],
   ['peak_stroke_mm','Stroke (mm)',13,'dec'],['design_stroke_mm','Adjusted stroke (mm)',15,'dec'],['stroke_use','Stroke use',12,'ratio'],
   ['max_drift_percent','Peak drift (%)',13,'small'],['mean_drift_percent','Mean drift (%)',13,'small'],
   ['legs','Legs',9,'whole'],['records','Pairs',9,'whole'],['runs','Runs',9,'whole'],['passes','Within limits',13]],reduced);
for(const area of ['D8:E25','R8:R25'])tabs.Reduced.getRange(area).format.horizontalAlignment='center';
for(const [i,row] of reduced.entries()) if(+row.cd===5200){
  const r=tabs.Reduced.getRange('B'+(8+i)+':R'+(8+i));r.format.fill=pale;r.format.font=font(blue,true);
}
line(tabs.Reduced,27,'Cd of 5,200 matches the nonlinear trials. The peak piston speed occurs during Kobe YX for M2 and Kocaeli YX for M4 and M6.',true);
line(tabs.Reduced,28,'The recorded force peak and stroke peak can occur in different runs. Drift uses the nominal coefficient only. Cd is in kN/(m/s)ᵅ.');
line(tabs.Reduced,29,'The adjusted force is the larger of the force peak and 1.15 Cd (1.30 × peak piston speed)^0.4. Adjusted stroke includes a 30% margin and 10 mm.');
line(tabs.Reduced,30,'The project compares these values with 3,000 kN and ±125 mm. This model cannot establish nonlinear member acceptance for Trial 1.');
const s=start('Decision','Viscous dampers for M2, M4 and M6',[16,11,11,20,14,14,13,20,14,14,13,17],42);
s.tabColor=blue;
line(s,5,'Keep one damper setting for the next trial. Full member acceptance remains open.',true);
line(s,6,'Kocaeli XY governs observed short-window force. The Reduced tab identifies Kobe YX for M2 piston speed and Kocaeli YX for M4 and M6.');
line(s,7,'P36 covers 20 of 57 damped intervals. Trial 1 changes the frame and lower plates. Its M2 interval is incomplete and M4 and M6 have no new response.');
line(s,9,'P36 nonlinear windows with 36 mm plates at every storey. Both Kocaeli directions remain untested in M6.',true);
header(s,10,['Layout','Storey','Windows','Force record','Peak force (kN)','Adjusted force (kN)','Force use','Travel record','Terminal travel (mm)','Adjusted travel (mm)','Travel use','Project limits']);
line(s,16,'P36 forces from pairs of dampers at the same joint',true);
header(s,17,['Layout','Storey','Joint at H','Record at H','Peak H (kN)','V at H (kN)','Time H (s)','Record at V','Peak V (kN)','H at V (kN)','Joint at V','Time V (s)']);
line(s,22,'H and V are magnitudes. Each companion force comes from the same instant as the governing peak. Joint resistance needs a separate check.');
line(s,24,'Trial 1 assignments and baseline damper demands',true);
header(s,25,['Layout','Storey','Devices','Trial 1 status','Braces at level','Cd per leg','Exponent α','Spring K (kN/m)','Dashpot travel (mm)','Dashpot speed (m/s)','Power (kW)','Dashpot work (kJ)']);
line(s,30,'Cd uses kN/(m/s)ᵅ. The last four columns show separate P36 maxima per leg. Dashpot motion is a Maxwell model estimate. Actual piston travel is unknown.');
line(s,32,'M2 Loma Prieta XY through '+Number(csv('Review/Comparison')[0].through_s).toFixed(2)+' s of 5.50 s',true);
header(s,33,['Measure','P36','Trial 1','Change from P36','P36 states','Trial states','P36 modes','Trial modes']);
const comparison=csv('Review/Comparison');
comparison.forEach((x,i)=>{
 const r=34+i;
 s.getRange('B'+r+':I'+r).values=[[[ 'Force (kN)','Travel (mm)','Speed (m/s)','Work (kJ)'][i],+x.P36,+x.T1,null,+x.P36_states,+x.T1_states,+x.P36_modes,+x.T1_modes]];
 calc(s,'E'+r,'IFERROR(D'+r+'/C'+r+'-1,"n.a.")');
 body(s,'C'+r+':D'+r,i===2?'vel':'dec');body(s,'E'+r,'ratio');
});
line(s,38,'Comparison.csv gives peak force, terminal travel, speed and total signed terminal work. Frame, plate and modal differences prevent attribution to the dampers alone.');
line(s,40,'Project screening assumptions from Review 46 and layout assignments from Summary.csv',true);
header(s,41,['Force limit (kN)','Travel ± (mm)','Force factor','Motion factor','Travel offset (mm)']);
s.getRange('B42:F42').values=[[3000,125,1.15,1.30,10]];
s.getRange('B42:F42').format.fill='#FFF1CD';
s.getRange('B42:F42').format.font=font('#174FA7',true);
body(s,'B42:C42','whole');body(s,'D42:E42','dec');body(s,'F42','whole');
const warn={fill:'#FBE4DF',font:{bold:true,color:'#9D271B'}};
for (const pos of ['H11:H14','L11:L14'])s.getRange(pos).conditionalFormats.add('cellIs',{operator:'greaterThan',formula:1,format:warn});
let offset=8,paired=8;
groups.forEach((row,i)=>{
 const n=11+i,j=18+i,h=26+i;
 const match=x=>x.layout===row.layout && x.level===row.level;
 const nl=legs.filter(match).length,nj=joints.filter(match).length;
 assert.equal(nl,+row.windows*(+row.devices));assert.equal(nl,2*nj);
 const L=c=>'Legs!'+c+offset+':'+c+(offset+nl-1),J=c=>'Joints!'+c+paired+':'+c+(paired+nj-1);
 const peak=(source,c)=>'MAX('+source(c)+')',lookup=(source,k,c,v)=>'INDEX('+source(k)+',MATCH('+v+','+source(c)+',0))';
 s.getRange('B'+h+':I'+h).values=[[row.layout,+row.level,+row.devices,row.trial_status,+row.braces,+row.cd,+row.alpha,+row.K_kN_m]];
 s.getRange('J'+h+':M'+h).formulas=[['L','M','N','J'].map(c=>'='+peak(L,c))];
 s.getRange('B'+n+':M'+n).formulas=[[
  'B'+h,'C'+h,'COUNT('+L('G')+')/D'+h,lookup(L,'D','G','F'+n),peak(L,'G'),
  'F'+n+'*$D$42*$E$42^H'+h,'IFERROR(G'+n+'/$B$42,"n.a.")',
  lookup(L,'D','H','J'+n),peak(L,'H'),'J'+n+'*$E$42+$F$42','IFERROR(K'+n+'/$C$42,"n.a.")',
  'IF(OR(COUNT($B$42:$F$42)<5,MIN($B$42:$C$42)<=0,MIN($D$42:$E$42)<1,$F$42<0),"Check inputs",IF(MAX(H'+n+',L'+n+')>1,"Over","Within"))'
 ].map(x=>'='+x)];
 const H=k=>lookup(J,k,'G','F'+j),V=k=>lookup(J,k,'J','J'+j);
 s.getRange('B'+j+':M'+j).formulas=[['B'+h,'C'+h,H('E'),H('D'),peak(J,'G'),H('H'),H('I'),V('D'),peak(J,'J'),V('K'),V('E'),V('L')].map(x=>'='+x)];
 offset+=nl; paired+=nj;
});
for (const p of ['F11:G14','J11:K14','F18:G21','J18:K21','J26:J29','L26:M29'])body(s,p,'dec');
for (const p of ['H11:H14','L11:L14'])body(s,p,'ratio');
for(const p of ['H18:H21','M18:M21','K26:K29'])body(s,p,'vel');
body(s,'I26:I29','coef');body(s,'G26:G29','whole');
s.getRange('M11:M14').format.horizontalAlignment='center';
for(const area of ['D18:D21','L18:L21','E26:E29','E11:E14','I11:I14','E18:E21','I18:I21'])
 s.getRange(area).format.horizontalAlignment='center';
s.getRange('M11:M14').conditionalFormats.addCustom('M11<>"Within"',warn);
const val=a=>s.getRange(a).values[0][0];
for (const [v,expect] of [[2000,'Over'],[0,'Check inputs'],[null,'Check inputs'],[3000,'Within']]){
 put(s,'B42',v);book.recalculate();
 assert.equal(val('M11'),expect);assert.ok(Math.abs(val('J11')-groups[0].travel_mm)<1e-7);
}
book.recalculate();
for (const [i,g] of groups.entries()){
 for(const [c,key] of Object.entries({F:'force_kN',G:'force_check_kN',H:'force_ratio',J:'travel_mm',K:'travel_check_mm',L:'travel_ratio'}))
  assert.ok(Math.abs(val(c+(i+11))-Number(g[key]))<1e-7,c+': '+val(c+(i+11))+' / '+g[key]);
 assert.equal(val('E'+(i+11)),g.force_event);
 assert.equal(val('I'+(i+11)),g.travel_event);
}
const scan=await book.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!',options:{useRegex:true,maxResults:4}});
console.log(scan.ndjson);
console.log((await book.inspect({kind:'table',range:'Decision!B11:M11',include:'values,formulas',tableMaxRows:1,tableMaxCols:12})).ndjson);
if(process.env.FVD_PREVIEW){
 for(const [name,end] of Object.entries(limits)){
  if(process.env.FVD_PREVIEW==='revision'&&!['Tests','Members'].includes(name)) continue;
  const png=await book.render({sheetName:name,range:'A1:'+end+(name==='Decision'?42:name==='Reduced'?30:name==='Tests'?14:10),scale:1,format:'png'});
  console.log('PNG_'+name+' '+Buffer.from(await png.arrayBuffer()).toString('base64'));
 }
}
await (await SpreadsheetFile.exportXlsx(book)).save(join(dir,'FVD_M246.xlsx'));

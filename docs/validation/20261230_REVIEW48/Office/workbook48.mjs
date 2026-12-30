// Run after build48.py. The data source is the verified job inventory and signed cut export.
import fs from 'node:fs/promises';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';
import assert from 'node:assert/strict';

const data=JSON.parse(await fs.readFile('data48.json','utf8'));
const wb=Workbook.create(), navy='#233B50', blue='#336B87', pale='#E8F1F5';
const sheet = name=>wb.worksheets.add(name);
const overview=sheet('Intervals'), checks=sheet('Checks'), cuts=sheet('Cuts');
const C=i=>String.fromCharCode(65+i);
function font(color=navy,bold=false,size=10){return {name:'Helvetica Neue',color,bold,size}}
function write(s,a,v){s.getRange(a).values=[[v]]}
function setup(s,widths,title,end,subtitle){
 const z=C(widths.length);
 s.showGridLines=false;
 const block=s.getRange('A2:'+z+end);
 block.format.font=font();
 block.format.verticalAlignment='center';block.format.rowHeight=14;
 s.getRange('A2').format.columnWidth=2.83203125;
 widths.forEach((w,i)=>{s.getRange(C(i+1)+'2').format.columnWidth=w});
 const t=s.getRange('B2:'+z+'2');
 t.format.font=font(navy,true,14);t.format.rowHeight=23;t.format.borders={bottom:{style:'thin',color:'#9FB9C7'}};
 write(s,'B2',title);
 write(s,'B3',s.name);
 s.getRange('B3').format.font=font(blue,true);
 write(s,'C3',subtitle);s.getRange('C3').format.font=font('#455D6C');
 s.getRange('C3').format.font.italic=true;
 s.getRange('B4').format.rowHeight=7;
}
function headers(s,n,labels){
 const r=s.getRange('B'+n+':'+C(labels.length)+n);
 r.values=[labels];r.format.fill='#F2F2F2';r.format.font=font(navy,true);
 r.format.horizontalAlignment='center';r.format.wrapText=true;r.format.rowHeight=29;
}
function band(s,n,z,label){
 const r=s.getRange('B'+n+':'+z+n);
 r.format.fill=pale;r.format.font=font(blue,true);r.format.rowHeight=17;
 write(s,'B'+n,label);write(s,'A'+n,'x');s.getRange('A'+n).format.font=font('#BACAD5');
 s.getRange('B'+(n+1)).format.rowHeight=6;
}
function flag(s,addr,screen=false){
 s.getRange(addr).conditionalFormats.add('cellIs',{operator:'greaterThan',formula:1,format:{fill:screen?'#FFD7D6':'#FFF1D5',font:{color:screen?'#A32423':'#914C05',bold:true}}});
}
setup(checks,[17,42,15,13,10,31,12,12,14],'M5 member screens and comparison ratios',40,'Governing.csv, Inventory.csv and signed cut summaries for Kocaeli ULS, part 1. Locations and counts refer to YX.');
headers(checks,5,['Family','Governing check','Type','YX ratio','Storey','YX member or cut','YX flags','YX rows','XY ratio']);
checks.getRange('B6:J38').values=data.metrics;
checks.getRange('B6:B38').format.font=font(blue,true);
for(const a of ['E6:E38','J6:J38'])checks.getRange(a).setNumberFormat('0.000000');
checks.getRange('H6:I38').setNumberFormat('#,##0');
checks.getRange('E6:E38').format.horizontalAlignment='right';
checks.getRange('F6:F38').format.horizontalAlignment='center';
checks.getRange('H6:J38').format.horizontalAlignment='right';
checks.getRange('B24:J24').format.borders={top:{style:'thin',color:blue}};
for (const c of ['E','J']){flag(checks,c+'6:'+c+'23',true);flag(checks,c+'24:'+c+'38')}
write(checks,'B40','Flags count affected rows within each check. One member can appear in several rows. Net concrete flags include equality with the stress reference.');
checks.freezePanes.freezeRows(5);
setup(cuts,[11,32,10,12,15,15,15,13,12,13,13,13,13,13],'Kocaeli YX signed wall shear at 375 cuts',380,'Cuts.csv. Forces coincide at each peak of total shear. Plate shear, combined plate forces and concrete stress ratios can peak at other times.');
headers(cuts,5,['Storey','Cut and elevation (m)','Plate (mm)','Record (s)','Total (kN)','Plate (kN)','Net RC (kN)','Link (kN)','Pier D/C','Plate D/C','Plate N-M-V ref.','RC stress ref.','Plate share','Net RC share']);
cuts.getRange('B6:M380').values=data.cuts;
cuts.getRange('N6:O380').formulas=data.cuts.map((_,i)=>['G','H'].map(c=>'=IFERROR('+c+(i+6)+'/F'+(i+6)+',"n.a.")'));
cuts.getRange('E6:E380').setNumberFormat('0.00000000');
cuts.getRange('F6:I380').setNumberFormat('#,##0.00;-#,##0.00;0.00');
cuts.getRange('B6:B380').format.horizontalAlignment='center';
cuts.getRange('J6:M380').setNumberFormat('0.00000');
cuts.getRange('N6:O380').setNumberFormat('0.00%');
cuts.getRange('D6:O380').format.horizontalAlignment='right';
flag(cuts,'J6:K380',true);flag(cuts,'L6:M380');
cuts.freezePanes.freezeRows(5);
setup(overview,[34,17,17,2.8,65],'Kocaeli short intervals for M5, Review 48',35,'L5R40 ULS, part 1. The two directions cover different lengths of the 29.99 s record.');
headers(overview,5,['Result','YX','XY','','Interpretation']);
overview.getRange('E5').format.fill='#FFFFFF';
const topRows=[
 ['Screens within limits','COUNTIFS(@6:@23,"<=1")','15 drift and member checks plus three wall and plate checks.'],
 ['Screens above limits','COUNTIFS(@6:@23,">1")','Four earlier storey 13 elastic flags remain open.'],
 ['References above one','COUNTIFS(@24:@38,">1")','Review the comparison rows separately from the screens.'],
 ['Highest numerical ratio','MAX(@6:@23)','The Checks sheet identifies each governing location.'],
 ['Whole pier shear ratio','@'+(6+data.metrics.findIndex(r=>r[1]==='Whole pier shear')),'Each direction has its own governing cut.'],
 ['Plate shear ratio','@'+(6+data.metrics.findIndex(r=>r[1]==='Plate shear')),'The plate peak can occur away from the critical pier.']
];
for(const [j,[label,fx,note]] of topRows.entries()){
 const row=j+6;
 write(overview,'B'+row,label);write(overview,'F'+row,note);
 overview.getRange('C'+row+':D'+row).formulas=[['E','J'].map(col=>'='+fx.replace('@','Checks!'+col).replace('@',col))];
}
overview.getRange('C9:D11').setNumberFormat('0.000000');
const item=(row,label,index,note,fmt)=>{
 write(overview,'B'+row,label);write(overview,'F'+row,note);
 const r=overview.getRange('C'+row+':D'+row);
 r.values=[data.comparison.map(v=>v[index])];r.setNumberFormat(fmt||'#,##0')
};
band(overview,13,'F','Interval coverage');
item(15,'Start (s)',0,'Both intervals begin at the same record time.','0.000');
item(16,'End (s)',1,'XY includes an additional two seconds.','0.000');
item(17,'Accepted states',2,'Includes the initial state.');
item(18,'Accepted steps',3,'Both runs retained the 1E−7 convergence tolerance.');
item(19,'Step bisections',4,'The solver recovered by subdividing time steps.');
item(20,'Reduced steps',5,'The nominal time step was 0.0025 s.');
item(21,'Minimum step (s)',6,'Smallest accepted increment.','0.00000000');
item(22,'Member snapshots',7,'Member histories use 0.02 s sampling.');
band(overview,24,'F','Simultaneous forces at the governing pier');
item(26,'Storey',8,'Both Y12 piers contain a 36 mm plate.');
item(27,'Record time (s)',9,'Both times refer to the original earthquake clock.','0.0000');
for (const [k,[label,note]] of [['Total','Signs follow the local cut orientation.'],['Plate','Plate thickness is 55 mm at storeys 1–5 and 36 mm above.'],['Net RC','Net reinforced concrete excludes the embedded plate.'],['Link','Zero applies only to these particular cut instants.']].entries())item(k+28,label+' shear (kN)',k+10,note,'#,##0.0;-#,##0.0;0.0');
for(const [j,desc] of ['Plate share','Net RC share'].entries()){
 write(overview,'B'+(32+j),desc);
 const r=overview.getRange('C'+(32+j)+':D'+(32+j));
 r.formulas=[['C','D'].map(c=>'=IFERROR('+c+(29+j)+'/'+c+'28,"n.a.")')];r.setNumberFormat('0.00%');
}
write(overview,'F32','Each share uses the signed component and total shear.');
write(overview,'F33','No fluid viscous dampers are installed in M5.');
write(overview,'B35','Sources include the L5R40 M5 Kocaeli XY and YX completion records, audited channel inventories, signed cuts and member checks.');
overview.getRange('B35').format.font.italic=true;
for(const block of ['C6:D11','C15:D22','C26:D33'])overview.getRange(block).format.horizontalAlignment='right';
overview.getRange('C7:D8').conditionalFormats.add('cellIs',{operator:'greaterThan',formula:0,format:{fill:'#FFF1D5',font:{color:'#914C05',bold:true}}});
wb.recalculate();
assert.deepEqual(overview.getRange('C6:D8').values,[[18,18],[0,0],[9,11]]);
assert.ok(Math.abs(overview.getRange('C32').values[0][0]-.4140978149885816)<1e-11);
assert.ok(Math.abs(overview.getRange('D32').values[0][0]-.37278615524553377)<1e-11);
const scan=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:5}});
console.log(scan.ndjson);
console.log((await wb.inspect({kind:'table',range:'Intervals!B6:D11',include:'values,formulas',tableMaxRows:6,tableMaxCols:3})).ndjson);
await (await SpreadsheetFile.exportXlsx(wb)).save('Depth650_Review_48.xlsx');
for(const [sheetName,range] of [['Intervals','A1:F35'],['Checks','A1:J40'],['Cuts','A1:O13']]){
 const b=await wb.render({sheetName,range,format:'png',scale:1});
 await fs.writeFile(sheetName+'.png',new Uint8Array(await b.arrayBuffer()));
}

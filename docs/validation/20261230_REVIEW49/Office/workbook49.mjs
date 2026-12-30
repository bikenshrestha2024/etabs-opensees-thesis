// Run after build49.py in a staging directory with the bundled @oai/artifact-tool.
import fs from 'node:fs/promises';
import {Workbook, SpreadsheetFile} from '@oai/artifact-tool';
import assert from 'node:assert/strict';

const data=JSON.parse(await fs.readFile('data49.json','utf8'));
const wb=Workbook.create(), navy='#233B50', blue='#336B87', pale='#E8F1F5';
const sheet=name=>wb.worksheets.add(name);
const overview=sheet('Findings'), checks=sheet('Groups'), cols=sheet('Columns'), beams=sheet('Beams'), cuts=sheet('Cuts');
const C=i=>String.fromCharCode(65+i);
const font=(color=navy,bold=false,size=10)=>({name:'Helvetica Neue',color,bold,size});
const write=(s,a,v)=>{s.getRange(a).values=[[v]]};
const calc=(s,a,v)=>{s.getRange(a).formulas=[[v]]};
const fmt=(s,addr,format)=>{const r=s.getRange(addr);r.setNumberFormat(format);r.format.horizontalAlignment='right'};
function setup(s,widths,title,end,subtitle){
 const z=C(widths.length);
 s.showGridLines=false;
 const block=s.getRange('A2:'+z+end);
 block.format.font=font();block.format.verticalAlignment='center';block.format.rowHeight=14;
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
function head(s,n,labels){
 const r=s.getRange('B'+n+':'+C(labels.length)+n);
 r.values=[labels];r.format.fill='#F2F2F2';r.format.font=font(navy,true);r.format.horizontalAlignment='center';
}
function band(s,n,z,label){
 const r=s.getRange('B'+n+':'+z+n);
 r.format.fill=pale;r.format.font=font(blue,true);r.format.rowHeight=17;
 write(s,'B'+n,label);write(s,'A'+n,'x');s.getRange('A'+n).format.font=font('#BACAD5');
 s.getRange('B'+(n+1)).format.rowHeight=6;
}
function mark(s,addr,screen=false){
 s.getRange(addr).conditionalFormats.add('cellIs',{operator:'greaterThan',formula:1,format:{fill:screen?'#FFD7D6':'#FFF1D5',font:{color:screen?'#A32423':'#914C05',bold:true}}});
}
const ratio='0.000000',count='#,##0',clock='0.0000',force='#,##0.00';
setup(checks,[18,35,17,15,10,32,11,11,11,14],'Kocaeli YX numerical screens and reference ratios',42,'Review 48 member inventories and signed cuts. Rows count elements or cuts. IDs count distinct members or piers within a group.');
head(checks,5,['Family','Check','Role','Peak ratio','Storey','Member or cut','Rows','Over 1','IDs over','Result']);
checks.getRange('B6:J38').values=data.source;
checks.getRange('K6:K38').formulas=data.source.map((_,i)=>['=IF(E'+(i+6)+'>1,IF(D'+(i+6)+'="Screen","Above","Review"),"Within")']);
checks.getRange('B6:B38').format.font=font(blue,true);
fmt(checks,'E6:E38',ratio);fmt(checks,'F6:F38',count);fmt(checks,'H6:J38',count);
checks.getRange('G6:G38').format.horizontalAlignment='center';
checks.getRange('K6:K38').format.horizontalAlignment='right';
for (const row of [15,33])checks.getRange('B'+row+':K'+row).format.borders={top:{style:'thin',color:'#9FB9C7'}};
mark(checks,'E6:E14');mark(checks,'E15:E32',true);mark(checks,'E33:E38');
write(checks,'B40','M5 has no fluid viscous dampers. The nominal brace tension comparison is distinct from the design tension reference.');
write(checks,'B41','The axial and biaxial bending check in Columns uses additional sampled data. It is outside the original 33 groups.');
checks.freezePanes.freezeRows(5);

setup(cols,[21,14,11,12,14,19,17,16],'Column 985 exceeded the combined limit at five sampled times',27,'Concurrent compression, local bending moments and interaction ratio at end I. Source tables are ColumnFlags.csv and ColumnSummary.csv.');
head(cols,5,['Column','End','Storey','Time (s)','Axial (kN)','My (kN·m)','Mz (kN·m)','Ratio']);
cols.getRange('B6:I10').values=data.columns;
fmt(cols,'D6:D10',count);fmt(cols,'E6:E10',clock);fmt(cols,'F6:H10',force);fmt(cols,'I6:I10',ratio);mark(cols,'I6:I10',true);
band(cols,12,'I','Peak ratios for the same force histories');
head(cols,14,['Variant','Column','End','Storey','Time (s)','End samples','Above 1','Peak ratio']);
cols.getRange('B15:I16').values=data.variants;
fmt(cols,'E15:E16',count);fmt(cols,'F15:F16',clock);fmt(cols,'G15:H16',count);fmt(cols,'I15:I16',ratio);mark(cols,'I15:I16',true);
band(cols,18,'I','Limits of the comparison');
[
 'The two moments and axial force come from the same end and time. The ratio uses the project interaction surface.',
 'The recorder captured 276 of 2,359 states at both ends of 450 columns. The remaining 2,083 lack concurrent moments.',
 'At 4.285 s the largest compression reached 39,981 kN. The combined ratio peaked later at 4.345 s.',
 'The 1,700 mm trial changes square columns and redistributes steel on storeys 1–12. The applied forces stay fixed.',
 'With the original bars, 154 widened cages would fall below 1% reinforcement. Revised building response remains open.'
].forEach((v,i)=>write(cols,'B'+(20+i),v));

setup(beams,[18,18,13,19,19,19,19],'Beam bar strain relative to yield',38,'The first table covers the governing beam and three conflicting flags. Source files are BeamCrosscheck.csv and ProbeGaps.csv.');
const beamHead=['Beam ID','Element ID','Storey','Native ratio','Corner ratio','Bar replay','Replay time (s)'];
head(beams,5,beamHead);head(beams,17,beamHead);
for(const [start,end,from,to] of [[6,9,0,4],[18,37,4,24]]){
 beams.getRange('B'+start+':H'+end).values=data.beams.slice(from,to);
 fmt(beams,'D'+start+':D'+end,count);fmt(beams,'E'+start+':G'+end,ratio);fmt(beams,'H'+start+':H'+end,clock);
 mark(beams,'E'+start+':G'+end);
}
write(beams,'B11','Native probes follow individual bars through the interval. The sampled corner method can combine coordinates from different bars.');
write(beams,'B12','Bar replay uses actual bar positions at 276 sampled times. Its peak time does not establish when the native maximum occurred.');
write(beams,'B13','The three methods flagged 481, 482 and 480 beams, respectively. Only the native probe flagged beam 813.');
band(beams,15,'H','Twenty elements in 16 beams lack a probe on a principal steel face');

setup(cuts,[31,10,13,14,13,15,15,14,15,14],'Kocaeli YX wall cuts with a reference above one',47,'Review 48 L5Cuts.csv. Each ratio uses its own peak. Times are seconds on the earthquake record.');
head(cuts,5,['Cut ID','Storey','Plate (mm)','Net (mm)','Pier shear','Plate shear','N-M-V','N-M-V (s)','RC stress','RC time (s)']);
cuts.getRange('B6:K44').values=data.cuts;
fmt(cuts,'C6:E44',count);fmt(cuts,'F6:H44',ratio);fmt(cuts,'I6:I44',clock);fmt(cuts,'J6:J44',ratio);fmt(cuts,'K6:K44',clock);
mark(cuts,'F6:G44',true);mark(cuts,'H6:H44');mark(cuts,'J6:J44');
write(cuts,'B46','N-M-V is the plate interaction of axial force, bending moment and shear. RC stress compares shear stress on net reinforced concrete with its reference.');
write(cuts,'B47','Six cuts exceed the plate interaction reference and 33 exceed the concrete stress reference. All 375 signed cuts are in Review 48.');
cuts.freezePanes.freezeRows(5);

setup(overview,[21,35,14,15,15,15,13,16],'M5 Kocaeli YX findings, Review 49',45,'L5R40 ULS part 1, 2.125–7.625 s of 29.99 s. Member acceptance remains open.');
head(overview,5,['Family','Reference','Peak ratio','Storey','Rows','Above 1','IDs over','Row share']);
overview.getRange('B6:H14').formulas=Array.from({length:9},(_,i)=>['B','C','E','F','H','I','J'].map(c=>'=Groups!'+c+(i+6)));
overview.getRange('I6:I14').formulas=Array.from({length:9},(_,i)=>['=IFERROR(G'+(i+6)+'/F'+(i+6)+',"n.a.")']);
fmt(overview,'D6:D14',ratio);fmt(overview,'E6:H14',count);fmt(overview,'I6:I14','0.0%');mark(overview,'D6:D14');
overview.getRange('B6:B14').format.font=font(blue,true);
band(overview,16,'I','Additional column check and original screens');
for(const [j,[label,detail,fx,format]] of [
 ['Column 985','Peak axial and bending ratio','=Columns!I15',ratio],
 ['Column 985','Sampled states above one','=Columns!H15',count],
 ['Original screens','Within limit','=COUNTIFS(Groups!D6:D38,"Screen",Groups!E6:E38,"<=1")',count],
 ['Original screens','Largest ratio','=MAX(Groups!E15:E32)',ratio],
 ['References','Above one','=COUNTIFS(Groups!D6:D38,"Comparison",Groups!E6:E38,">1")',count]
].entries()){
 const row=j+18;write(overview,'B'+row,label);write(overview,'C'+row,detail);calc(overview,'D'+row,fx);fmt(overview,'D'+row,format);
}
mark(overview,'D18',true);
['Five samples exceeded one at end I on storey 1.','The peak at 4.345 s differs from the axial peak.','These cover the short interval only.','Beam shear with simultaneous torsion governs.','Several checks can flag the same member.'].forEach((v,i)=>write(overview,'F'+(i+18),v));
band(overview,24,'I','What remains open');
[
 'Inspect beam 798 and the recorder differences on beams 259, 279 and 813. The bar yield ratio measures strain relative to first yield.',
 'The wall has a 55 mm plate through storey 5 and a 36 mm plate above. Review plate interaction and net concrete stress separately.',
 'The four earlier storey 13 elastic beam flags remain open. M5 has no fluid viscous dampers.',
 'Gorkha XY requires matching completed intervals for L5R40 and the original Trial 1 bars. The common reinforcement is separate.',
 'Closing the monitor leaves the workers running. Keep the original Trial 1 terminal open until that solver exits.'
].forEach((v,i)=>write(overview,'B'+(i+26),v));
band(overview,32,'I','Governing reference values from References.csv');
head(overview,34,['Family','Reference','Unit','Demand','Benchmark','Record (s)','Ratio','']);
overview.getRange('I34').format.fill='#FFFFFF';
overview.getRange('B35:C43').formulas=data.refs.map((_,i)=>['=B'+(i+6),'=C'+(i+6)]);
overview.getRange('D35:G43').values=data.refs;
overview.getRange('H35:H43').formulas=data.refs.map((_,i)=>['=E'+(i+35)+'/F'+(i+35)]);
fmt(overview,'E35:F43','#,##0.000000');fmt(overview,'G35:G43',clock);fmt(overview,'H35:H43',ratio);
write(overview,'B45','A blank record time means the native envelope has no timestamp. Normalized beam and plate references use a benchmark of one.');
// Confirm that a changed PMM result and the fixed 1.0 reference boundary propagate separately.
const original = cols.getRange('I15').values[0][0];
write(cols,'I15',1);
wb.recalculate();
assert.equal(overview.getRange('D18').values[0][0],1);
assert.equal(overview.getRange('D22').values[0][0],9);
write(cols,'I15',original);
wb.recalculate();
assert.deepEqual(overview.getRange('D19:D20').values,[[5],[18]]);
assert.equal(overview.getRange('D22').values[0][0],9);
assert.ok(Math.abs(overview.getRange('D18').values[0][0]-1.0609876389110067)<1e-9);
assert.ok(Math.abs(overview.getRange('D21').values[0][0]-.7860185627688108)<1e-9);
const scan=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:5}});
console.log(scan.ndjson);
console.log((await wb.inspect({kind:'table',range:'Findings!B18:D22',include:'values,formulas',tableMaxRows:5,tableMaxCols:3})).ndjson);
await (await SpreadsheetFile.exportXlsx(wb)).save('Depth650_Review_49.xlsx');
for(const [sheetName,range] of [['Findings','A1:I45'],['Groups','A1:K41'],['Columns','A1:I24'],['Beams','A1:H37'],['Cuts','A1:K47']]){
 const b=await wb.render({sheetName,range,format:'png',scale:1});
 await fs.writeFile(sheetName+'.png',new Uint8Array(await b.arrayBuffer()));
}

import fs from 'node:fs/promises';
import {pathToFileURL} from 'node:url';const {Workbook,SpreadsheetFile}=await import(pathToFileURL(process.argv[2]+'/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs').href);
const tabs=JSON.parse(await fs.readFile('tabs.json','utf8')), wb=Workbook.create(), C=i=>String.fromCharCode(65+i);
const shs={};for(const n of Object.keys(tabs)) shs[n]=wb.worksheets.add(n);
const ink='#243C4C',accent='#225D73',stone='#526270',light='#E7F3F3',orange='#FBE8D7';
const formats={p:'0.0000%',r:'+0.00%;[Red]-0.00%;0.00%',m:'#,##0.0',i:'#,##0',d:'#,##0.000',z:'0.0000',u:'0.000000'};
const font=(color=ink,size=10,bold=false)=>({name:'Helvetica Neue',size,bold,color});
function band(s,addr,val,style,ht){let r=s.getRange(addr);r.merge();r.values=[[val]];r.format.font=style;r.format.rowHeight=ht;r.format.verticalAlignment='center';r.format.wrapText=true;}
for(const [n,t] of Object.entries(tabs)){
 let s=shs[n],last=t.heads.length,end=t.rows.length+5,z=C(last),p=C(Math.min(last,11));s.showGridLines=false;
 s.getRange('A1:A2').format.columnWidth=2.83203125;
 s.getRange('A1').format.rowHeight=6;s.getRange('A4').format.rowHeight=24;
 for (const [i,w] of t.width.entries()) s.getRange(C(i+1)+'5').format.columnWidth=w;
 band(s,'B2:'+p+'2',t.title,font(ink,14,true),26);s.getRange('B2:'+p+'2').format.borders={bottom:{style:'thin',color:'#94AAB4'}};
 s.getRange('B3').values=[[n]];s.getRange('B3').format.font=font(accent,10,true);s.getRange('B3').format.rowHeight=15;
 s.getRange('B3:C3').merge();s.getRange('B3').format.verticalAlignment='center';
 band(s,'D3:'+p+'3',t.note,font(stone),55);s.getRange('B4').format.rowHeight=6;
 const head=s.getRange('B5:'+z+'5');head.values=[t.heads];head.format.fill='#F2F2F2';head.format.font=font(ink,10,true);head.format.wrapText=true;head.format.rowHeight=35;head.format.horizontalAlignment='center';head.format.verticalAlignment='center';
 const r=s.getRange('B6:'+z+end);r.values=n==='Sources'?t.rows.map(row=>[...row.slice(0,4),'View evidence','Get archive',...row.slice(6)]):t.rows;
 r.format.font=font();r.format.verticalAlignment='center';r.format.rowHeight=t.ht;
 if(t.ht>16)r.format.wrapText=true;
 s.getRange('B6:B'+end).format.font=font(accent,10,true);
 for (const u of t.formats.split(' ').filter(Boolean)){let [c,f]=u.split(':');s.getRange(c+'6:'+c+end).setNumberFormat(formats[f]);}
 let tint=(addr)=>{s.getRange(addr).conditionalFormats.add('cellIs',{operator:'greaterThan',formula:1,format:{fill:orange,font:{bold:true,color:'#8D3419'}}});};
 if(n!=='Storeys'&&n!=='Findings'){
  const c=(n==='Centre pier'||n==='Membrane')?'I':n==='Static'?'J':'K';
  s.getRange(c+'6:'+c+end).formulas=t.rows.map(row=>[row[c.charCodeAt(0)-66]]);
  if(n==='Spectra'||n==='Static') tint(c+'6:'+c+end);
 }
 if(n==='Findings'){
   s.getRange('D11').format.fill=orange;s.getRange('D11').format.font=font('#8B2F18',10,true);
   s.getRange('D7:D8').format.fill=light;
 }else{
  const first=({'Spectra':'E','Static':'E','Centre pier':'E','Membrane':'G','Storeys':'D'})[n];
  s.getRange(first+'6:'+z+end).format.horizontalAlignment='right';
 }
 s.freezePanes.freezeRows(5);
}
wb.recalculate();
const check=(name,addr,expected)=>{
 const v=shs[name].getRange(addr).values[0][0];
 if(typeof v!=='number'||Math.abs(v-expected)>1e-7)throw Error(name+' '+addr+' '+v);
}
for (const [n,t] of Object.entries(tabs)){
 for (const [i,r]of t.rows.entries()){
 if(n==='Spectra')check(n,'K'+(i+6),r[7]/r[8]);
 if(n==='Static')check(n,'J'+(i+6),r[6]/r[7]);
 if(n==='Centre pier')check(n,'I'+(i+6),r[5]*r[6]);
 if(n==='Membrane')check(n,'I'+(i+6),r[6]/(r[5]+r[6]));
 }
}
const cell=shs['Centre pier'].getRange('H6'),v0=cell.values[0][0];cell.values=[[1]];wb.recalculate();
check('Centre pier','I6',tabs['Centre pier'].rows[0][5]);cell.values=[[v0]];wb.recalculate();
check('Centre pier','I6',tabs['Centre pier'].rows[0][5]*v0);
console.log((await wb.inspect({kind:'table',range:'Spectra!B30:L31',tableMaxRows:2,tableMaxCols:11,maxChars:400})).ndjson);
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#N/A|#NUM!|#NULL!',options:{useRegex:true,maxResults:4}})).ndjson);
await(await SpreadsheetFile.exportXlsx(wb)).save('base.xlsx');
for(const [sheetName,t]of Object.entries(tabs)){
 const range='A1:'+C(t.heads.length)+(sheetName==='Findings'?14:9);
 const png=await wb.render({sheetName,range,scale:.85,format:'png'});await fs.writeFile(sheetName+'.png',new Uint8Array(await png.arrayBuffer()));
}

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

 if(n==='Trials') {tint('D6:D'+end);s.getRange('J6:J'+end).conditionalFormats.add('cellIs',{operator:'lessThanOrEqual',formula:1.2,format:{fill:orange}});}
 if(n==='Controls'||n==='History') tint('E6:E'+end);
 if(n==='Actions') tint('F6:F'+end);
 if(n==='Wall')s.getRange('K6:K'+end).formulas=t.rows.map((_,i)=>['=ROUND(H'+(6+i)+'+I'+(6+i)+'-J'+(6+i)+',8)']);
 if(n==='Findings'){s.getRange('C11:C13').format.fill=orange;s.getRange('C6:C8').format.fill=light;}
 s.freezePanes.freezeRows(5);
}
wb.recalculate();
for(const r of shs.Wall.getRange('K6:K'+(5+tabs.Wall.rows.length)).values)if(r[0]!==0)throw Error('section area check failed');
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#N/A|#NUM!|#NULL!',options:{useRegex:true,maxResults:4}})).ndjson);
await(await SpreadsheetFile.exportXlsx(wb)).save('base.xlsx');
for(const [sheetName,t]of Object.entries(tabs)){
 const range='A1:'+C(t.heads.length)+(sheetName==='Findings'?14:9);
 const png=await wb.render({sheetName,range,scale:.85,format:'png'});await fs.writeFile(sheetName+'.png',new Uint8Array(await png.arrayBuffer()));
}

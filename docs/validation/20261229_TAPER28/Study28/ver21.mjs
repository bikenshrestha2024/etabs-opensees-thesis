import fs from 'node:fs/promises';
import {pathToFileURL} from 'node:url';const {Workbook,SpreadsheetFile}=await import(pathToFileURL(process.argv[2]+'/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs').href);
const tabs=JSON.parse(await fs.readFile('v20tabs.json','utf8')), wb=Workbook.create(), C=i=>String.fromCharCode(65+i);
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
 if(n==='Sources')s.getRange('F6:G17').format.font=font('#046A85',10,true);
 if(['ESM','MRSM','Gravity','NLTHA','Frame 25%'].includes(n)){tint('H6:H'+end);tint('I6:I'+end);}
 if(n==='Bar trials')tint('G6:I'+end);
 if(n==='Taper methods')tint('E6:F'+end);if(n==='Taper bars')tint('I6:L'+end);if(n==='Coupling ESM')tint('D6:D'+end);if(n==='M5 trial'){tint('C6:G'+end);tint('J6:K'+end);}if(n==='Plate alternatives')tint('G6:G'+end);if(n==='Plate windows')tint('F6:I'+end);if(n==='Grade sensitivity'){tint('J6:J'+end);tint('L6:L'+end);}if(n==='Axial flags')tint('H6:H'+end);if(n==='M4 wall ends'||n==='M6 wall ends')tint('H6:J'+end);if(n==='Wall ends')tint('J6:L'+end);if(n==='Pier comparison'){tint('F6:F'+end);tint('H6:I'+end);}if(n==='Plate trial')tint('G6:G'+end);if(n==='Layout review')tint('C6:I'+end);if(n==='M4 bars'||n==='M6 bars')tint('I6:K'+end);if(n==='Ratios')tint('E6:S'+end);
 if(n==='Checks'){tint('G6:G'+end);s.getRange('F6:F'+end).conditionalFormats.add('containsText',{text:'NO DATA',format:{fill:'#EEE9FA'}});}
 if(n==='Receivers')tint('J6:J'+end);
 if(n==='Decision'){s.getRange('D6:D11').format.fill=light;s.getRange('D11').format.fill=orange;}
 if(n==='Recalculate')for(let [i,row] of t.rows.entries()){
  let rg=s.getRange('E'+(6+i));
  if(String(row[3]).startsWith('='))rg.formulas=[[row[3]]];else if(row[0]==='Input')rg.format.font=font('#0069B0',10,true);
  if(row[0]==='Result')s.getRange('B'+(6+i)+':F'+(6+i)).format.fill=light;}
 if(n==='Preview50 M0'){
  s.getRange('D6:E7').setNumberFormat(formats.m);
  s.getRange('D13:E13').setNumberFormat(formats.p);
  s.getRange('D14:E14').setNumberFormat(formats.i);
  s.getRange('D16:E17').setNumberFormat('0.000000%');
  s.getRange('E16').format.fill=orange;
 }
 if(n==='Windows')s.getRange('O6:O19').conditionalFormats.add('containsText',{text:'Repeat',format:{fill:orange}});
 s.freezePanes.freezeRows(5);
}
wb.recalculate();
const h=shs.Recalculate,rg=h.getRange('E7');
function check(cell,x){let val=h.getRange(cell).values[0][0];if(!Number.isFinite(val)||Math.abs(val-x)>1e-5)throw Error(cell+': '+val);console.log(cell,val);}
check('E8',6.992736);check('E11',2.367498);check('E17',.939104);const prior=rg.values;rg.values=[[prior[0][0]*2]];wb.recalculate();check('E8',6.992736/2);rg.values=prior;wb.recalculate();check('E8',6.992736);
console.log((await wb.inspect({kind:'table',range:'Recalculate!C16:E19',include:'values,formulas',tableMaxRows:3,tableMaxCols:3})).ndjson.slice(0,155));
console.log((await wb.inspect({kind:'match',searchTerm:'#(REF!|DIV/0!|VALUE!|NAME[?]|N/A|NUM!|NULL!)',options:{useRegex:true,maxResults:8}})).ndjson.slice(0,150));
await(await SpreadsheetFile.exportXlsx(wb)).save('v20base.xlsx');
for(const [sheetName,range] of [['Preview50 M0','A1:G17'],['Decision','A1:E18'],['Shear split','A1:M12'],['CHS basis','A1:L12'],['Floor plates','A1:M11'],['Size register','A1:H11'],['Next checks','A1:F12'],['Plate windows','A1:M10'],['MRSM','A1:L12'],['Recalculate','A1:F17'],['Axial pair','A1:I18'],['Axial flags','A1:O12'],['Coupling yield','A1:P17'],['Layout changes','A1:L10'],['Pier comparison','A1:L15'],['Device levels','A1:L10'],['Gorkha pier','A1:F12'],['Plate trial','A1:I9'],['M5 trial','A1:L9'],['Wall ends','A1:L13'],['Taper methods','A1:L12'],['Layout review','A1:L12'],['Bar trials','A1:N12']]){
 const png=await wb.render({sheetName,range,scale:.88,format:'png'});await fs.writeFile(sheetName+'.png',new Uint8Array(await png.arrayBuffer()));
}

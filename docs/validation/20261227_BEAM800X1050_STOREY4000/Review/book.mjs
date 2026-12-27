import {Workbook,SpreadsheetFile} from '@oai/artifact-tool'
import fs from 'node:fs/promises'
import path from 'node:path'
const file=s=>path.join(process.env.BOOK || process.cwd(),s), tabs=JSON.parse(await fs.readFile(file('tables.json'),'utf8'))
const wb=Workbook.create(), letters='ABCDEFGHIJKLMNOPQRSTUVWXYZ'
for(const tab of tabs){
 const s=wb.worksheets.add(tab.key),rows=tab.data,h=tab.h,end=rows.length+5,last=letters[h.length]
 s.showGridLines=false
 s.getRange('A1').format.columnWidth=2
 for(const [i,t]of [[2,'4.00 m    /    '+tab.key.toUpperCase()+'     •     Beam 800 × 1,050 mm   ·   Fe550   ·   P36'],[3,tab.note]]){
  let r=s.getRange('B'+i+':'+last+i)
  r.merge()
  s.getRange('B'+i).values=[[t]]
  r.format=i===2?{fill:'#14324A',font:{bold:true,color:'#FFFFFF',size:15},rowHeight:30}:{fill:'#EAF2F6',font:{color:'#1B4957',size:10},rowHeight:32,wrapText:true}
 }
 const header=s.getRange('B5:'+last+'5')
 header.values=[h];header.format={fill:'#157168',font:{color:'#FFFFFF',bold:true,size:10},rowHeight:24}
 const body=s.getRange('B6:'+last+end)
 body.format={font:{size:10,color:'#19354C'},rowHeight:20}
 body.values=rows
 for (const [j,key] of h.entries()){
  s.getCell(4,j+1).format.columnWidthPx=tab.widths[j]
  const col=letters[j+1],range=s.getRange(col+'6:'+col+end)
  if(j===0)range.format.fill='#EDF4F6'
  if(rows.some(row=>typeof row[j]==='number'&&!Number.isInteger(row[j])))range.setNumberFormat(key.includes('kN')?'#,##0.00':'0.00000')
 }
 if(tab.key==='Takeoff'){
  let a=s.getRange('G6:H'+end)
  a.formulas=rows.map((r,k)=>['=D'+(k+6)+'*E'+(k+6),'=F'+(k+6)+'-G'+(k+6)])
  a.setNumberFormat('#,##0.0000');a.format.fill='#EEF7EE'
 }
 if(tab.key==='Overview'){
  let a=s.getRange('H6:I'+end)
  a.formulas=rows.map((r,k)=>['=E'+(k+6)+'/D'+(k+6),'=G'+(k+6)+'/D'+(k+6)])
  a.setNumberFormat('0.00%');a.format.fill='#EEF7EE'
  for(const [idx,t] of ['Receiver weight includes keys. Adding the keys to the receiver total a second time would overstate the model mass.','Consult Takeoff for weights, P36 and Studs for the web, and Supplier for missing fabrication data.','Design on hold. The model includes receiver weight. Contact, slip and the proposed steel load path need verification.'].entries()){
    const n=idx+11,r=s.getRange('B'+n+':I'+n)
    r.merge();s.getRange('B'+n).values=[[t]]
    r.format={fill:idx===2?'#FFEEDC':'#EDF4F6',font:{size:10,color:'#14324A'},rowHeight:25,wrapText:true}
  }
 }
 if(tab.key==='Supplier'){s.getRange('F6:K'+end).format.fill='#FFF4D6';body.format.wrapText=true;body.format.rowHeight=32}
 s.freezePanes.freezeRows(5)
}
const pic=await wb.render({sheetName:'Overview',range:'A1:I14',scale:.86,format:'png'})
await fs.writeFile(file('Overview.png'),new Uint8Array(await pic.arrayBuffer()))
await(await SpreadsheetFile.exportXlsx(wb)).save(file('ConnectionReview.xlsx'))

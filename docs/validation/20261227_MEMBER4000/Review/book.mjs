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

 if(tab.key==='Overview'){
  const a=s.getRange('J6:K'+end)
  a.formulas=rows.map((r,k)=>['=D'+(k+6)+'-C'+(k+6),'=MAX(H'+(k+6)+':I'+(k+6)+')/2.5'])
  a.setNumberFormat('0.00E+00');a.format.fill='#E6F2ED'
  s.getRange('K6:K'+end).setNumberFormat('0.00%')
  for(const [idx,t] of ['Green cells calculate Rz minus applied gravity and the larger ULS drift as a fraction of 2.5%. Rounded values can hide residuals.','Gravity includes roof live load. Seismic weight excludes roof live load. Device mass is provisional. No separate receiver or stud weights.','Member sizing only. The short earthquake tests establish startup. FVD qualification and final reinforcement remain open.'].entries()){
    const n=idx+14,r=s.getRange('B'+n+':K'+n)
    r.merge();s.getRange('B'+n).values=[[t]]
    r.format={fill:idx===2?'#FFEEDC':'#EDF4F6',font:{size:10,color:'#14324A'},rowHeight:24,wrapText:true}
  }
 }
 if(tab.key==='Periods'){
  let a=s.getRange('H6:H'+end)
  a.formulas=rows.map((r,k)=>['=MIN(1.25*E'+(k+6)+',G'+(k+6)+')'])
  a.setNumberFormat('0.00000');a.format.fill='#E6F2ED'
 }
 if(tab.key==='Forces')s.getRange('J6:J'+end).setNumberFormat('0.00E+00')
 if(tab.key==='Sensitivity')s.getRange('F6:I'+end).setNumberFormat('0.00000E+00')
 if(tab.key==='Startup')s.getRange('J6:J'+end).setNumberFormat('0.00E+00')
 s.freezePanes.freezeRows(5)
}
const pic=await wb.render({sheetName:'Overview',range:'A1:K16',scale:.74,format:'png'})
await fs.writeFile(file('Overview.png'),new Uint8Array(await pic.arrayBuffer()))
await(await SpreadsheetFile.exportXlsx(wb)).save(file('Member4000.xlsx'))

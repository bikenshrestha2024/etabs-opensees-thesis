import {Workbook,SpreadsheetFile} from '@oai/artifact-tool'
import fs from 'node:fs/promises'
import path from 'node:path'
const file=s=>path.join(process.env.BOOK,s),tabs=JSON.parse(await fs.readFile(file('schedule_input.json'),'utf8'))
const wb=Workbook.create()
const letters='ABCDEFGHIJKLMNOPQRSTUVWXYZ'
for (const [i,tab] of tabs.entries()){
 const s=wb.worksheets.add(tab.key),d=tab.data,h=tab.h
 if(i===2)h.push('X sum %','Y sum %')
 const last=letters[h.length],end=d.length+5
 s.showGridLines=false
 s.getRange('A1').format.columnWidth=2.5
 s.getRange('B2:'+last+'2').merge()
 s.getRange('B2').values=[[tab.title]]
 s.getRange('B2:'+last+'2').format={fill:'#14324A',font:{bold:true,color:'#FFFFFF',size:15},rowHeight:29}
 s.getRange('B3:'+last+'3').merge()
 s.getRange('B3').values=[[tab.note]]
 s.getRange('B3:'+last+'3').format={font:{color:'#1B4957',size:10},rowHeight:25,wrapText:true}
 const header=s.getRange('B5:'+last+'5')
 header.values=[h];header.format={fill:'#16766F',font:{color:'#FFFFFF',bold:true,size:10},rowHeight:22}
 const body=s.getRange('B6:'+last+end)
 body.format={font:{size:10,color:'#19354C'},rowHeight:17}
 s.getRange('B6:'+letters[d[0].length]+end).values=d
 for(const [j,key]of h.entries()){
  let width=Math.max(85,key.length*8+25)
  if(key==='Result')width=230
  else if(i===9)width=j===0?210:875
  else if(['Opening','Pier','Case','Hierarchy','End bars','Web','Horizontal'].includes(key))width=key==='Case'?385:223
  s.getCell(4,j+1).format.columnWidthPx=width
  const range=s.getRange(letters[j+1]+'6:'+letters[j+1]+end)
  if(j===0||key==='Upper links')range.format.fill=key==='Upper links'?'#FFF1DB':'#EDF4F6'
  if(d.some(row=>typeof row[j]==='number'&&!Number.isInteger(row[j])))range.setNumberFormat(key.includes('kN')?'#,##0.0':'0.00000')
 }
 if(i===2){
   s.getRange('M6:N'+end).formulas=d.map((r,k)=>['=SUM(F'+(k+6)+':H'+(k+6)+')','=SUM(J'+(k+6)+':L'+(k+6)+')'])
   s.getRange('M6:N'+end).setNumberFormat('0.000')
 }
 s.freezePanes.freezeRows(5)
}
const pic=await wb.render({sheetName:'Overview',range:'A1:R14',scale:.77,format:'png'})
await fs.writeFile(file('system_sheet.png'),new Uint8Array(await pic.arrayBuffer()))
await(await SpreadsheetFile.exportXlsx(wb)).save(file('System.xlsx'))

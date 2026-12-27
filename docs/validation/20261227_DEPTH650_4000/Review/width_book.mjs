import fs from 'node:fs/promises'
import assert from 'node:assert/strict'
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool'
const d=JSON.parse(await fs.readFile('data.json','utf8'))
const wb=Workbook.create(), abc='ABCDEFGHIJKLMNOPQRSTUVWXYZ'
const names=['Summary','Levels','Revisions',...(d.response.length?['Response']:[]),'Spans','Contacts']
const pages=Object.fromEntries(names.map(k=>[k,wb.worksheets.add(k)]))
const navy='#233B50', blue='#336B87', pale='#E4EFF4', ink='#182B39', gray='#F2F2F2'
const border={style:'thin',color:'#ADC7D4'}
const integer='#,##0', decimal='#,##0.00', frac='0.00%', six='0.000000'
const font=(color=ink,bold=false,italic=false,size=10)=>({name:'Helvetica Neue',size,color,bold,italic})
const get=(s,a)=>s.getRange(a)
const put=(s,a,v)=>{get(s,a).values=[[v]]}
const formula=(s,a,f)=>{get(s,a).formulas=[[f]]}
const fmt=(s,a,format)=>{let v=get(s,a);v.setNumberFormat(format);v.format.horizontalAlignment='right'}
function sheet(name,title,widths,lastRow){
 const s=pages[name], end=abc[widths.length]
 s.showGridLines=false
 if (name==='Summary') s.tabColor=navy
 if (name==='Levels'||name==='Response') s.tabColor=blue
 const body=get(s,'A2:'+end+lastRow)
 body.format.font=font()
 body.format.verticalAlignment='center'
 get(s,'B5:'+end+lastRow).format.rowHeight=14
 widths.forEach((width,i)=>get(s,abc[i+1]+'2').format.columnWidth=width)
 get(s,'A1').format.columnWidth=2.83203125
 let titleRow=get(s,'B2:'+end+2)
 titleRow.format.borders={bottom:border}
 titleRow.format.rowHeight=22
 let page=get(s,'B2')
 page.values=[[title]]
 page.format.font=font(navy,true,false,14)
 page.format.horizontalAlignment='left'
 put(s,'B3',name)
 get(s,'B3').format.font=font(blue,true)
 get(s,'B4').format.rowHeight=6
 if (name!=='Summary') {
  s.freezePanes.freezeRows(7)
  s.freezePanes.freezeColumns(['Contacts','Response'].includes(name)?4:3)
 }
 return s
}
function header(s,row,h){
 const r=get(s,'B'+row+':'+abc[h.length]+row)
 r.values=[h]
 r.format.fill=gray
 r.format.font=font(navy,true)
 r.format.horizontalAlignment='center'
 r.format.verticalAlignment='center'
 r.format.rowHeight=14
}
function note(s,row,text,warning=false){
 put(s,'B'+row,text)
 get(s,'B'+row).format.font=warning ? font('#83460B',true) : font(blue,false,true)
}
function band(s,row,end,text){
 let r=get(s,'B'+row+':'+end+row)
 r.format.fill=pale
 r.format.borders={preset:'outside',...border}
 r.format.font=font(navy,true)
 put(s,'B'+row,text)
 put(s,'A'+row,'x')
 get(s,'A'+row).format.font=font('#B2C5CF')
 get(s,'B'+(row+1)).format.rowHeight=6
}
function body(s,data){
 const end=data.length+7
 get(s,'B8:'+abc[data[0].length]+end).values=data
 get(s,'B8:B'+end).format.fill='#F0F5F8'
}
function columns(s,last,groups){
 for (const [cols,code] of groups) for (const c of cols) fmt(s,c+'8:'+c+last,code)
}
function flag(s,range,expression,critical=true){
 const fill=critical?'#FCE0D6':'#E8F1F7'
 get(s,range).conditionalFormats.addCustom(expression,{fill,font:{color:critical?'#92330B':navy,bold:true}})
}
const lev=sheet('Levels','Beam widths, depths and elevations by level',[10,21,7,7,7,7,7,7,8,7,9,11,8,14,11,11,10],36)
note(lev,5,'FloorWidths.csv counts each beam once. Both means wider with an in-plane end or apex. Widths are in mm. Deep counts 1,150 mm beams.')
note(lev,6,'Storey height follows the model configuration. Elevation is measured from the base. Levels 13 and 25 are 3.80 m above the level below.')
header(lev,7,['Level','Location','650','700','750','800','850','900','1,100','All','Wider','In plane','Both','Beam kN','Storey m','Elev. m','Deep'])
get(lev,'B8:J32').values=d.floors.map(r=>r.slice(0,9))
get(lev,'M8:P32').values=d.floors.map(r=>r.slice(9,13))
get(lev,'Q8:Q32').formulas=d.floors.map((_,i)=>['=SUM(P$8:P'+(i+8)+')'])
get(lev,'R8:R32').values=d.floors.map(r=>[r[13]])
get(lev,'K8:L32').formulas=d.floors.map((_,i)=>['=SUM(D'+(i+8)+':J'+(i+8)+')','=SUM(E'+(i+8)+':J'+(i+8)+')'])
put(lev,'B33','Total')
get(lev,'D33:P33').formulas=[[...'DEFGHIJKLMNOP'].map(c=>'=SUM('+c+'8:'+c+'32)')]
formula(lev,'R33','=SUM(R8:R32)')
get(lev,'B33:R33').format.fill=pale
get(lev,'B33:R33').format.borders={top:border}
get(lev,'B33:R33').format.font=font(navy,true)
columns(lev,33,[['BDEFGHIJKLMNR',integer],['OPQ',decimal]])
get(lev,'B8:B33').format.horizontalAlignment='left'
flag(lev,'E8:J32','E8>0',false)
flag(lev,'L8:L32','L8>0',false)
flag(lev,'R8:R32','R8>0',false)
put(lev,'B35','Levels with wider beams')
formula(lev,'L35','=COUNTIFS(L8:L32,">0")')
fmt(lev,'L35',integer)
const spans=sheet('Spans','Beam dimensions, end coordinates and self-weight',[13,13,11,16,16,15,19,12,12,12,12,15,17,17,19,19,16,17,17,17,17,15],757)
note(spans,5,'Locations.csv gives global coordinates in m and changes in kN from the uniform widths. In plane marks any end or apex in JointMap.csv.')
note(spans,6,'The weight length at a wall includes half its thickness. Face span excludes it. The depth limit is one quarter of the face span.')
header(spans,7,['Level','Beam','Axis','Width mm','Depth mm','In plane','Support','X1 m','Y1 m','X2 m','Y2 m','Face m','Weight m','Beam kN','vs 900 kN','vs 650 kN','Segments','Limit mm','Strong I m⁴','Weak I m⁴','J m⁴','Clear m'])
body(spans,d.spans)
put(spans,'P5','Clear m means storey height less the beam depth, before finishes and services.')
get(spans,'P5').format.font=font(blue,false,true)
get(spans,'W8:W757').formulas=d.spans.map((_,i)=>['=INDEX(Levels!$P$8:$P$32,MATCH(B'+(8+i)+',Levels!$B$8:$B$32,0))-F'+(8+i)+'/1000'])
fmt(spans,'W8:W757',decimal)
flag(spans,'F8:F757','F8>1050',false)
flag(spans,'E8:F757','OR($E8>$F8,$F8>$S8)')
get(spans,'S8:S757').formulas=d.spans.map((_,i)=>['=M'+(8+i)+'*1000/4'])
columns(spans,757,[['BEFR',integer],['S','#,##0.0'],['IJKLMNOPQ',decimal],['TUV',six]])
flag(spans,'E8:E757','E8>650',false)
get(spans,'B8:B757').format.horizontalAlignment='left'
get(spans,'G8:G757').format.horizontalAlignment='center'
const joints=sheet('Contacts','Beam contacts with braces and damper legs',[14,13,14,12,16,16,18,26,26,18,25,25],431)
note(joints,5,'JointMap.csv lists shared nodes by layout. CHS denotes a tubular brace and FVD a viscous damper. Only beams with a contact appear.')
note(joints,6,'In-line and transverse columns list member IDs. End and apex indicate in-plane contact. A shared node alone does not verify force transfer.')
header(joints,7,['Layout','Level','Beam','Axis','Width mm','Depth mm','CHS role','CHS in line','CHS transverse','FVD role','FVD in line','FVD transverse'])
body(joints,d.contacts)
columns(joints,431,[['CFG',integer]])
flag(joints,'F8:F431','F8>650',false)
get(joints,'C8:C431').format.horizontalAlignment='left'
get(joints,'H8:H431').format.horizontalAlignment='center'
const ref=sheet('Revisions','Beams deepened at the outrigger on levels 12 and 13',[10,11,9,16,13,13,13,13,13,13,16,14],40)
note(ref,5,'Revisions.csv gives modelled sizes. NextScreen.csv and UpdateWarnings.csv give isolated span trials at the earlier 1,050 mm depth.')
note(ref,6,'The trial needed 1,000 mm on 12 spans and 950 mm on two. Fourteen more spans changed to keep a common depth along connected beams.')
header(ref,7,['Level','Beam','Axis','Support','Prior mm','Trial mm','New mm','Depth mm','Prior kN','New kN','Reason','Added kN'])
body(ref,d.revisions)
get(ref,'M8:M35').formulas=d.revisions.map((_,i)=>['=K'+(8+i)+'-J'+(8+i)])
put(ref,'B36','Total')
formula(ref,'C36','=COUNTA(C8:C35)')
for(const col of 'JKM') formula(ref,col+36,'=SUM('+col+'8:'+col+'35)')
get(ref,'B36:M36').format.fill=pale
get(ref,'B36:M36').format.font=font(navy,true)
get(ref,'B36:M36').format.borders={top:border}
columns(ref,36,[['BFGHI',integer],['JKM',decimal]])
get(ref,'B8:B36').format.horizontalAlignment='left'
get(ref,'L8:L35').format.horizontalAlignment='center'
get(ref,'C36').format.horizontalAlignment='left'
flag(ref,'G8:G35','G8>F8',false)
note(ref,38,'The trial combined the M0–M6 forces from the earlier selective model. Check longitudinal bar continuity across adjacent spans with the new forces.',true)
note(ref,39,'Both Locations.csv schedules supply the beam weights. Summary also includes the weight change from shortening two storeys.')
if (d.response.length){
 const rsp=sheet('Response','Revised beams under static and response spectrum loading',[12,10,8,10,11,13,15,14,13,15,14,11,13,13,13],38)
 note(rsp,5,'Comparison.csv gives static (ESM) and spectral (MRSM) drifts. Each spectral maximum covers three eccentricities. T1 is the first modal period.')
 note(rsp,6,'Mass is cumulative participation. CQC error is the relative difference between corrected support and inertia shears, expressed as a fraction.')
 header(rsp,7,['Layout','State','Axis','T1 s','Mass','ESM used s','ESM eligible','ESM kN','ESM drift','MRSM kN','MRSM drift','Limit','CQC error','ESM / limit','MRSM / limit'])
 body(rsp,d.response)
 get(rsp,'O8:P35').formulas=d.response.map((_,i)=>['=IFERROR(J'+(8+i)+'/M'+(8+i)+',"n.a.")','=IFERROR(L'+(8+i)+'/M'+(8+i)+',"n.a.")'])
 columns(rsp,35,[['EG','0.000'],['IK',integer],['FJMLOP',frac],['N','0.00E+00']])
 get(rsp,'H8:H35').format.horizontalAlignment='center'
 flag(rsp,'O8:P35','O8>1')
 note(rsp,37,'Where ESM eligibility is False, the static result is diagnostic only. Use the response spectrum result for the drift comparison.',true)
 note(rsp,38,'Spectral shear and drift are independent maxima. They can occur at different eccentricities.')
}
const s=sheet('Summary','Beam sizes across seven layouts of the 99.6 m building',[16,17,17,17,17,17,17,17,17],90)
band(s,5,'J','Typical beams measure 650 × 1,050 mm. Outrigger beams on levels 12 and 13 reach 1,150 mm deep.')
header(s,7,['Beams','650 mm','Wider','In plane','Both','Levels widened','Deep','Beam kN','650 mm share'])
get(s,'B8:I8').formulas=[['=Levels!K33','=Levels!D33','=Levels!L33','=Levels!M33','=Levels!N33','=Levels!L35','=Levels!R33','=Levels!O33']]
formula(s,'J8','=IFERROR(C8/B8,"n.a.")')
fmt(s,'B8:H8',integer);fmt(s,'I8',decimal);fmt(s,'J8',frac)
get(s,'B8:J8').format.font=font(navy,true)
get(s,'H8').format.fill=pale
note(s,9,'“Both” counts wider beams with an in-plane brace or damper in any layout. Beams 269 and 341 also widen for continuity.')
note(s,10,'The 28 deep beams are on levels 12 and 13. Storeys 13 and 25 are 3.80 m high. The other 23 are 4.00 m.')
note(s,11,d.response.length?'Annex B §6.2 ×2.75 on adjacent RC actions is a comparison only. No exemption or peak test is claimed.':'The seven-layout response comparison awaits the completed revised analyses. No earthquake peak tests are included.',true)
band(s,13,'J','Weight savings against uniform 900 × 1,050 mm beams and 4 m storeys')
get(s,'B14').format.rowHeight=14
get(s,'B15').format.rowHeight=6
note(s,14,'MassChange.csv compares D + L and active seismic weight W in kN. Savings are reference minus revised.')
put(s,'I14','Gravity m/s²')
put(s,'J14',9.81)
fmt(s,'J14','0.00')
header(s,16,['Layout','D + L ref.','D + L new','W ref.','W new','D + L saved','W saved','Mass saved t','W saved %'])
get(s,'B17:F23').values=d.masses
get(s,'G17:J23').formulas=d.masses.map((_,i)=>{
 const n=i+17
 return ['=C'+n+'-D'+n,'=E'+n+'-F'+n,'=H'+n+'/$J$14','=IFERROR(H'+n+'/E'+n+',"n.a.")']
})
fmt(s,'C17:I23',decimal);fmt(s,'J17:J23',frac)
get(s,'G17:J23').format.fill='#EFF5F8'
note(s,24,'D + L includes roof live load. W uses 30% of occupied live load and excludes roof live load and weight assigned to restrained base nodes.')
band(s,26,'H','Brace and damper legs at the outrigger (levels 12–13) and cap (levels 24–25)')
header(s,28,['Layout','Outrigger CHS','Outrigger FVD','Cap CHS','Cap FVD','Total CHS','Total FVD'])
get(s,'B29:F35').values=d.legs
get(s,'G29:H35').formulas=d.legs.map((_,i)=>['=SUM(C'+(29+i)+',E'+(29+i)+')','=SUM(D'+(29+i)+',F'+(29+i)+')'])
fmt(s,'C29:H35',integer)
get(s,'G29:H35').format.fill='#EFF5F8'
note(s,36,'TrussLocations.csv reports tubular braces (CHS) and viscous dampers (FVD). Contact rows describe geometry and can repeat a beam by layout.')
note(s,37,'Damper mass uses a host reserve. The model omits separate receiver and stud weights. The plate shares wall motion by assumption.')
note(s,38,'Window checks are numerical screens. Plate transfer, mesh sensitivity and final member detailing remain open.',true)
band(s,40,'I','Weight change by component in kN. Negative values reduce weight. The residual adds the signed change to the savings.')
header(s,42,['Layout','Beams','Columns','Walls','Legs and hosts','Net change','W saved','Residual'])
get(s,'B43:F49').values=d.changes
get(s,'G43:I49').formulas=d.changes.map((_,i)=>['=SUM(C'+(43+i)+':F'+(43+i)+')','=H'+(17+i),'=G'+(43+i)+'+H'+(43+i)])
fmt(s,'C43:H49',decimal)
fmt(s,'I43:I49','0.00E+00')
flag(s,'I43:I49','ABS(I43)>0.000001')
band(s,51,'J','Confined model schedule and per-device coefficient for the numerical study')
header(s,53,['Layout','CHS','FVD','Cd per unit','α','K (kN/m)','Beam spans','Columns','Coupling'])
get(s,'B54:J60').values=d.register
fmt(s,'C54:D60',integer);fmt(s,'E54:E60',integer);fmt(s,'F54:F60','0.0');fmt(s,'G54:G60',decimal);fmt(s,'H54:J60',integer)
get(s,'E54:G60').format.fill='#EFF5F8'
note(s,61,'Cd is in kN/(m/s)^α per damper. K is the effective series stiffness. Sources are Build/LegsM2M4M6.csv and Build/InstalledDesigns.csv.')
note(s,62,'M2, M4 and M6 use the nominated model. The device rating and physical qualification remain open.',true)
note(s,63,'All layouts use Fe550, M45, 225 piers and 1,150 confined end panels. Column counts are storey segments.')
band(s,64,'J','Bidirectional ULS windows in run order   ·   Build/QuickChecks.csv   ·   protocol 8211ac5af')
header(s,66,['Rank','Record','Direction','Part','Start s','End s','Layouts','Window s','Series s'])
get(s,'B67:H85').values=d.windows
get(s,'I67:J85').formulas=d.windows.map((_,i)=>['=G'+(67+i)+'-F'+(67+i),'=I'+(67+i)+'*H'+(67+i)])
fmt(s,'F67:G85','0.000');fmt(s,'I67:J86','0.000');fmt(s,'H67:H86',integer)
put(s,'B86','Planned')
for (const k of 'HIJ')formula(s,k+'86','=SUM('+k+'67:'+k+'85)')
get(s,'B86:J86').format.font=font(navy,true);get(s,'B86:J86').format.fill=pale
note(s,88,'Series seconds equal window length times the number of layouts. The 133 planned windows are separate from the full Northridge records.')
note(s,89,'XY and YX swap the two horizontal inputs. Each run applies both components simultaneously. Model step 0.0025 s, damping 2.5%.')
note(s,90,'These totals measure requested coverage. Numerical convergence and structural acceptance require separate checks.',true)
wb.recalculate()
assert.equal(get(s,'B8').values[0][0],750)
assert.equal(get(s,'H8').values[0][0],28)
console.log((await wb.inspect({kind:'table',sheetId:'Summary',range:'B7:J8',include:'values,formulas',tableMaxRows:2,tableMaxCols:9,maxChars:1200})).ndjson)
const errors=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:10},maxChars:1000})
console.log(errors.ndjson)
for(const [name,range] of Object.entries({Summary:'A1:J90',Levels:'A1:R35',Revisions:'A1:M39',Response:'A1:P16',Spans:'A1:W13',Contacts:'A1:M13'})){
 if(!pages[name])continue
 const preview=await wb.render({sheetName:name,range,scale:1,format:'png'})
 await fs.writeFile(name+'.png',new Uint8Array(await preview.arrayBuffer()))
}
const xlsx=await SpreadsheetFile.exportXlsx(wb)
await xlsx.save(d.path)

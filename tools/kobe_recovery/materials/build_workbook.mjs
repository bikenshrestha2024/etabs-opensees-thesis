// Build the review workbook from one material register. Run finish_workbook.py afterwards.
import fs from 'node:fs/promises';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {join,dirname} from 'node:path';
const require=createRequire(import.meta.url);
const path=require.resolve('@oai/artifact-tool',{paths:[dirname(process.execPath),process.cwd()]});
const {Workbook,SpreadsheetFile}=await import(pathToFileURL(path));
const root=process.argv[2],dir=join(root,'outputs','M6_Research','proof');
await fs.mkdir(dir,{recursive:true});
const source=JSON.parse(await fs.readFile(join(root,'Materials.json'),'utf8'));
const {rows,references,tables,id}=source,wb=Workbook.create(),layout=[];
const navy='#19364B',teal='#006D66',pale='#ECF6F4',amber='#9D420F',ink='#223E53';
const font=(color=ink,bold=false,size=10)=>({name:'Calibri',size,bold,color});
const rng=(s,r,c,h=1,w=1)=>s.getRangeByIndexes(r-1,c-1,h,w);
function band(s,r,c,n,txt,color,bg,size){
 let range=rng(s,r,c,1,n);
 if(n>1)range.merge();
 rng(s,r,c).values=[[txt]];
 range.format.fill=bg;
 range.format.font=font(color,true,size);
 range.format.rowHeight=size+13;
}
const fit=(s,i,width)=>rng(s,1,i).format.columnWidth=width;
function setup(name,widths,h){
 const s=wb.worksheets.add(name);
 s.showGridLines=false;
 const body=rng(s,1,1,h,widths.length);
 body.format.font=font();
 body.format.verticalAlignment='center';
 widths.forEach((v,i)=>fit(s,i+1,v));
 return s;
}
const cover=setup('Review',[28,19,18,19,22,27],27);
layout.push({name:'Review',width:6,count:0});
const decode=v=>Array.isArray(v)?v.join(', '):v??null;
function rowLines(v,w){
 if(typeof v!='string')return 1;
 let lines=1,len=0,limit=Math.max(5,Math.floor(w*0.95)-3);
 for(const word of v.split(/\s+/)){
  if(len && len+word.length>limit){lines++;len=0}
  len+=word.length+1;
  while(len>limit){len-=limit;lines++}
 }
 return lines;
}
const titles={
 Sensitivity:'Which variables changed and which still need evidence',
 Kobe:'Direct XY and YX at 3.45 s of 40.94 s',
 Links:'All 40 devices and signed peaks through 3.45 s',
 'Pier cost':'Wall cut timing through 2.20 s',
 'Wall tests':'Projected motion on three wall cuts',
 'Joint tests':'Reversals on the connected storey 13 cut',
 'Core fits':'Diagnostic fits for the seven confined families',
 Openings:'Coupling beams at the 100 wall openings',
 Cages:'Boundary zone assumptions by wall and storey',
 Panels:'Assignment of boundary panels to source walls',
 Files:'Input identity and evidence for this edition'
};
const notes={
 Sensitivity:'A spread across locations differs from an intentional test. Untested inputs have no defensible numerical interval yet.',
 Kobe:'Peaks occur at different instants. Retry counts cover 2.45–3.45 s. Work includes elastic storage. Free values measure equation imbalance.',
 Links:'Actual bay gives the native model location. Workbook bay preserves the earlier label. A matching tag identifies one link.',
 'Pier cost':'Four repeats of the same imposed history for each law. Speed is relative to Direct for the same cut.',
 'Wall tests':'Subdivision 2 halves the imposed step. Compare at common times. A rejected test stops at the last committed point.',
 'Joint tests':'The full local reversal lasts 1.60 s. Blank solve times indicate incomplete tests. Halving K adds series flexibility.',
 'Core fits':'Local monotonic fits only. Check every family against independent cyclic data before using a replacement.',
 Openings:'The steel reference model supplies demand. The isolated spring test checks implementation. Neither verifies reinforcement detailing.',
 Cages:'Assumed bar geometry and calculated confinement. Confirm reinforcement against drawings before selecting a capacity.',
 Panels:'A blank ultimate strain means it was unavailable. Do not infer zero strain capacity.',
 Files:'Paths start in Direct. Two parent levels lead to Load_Path. Hashes identify files without certifying engineering accuracy.'
};
function grid(name,title,subtitle,labels,widths,data,freeze=1){
 const w=labels.length,n=data.length;
 const s=setup(name,widths,n+4);
 const span=Math.min(w,Math.max(3,widths.findIndex((_,i)=>widths.slice(0,i+1).reduce((a,b)=>a+b,0)>=112)+1||w));
 band(s,1,1,span,title,'#FFFFFF',navy,15);
 band(s,2,1,span,subtitle,teal,pale,10);
 rng(s,2,1,1,span).format.wrapText=true;rng(s,2,1).format.rowHeight=38;
 const head=rng(s,4,1,1,w);
 head.values=[labels];head.format.fill=teal;head.format.font=font('#FFFFFF',true);
 head.format.wrapText=true;head.format.rowHeight=45;
 const area=rng(s,5,1,n,w);
 area.values=data;area.format.wrapText=true;area.format.rowHeight=23;
 rng(s,5,1,n).format.font=font(teal,true);
 rng(s,5,1,n).format.fill=pale;
 if(!['Panels','Cages','Openings'].includes(name)){
  data.forEach((line,i)=>{
   const lines=Math.max(...line.map((v,k)=>rowLines(v,widths[k])));
   if(lines>1)rng(s,i+5,1).format.rowHeight=Math.min(400,lines*15+10);
  });
 }
 for(let i=0;i<w;i++){
  const values=data.map(line=>line[i]).filter(v=>typeof v==='number');
  if(values.length===0)continue;
  const dp=values.some(v=>!Number.isInteger(v));
  const f=dp?'#,##0.0#########;[Red](#,##0.0#########);0':'0';
  rng(s,5,i+1,n).setNumberFormat(f);
  data.forEach((line,r)=>{
   let v=line[i];
   if(typeof v==='number' && v!==0 && Math.abs(v)<0.00001)
    rng(s,5+r,1+i).setNumberFormat('0.000000E+00');
  });
 }
 s.freezePanes.freezeRows(4);
 layout.push({name,width:w,count:n,freeze});
 return s;
}
const values=(rows,keys)=>rows.map(r=>keys.map(k=>decode(r[k])));
const p=grid('Parameters','Materials, model properties and run controls','Look up the ID on Basis for origin and impact. Sources gives the precise locator, limitations and URL. Status distinguishes active, assumed and test values.',
 ['ID','Component','Model','Parameter','Value','Unit','Status','Sensitivity evidence','Source IDs'],[11,27,27,32,24,17,25,38,20],
 values(rows,['id','group','model','parameter','value','unit','status','sensitivity','refs']));
rows.forEach((r,i)=>{
 if(r.status==='Missing'||r.id==='W233')rng(p,i+5,1,1,9).format.fill='#FCE8D7';
 if(typeof r.value==='number')rng(p,i+5,5).format.font=font(r.status.startsWith('Active')?'#165387':ink,true);
});
grid('Basis','Origin, derivation and influence','Read with Parameters. Local source paths refer to the archived M6 model, its builders or its trial results.',
 ['ID','Selection or derivation','Effect on response','File, key or code location'],[11,59,58,64],
 values(rows,['id','basis','impact','source']));
grid('Sources','Sources and limits on transfer','An em dash means no verified DOI. The locator identifies the material used. Internal records and online commands may have no page, table or figure.',
 ['ID','Author or institution','Year','Title','Publication','Location','Use and limits','DOI','Publisher or document'],[11,35,14,49,34,51,54,36,49],
 values(references,['id','authors','year','title','venue','locator','use','doi','url']));
for(const [name,t] of Object.entries(tables)){
 const fields=Object.keys(t[0]);
 const lines=values(t,fields);
 const widths=({Sensitivity:[25,27,53,26,56],Files:[74,79]})[name]||
  fields.map((f,i)=>Math.max(21,Math.min(47,Math.max(f.length*.8,...lines.map(line=>typeof line[i]==='string'?line[i].length+3:0)))));
 grid(name,titles[name],notes[name],fields.map(f=>f.replaceAll('_',' ')),widths,lines,2)
}
band(cover,1,1,6,'M6    /    Material evidence and numerical checks','#FFFFFF',navy,17);
band(cover,2,1,6,'Kobe XY and YX    ·    20 December 2026    ·    3.45 s of 40.94 s    ·    Research checkpoint',teal,pale,11);
band(cover,4,1,6,'The active web peaks above the project target in simulated compression. Keep Direct as a comparison run.',amber,'#FFF0DE',11);
function line(n,items,bg=false){
 let range=rng(cover,n,1,1,6);range.values=[items];range.format.rowHeight=30;range.format.wrapText=true;
 range.format.fill=bg?teal:pale;range.format.font=bg?font('#FFFFFF',true):font(ink,true)
}
function formula(n,c,expr,format){
 const el=rng(cover,n,c);
 el.formulas=[['='+expr]];el.setNumberFormat(format);
}
line(6,['Web concrete','Input, MPa','Peak, MPa','Target, MPa','Peak deviation','Peak strain magnitude'],true);
const param=code=>'Parameters!E'+(5+rows.findIndex(x=>x.id===code));
for(const [n,law,inpt,peak,strain] of [[7,'Direct','W024','W233','W234'],[8,'Fitted trial','W238','W235','W236']]){
 line(n,[law,null,null,null,null,null]);
 for(const [j,expr] of [param(inpt),param(peak),param('W237'),'C'+n+'/D'+n+'-1',param(strain)].entries())
  formula(n,2+j,expr,['0.000','0.000','0.000','0.00%','0.000000'][j]);
}
band(cover,10,1,6,'Direct tower    /    Signed component peaks through the common checkpoint','#FFFFFF',navy,12);
line(11,['Orientation','Roof X, mm','Roof Y, mm','Drift X, %','Drift Y, %','Retries in window'],true);
for(const n of [12,13]){
 line(n,[n===12?'XY':'YX',null,null,null,null,null]);
 ['O','P','Q','R','D'].forEach((c,i)=>formula(n,i+2,'Kobe!'+c+(n-7),['0.00','0.00','0.0000','0.0000','0'][i]));
}
band(cover,15,1,6,'Coverage    /    Filter each sheet by ID or component','#FFFFFF',navy,12);
line(16,['Parameters','References','Openings','Source walls','Panels','Damper links'],true);
line(17,[null,null,null,null,null,null]);
['Parameters','Sources','Openings','Cages','Panels','Links'].forEach((s,i)=>formula(17,i+1,'COUNTA('+s+'!A5:A'+(4+layout.find(v=>v.name===s).count)+')','0'));
for(const [i,label,msg] of [
 [19,'Parameters and Basis','Trace a value to its source, assumption, conversion and physical influence. Orange marks a gap or anomaly.'],
 [20,'Sensitivity','Compare tested ranges with assigned values. Joint tests and Wall tests include incomplete runs.'],
 [21,'Kobe and Links','Read forces, drifts and displacements at the same cutoff. Global response loops alone cannot prove yielding.'],
 [22,'Sources and Files','Use the source ID and locator to find the basis. File hashes identify the private receipts.'],
 [23,'Qualification','Check reinforcement, restraint, cyclic tests, timestep convergence and equilibrium before a new tower run.']
]){
 band(cover,i,1,1,label,teal,pale,10);band(cover,i,2,5,msg,ink,'#F6F9FB',10);
 rng(cover,i,1,1,6).format.wrapText=true;rng(cover,i,1).format.rowHeight=36;
}
band(cover,25,1,6,'Snapshot    /    '+id,ink,pale,9);
await fs.writeFile(join(dir,'layout.json'),JSON.stringify({id,layout}));
await (await SpreadsheetFile.exportXlsx(wb)).save(join(dir,'source.xlsx'));
for(const [sheetName,range] of [['Review','A1:F25'],['Parameters','A4:I11'],['Basis','A4:D9'],['Sources','A4:G7']]){
 const png=await wb.render({sheetName,range,scale:1,format:'png'});
 await fs.writeFile(join(dir,sheetName+'.png'),new Uint8Array(await png.arrayBuffer()));
}

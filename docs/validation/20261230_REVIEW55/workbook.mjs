// Review 55. [REF docs/source/docs/validation/20261230_REVIEW55/workbook.mjs.md]
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';
import {join,resolve} from 'node:path';
import {homedir} from 'node:os';
import assert from 'node:assert/strict';
const dir=resolve(process.argv[2]||'../outputs/Study55/Review');
const deps=process.env.CODEX_DEPENDENCIES||join(homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies');
const {Workbook,SpreadsheetFile}=await import(pathToFileURL(join(deps,'node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const script='import csv,json,sys\nwith open(sys.argv[1],encoding="utf-8-sig",newline="") as f: print(json.dumps(list(csv.DictReader(f))))';
const read=k=>JSON.parse(execFileSync(join(deps,'python/python.exe'),['-B','-X','utf8','-c',script,join(dir,k+'.csv')],{encoding:'utf8',maxBuffer:8*1024*1024}));
const book=Workbook.create(), navy='#19374E', teal='#09685F', mint='#E3F4EF', amber='#FFEAC0';
const col=i=>String.fromCharCode(66+i), get=(s,a)=>s.getRange(a), put=(s,a,x)=>get(s,a).values=[[x]];
const num=(s,a,fmt)=>get(s,a).setNumberFormat(fmt);
const calc=(s,a,f)=>get(s,a).formulas=[['='+f]];
const bold=(color,size=10)=>({name:'Calibri',size,bold:true,color});
function banner(s,n,i,label,dark=false){
 const r=get(s,'B'+i+':'+col(n-1)+i);r.merge();r.values=[[label]];
 r.format.fill=dark?navy:mint;r.format.font=bold(dark?'#FFFFFF':teal,dark?14:10);
 r.format.rowHeight=dark?29:23;
}
function create(name,title,widths,count){
 const s=book.worksheets.add(name);s.showGridLines=false;
 const r=get(s,'B2:'+col(widths.length-1)+count);
 r.format.font={name:'Calibri',size:10,color:navy};r.format.rowHeight=19;r.format.verticalAlignment='center';
 get(s,'A1').format.columnWidth=2;
 widths.forEach((w,i)=>get(s,col(i)+'2').format.columnWidth=w);
 banner(s,widths.length,2,title,true);return s;
}
function header(s,row,names){
 const r=get(s,'B'+row+':'+col(names.length-1)+row); r.values=[names];
 r.format.fill='#DCE8EF';r.format.font=bold(navy);r.format.wrapText=true;r.format.rowHeight=32;
}
function table(name,title,source,note,fields,wrap=false){
 const rows=read(source),n=fields.length;
 const s=create(name,title,fields.map(f=>f[2]),rows.length+6);
 banner(s,n,3,note);banner(s,n,4,'Source    '+source.split('/').at(-1)+'.csv');
 header(s,6,fields.map(f=>f[1]));
 const r=get(s,'B7:'+col(n-1)+(6+rows.length));
 r.values=rows.map(row=>fields.map(([k,,,fmt])=>{
   assert.ok(k in row,k);if(row[k]==='')return null;
   if(!fmt)return row[k];assert.ok(Number.isFinite(+row[k]));return +row[k];
 }));
 if(wrap){r.format.wrapText=true;r.format.rowHeight=46;}
 fields.forEach((f,j)=>{if(f[3])num(s,col(j)+'7:'+col(j)+(rows.length+6),f[3]);});

 s.freezePanes.freezeRows(6);s.freezePanes.freezeColumns(3);return s;
}
const dec='#,##0.00',ratio='0.000000',sec='0.0000',whole='0',pct='0.00%';


import {readFileSync,writeFileSync} from 'node:fs';

const tab=(name,title,file,note,spec,wrap=false)=>table(name,title,file,note,
 spec.split('|').map(a=>{const [key,h,w,fmt]=a.split(':');return [key,h,+w,({r:ratio,d:dec,n:whole,t:sec})[fmt]];}),wrap);

const s=tab('Decision','55    /    Transfer within 1,920 mm    •    Hold the revised assignments','Decision55',
 '48 P36 windows, 9 revised windows and 2 EA1 sensitivities. Section comparisons use the saved forces. No building run started.',
 'id:ID:7|member:Member:22|level:Storeys:12|option:Candidate in mm:39|check:What governs:46|status:Result:14',true);
get(s,'B7:G19').format.rowHeight=31;
read('Decision55').forEach((x,i)=>{get(s,'G'+(7+i)).format.fill=['EXCEEDS','HOLD'].includes(x.status)?'#FADBD4':x.status==='SCREEN'?'#E4EFF6':amber;});
banner(s,6,20,'SCREEN applies only to the listed calculation. OPEN or CONCEPT requires more evidence. EXCEEDS and HOLD prevent adoption.');
const refs=[
 ['R1','Ordinary RC','MAX(Floors!F7:F31)','S11 • beam 389','Equivalent shear and torsion',.999342],
 ['R2','Receiver RC','MAX(Floors!H7:H31)','S13 • beam 423','Larger brace, no residual compression',1.737394],
 ['C','Column transverse','MAX(Floors!I7:I31)','S13 • 129 and 149','Excludes the new steel receiver joints',.90416],
 ['H2','Header requirement','MAX(Header!I7:I31)','Saved in-plane forces','Elastic field and face envelope',.942719],
 ['W1','Composite wall','MAX(Walls!J7:J31)','Ideal redistribution','Combined axial, bending and shear',.752446],
 ['W1','Retained RC shear','MAX(Walls!H7:H31)','S2 • M2 Loma Prieta XY','RC force split still exceeds ceiling',1.46863],
 ['W2','Adverse plate','MAX(Walls!G7:G31)','Steel only','335 MPa with actions increased by 5%',.97564]];
header(s,22,['Ref','Ratio','Maximum','Location or assumption','Interpretation','Limit']);
refs.forEach(([id,k,f,l,m],i)=>{
 const a=23+i;
 get(s,'B'+a+':G'+a).values=[[id,k,null,l,m,1]];
 calc(s,'D'+a,f);num(s,'D'+a,'0.00000');
 get(s,'D'+a).format.fill=refs[i][5]>1?'#FADBD4':mint;
});
banner(s,6,31,'Review 54 holds the 600 traces and original histories. The new sizes have no measured force–deformation loops.');
tab('Floors','Frame    /    Summary of 750 beams and 450 columns','FrameFloors55','T1 uses retained compression. Zero uses CHS 482.6 × 21 with no residual compression. Read each separately.',
 'storey:S:7:n|beams:Beams:10:n|receivers:Receivers:11:n|wider:Wider:9:n|ordinary_peak:Ordinary D/C:13:r|receiver_peak:RC T1 D/C:13:r|zero_peak:RC zero D/C:14:r|column_vt:Column V + T:14:r|ash_use:Tie use:13:r|sizes:Beam sizes mm:61',true);
tab('Beams','Main beams    /    Reinforcement by member','FrameBeams55','All main beams are narrower than deep and at most 1,200 mm deep. Dimensions in mm. See FrameRestraint55 for extra tie lines.',
 'storey:S:7:n|beam:Beam:9:n|receiver:Recv 1:8:n|width_mm:Width:9:n|depth_mm:Depth:10:n|bars_per_face:Bars per face:10:n|bar_mm:Dia:7:n|bars_per_layer:Layers:13|side_each:Side bars:9:n|side_mm:Side dia:9:n|link_mm:Tie dia:8:n|pitch_mm:Pitch:8:n|legs:Legs:7:n|cover_mm:Cover:9:n|clear_mm:Clear:9:d|peak:T1 D/C:11:r|zero_peak:Zero D/C:11:r|cage:Cage:10');
tab('Columns','Columns    /    Recalculated transverse reinforcement','FrameColumns55','Axial and biaxial checks carry over from Review 54. Ties use Fe550 with stress credit limited to 415 MPa.',
 'storey:S:7:n|column:ID:9:n|size_mm:Size mm:11:n|fck_MPa:MPa:9:n|bars:Bars:9:n|bar_mm:Dia:8:n|cover_mm:Cover:9:n|link_mm:Tie dia:9:n|legs_each:Legs:8:n|pitch_mm:Pitch:9:n|lines_each:Lines per axis:23|clear_mm:Clear:10:d|ash_use:Tie use:12:r|Ve_kN:V eq kN:13:d|vt_use:V + T:12:r');
tab('Walls','Composite wall    /    Retained RC split and ideal redistribution','WallLevels55','The plate and wall comparisons are separate. Concurrent background forces at the coupling seats are unknown.',
 'storey:S:7:n|plate_mm:Plate mm:10:n|fck_MPa:MPa:9:n|added_kN_floor:Added kN:13:d|new_plate:Plate:12:r|plate_stress:Adverse steel:13:r|new_rc_shear:RC shear:12:r|rc_NM:RC N–M:12:r|NMV:Ideal N–M–V:14:r|NMV_stress:Adverse:12:r|comp_end:End zone:12:r|end_stress:Adverse end:12:r|transfer_kN:Shear to shift kN:14:d|shear_job:RC shear source:60');
tab('Wall bars','Wall leaves    /    Two independent boundary cages','WallCages55','Dimensions in mm. Ø22 vertical at 100 and Ø20 horizontal at 75 each face. No tie passes through the central plate.',
 'storey:S:7:n|length_mm:Pier:9:n|zone_mm:End:9:n|plate_mm:Plate:8:n|leaf_mm:Leaf:9:d|bars_per_end:Bars per end:10:n|end_bar_mm:Dia:8:n|end_net_pct:Net %:10:d|tie_mm:Link:8:n|tie_pitch_mm:Pitch:8:n|tie_width_mm:Width:9:n|tie_depth_mm:Depth:10:d|cover_mm:Cover:9:n|group_gap_mm:Group gap:10:d|vertical_gap_mm:V gap:10:d|Ash_use:Tie use:12:r');
tab('Header','Continuous steel header    /    600 × 1,500 mm envelope','HeaderLevels55','Plate stress bounds only. The mechanism case exceeds the jamb target. No credit for encasement, bearing or simultaneous RC action.',
 'storey:S:7:n|header_mm:Span mm:10:n|jamb_mm:Jamb mm:11:n|V_kN:V kN:12:d|N_kN:N kN:12:d|M_kNm:M kNm:13:d|required_mm:Bound mm:12:d|use:Saved ratio:13:r|edge_use:Edge alone:12:r|mechanism_kN:Yield kN:13:d|mech_jamb_use:Yield jamb:13:r|mech_edge_use:Yield edge:13:r|added_kN:Extra kN:12:d');
tab('Header bars','Header    /    Reinforcement inside each RC leaf','HeaderCages55','Clear span only. Each leaf has separate closed links. No anchorage or composite shear credit.',
 'storey:S:7:n|leaf_span_mm:Leaf mm:10:d|cover_mm:Cover:9:n|chord_each_leaf:Per leaf:39|chord_gap_mm:Min clear:12:d|side_each_face:Side steel:36|side_pitch_mm:Pitch:10:d|link_mm:Links:8:n|pitch_mm:Pitch:8:n|first_mm:First:9:n|outer_side_use:Side ratio:11:r');
tab('Reduced','Narrower steel plate    /    Plastic section and wall transfer','ReducedBlade55','A section ratio below one cannot clear the transfer check. 145 mm denotes the largest plate in the revised wall schedule.',
 'storey:S:7:n|yield_plate_mm:Span mm:10:n|plastic_use:Plastic:11:r|elastic_use:Elastic:11:r|amplifier:Factor:10:d|chord_kNm:Chord kNm:14:d|probable_kN:Shear kN:14:d|jamb_required_mm:Jamb mm:13:d|edge_required_mm:Edge mm:13:d|jamb_use:Jamb use:12:r|edge_use:Edge use:12:r|t145_use:At 145:12:r|fy_at145_MPa:Fy at 145 MPa:14:d');
tab('Diagonals','Diagonal RC    /    Three detailing cases and six coupling depths','DiagonalLevels55','Retained and Candidate use T1 trim. Revised includes stronger wall detailing. Width or confinement gaps invalidate the ratio.',
 'plan:Plate plan:14|storey:S:6:n|depth_mm:Depth:9:n|opening_mm:Clear:9:n|plate_mm:Plate:8:n|each_n:Each:8:n|db_mm:Dia:7:n|angle_deg:Angle °:10:d|hoop_mm:Link:7:n|pitch_mm:Pitch:8:n|seat_margin_mm:Seat margin:11:d|geometry:Fit:24|sample:Sample:11:r|independent:Bound:12:r|box_ratio:Floor box:12:r|weak_residual_floor_kNm:Weak kNm:13:d|side_M_reference_kNm:Ref kNm:12:d');
tab('Bearing','Conventional embedment    /    Grade by storey','BearingGrid55','H5 comparison. Full net width is an upper bound. Both alternatives ignore the obstruction from boundary hoops.',
 'storey:S:7:n|scenario:Width:19|plate_mm:Plate:10:n|fc_MPa:Cylinder MPa:12:d|bw_mm:Each leaf:11:d|bf_mm:Flange:11:d|peak_kN:V kN:13:d|expected_floor_kN:Expected kN:16:d|bearing_kN:Bearing kN:15:d|Le_mm:Length mm:14:d|ratio:Seat ratio:12:r|corridor:Free path:12');
tab('Steel pairs','Alternate links to new boundary posts    /    Section checks only','CompositeLinks','At 55% force share. Each option needs a different boundary. Passing an individual section does not resolve the transfer.',
 'option:Pair:10|d:Depth:10:n|b:Width:10:n|tw:Web:9:d|tf:Flange:10:d|expected_each_kN:Expected each kN:16:d|ULS_55:ULS:13:r|sample_55:Sampled:13:r|bound_55:Bound:13:r|over_55:Over:9:n|clear_3p8m_mm:Min clear mm:15:d|HD_web:Web:14');
tab('Windows','Wall histories    /    Nine revised building windows','WallWindows55','Each contains 375 cuts. These intervals are a subset of the 59 used for coupling forces.',
 'job:Job:57|states:States:10:n|old_plate:Old plate:11:r|new_plate:New plate:11:r|old_rc_shear:Old RC:11:r|new_rc_shear:RC shear:11:r|NMV:Ideal:12:r|comp_end:End:12:r|rc_shear_flags:RC shear flags:11:n|rc_end_flags:End flags:11:n');
tab('Sources','Sources    /    Technical basis and limitations','Sources55','The README files give the equations and the scope of each source. Local references are relative to the evidence package.',
 'reference:Source:27|section:Section:34|role:Use:46|url:Reference:78',true);
const fig=create('Profiles','Through the height    /    Ratios against a reference value of 1',[24,24,24,24,24,24],50);
for(const [file,start,name] of [['header',4,'Header stress field  •  yielding refers to a hypothetical double-curvature steel mechanism, not recorded yielding.'],['walls',26,'Wall response  •  retained RC forces exceed the limit below the idealized composite capacity.']]){
 banner(fig,6,start,name);
 fig.images.add({dataUrl:'data:image/png;base64,'+readFileSync(join(dir,'art',file+'.png')).toString('base64'),
   anchor:{from:{row:start+1,col:1},extent:{widthPx:930,heightPx:357}}});
}
book.recalculate();
const vals=get(s,'D23:D29').values.flat(); console.log(vals);
refs.forEach((row,j)=>assert.ok(Number.isFinite(vals[j])&&Math.abs(vals[j]-row[5])<.00001));
await (await SpreadsheetFile.exportXlsx(book)).save(join(dir,'Depth650_Review_55.xlsx'));
const png=await book.render({sheetName:'Decision',range:'A1:G31',scale:0.8,format:'png'});
writeFileSync(join(dir,'Decision.png'),new Uint8Array(await png.arrayBuffer()));

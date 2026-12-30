"""Create one read-only Studio comparison from the local audit folders."""
from member_pair import read,save,x,base,root
r45=root/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_45'
out=[]
def add(model,member,check,assigned,trial,b,p,basis,status='',layout='M5'):
    if not status:status='OVER' if float(p)>1 else 'WITHIN'
    out.append(dict(model=model,case=layout,member=member,check=check,assigned=assigned,trial=trial,baseline=b,proposed=p,status=status,basis=basis))
levels=read(base/'Levels.csv')
for plan in ['A','B','C']:
    for floor in ('13','25'):
        prior,now=[next(a for a in levels if a['trial']==v and a['storey']==floor) for v in ('Base',plan)]
        for k,key in [('beam_peak','Governing'),('shear_torsion','Shear and torsion'),('mechanism','Apex mechanism'),('tension','Tension'),('compression','Compression')]:
            beam=k not in ('tension','compression')
            add('Trial '+plan,'Beam' if beam else 'Brace','S'+floor+' '+key,
                'Original receivers' if beam else prior['section'],'1375 or 1400 wide' if beam else now['section'],prior[k],now[k],
                ('28 receivers. Gravity, ESM and MRSM forces held. Apex unbalance %.1f kN.'%float(now['apex_load_kN']) if beam else '56 braces. L5 M5 Kocaeli XY history divided by project design resistance.'))
    add('Trial '+plan,'System','Matched response','L5R40','Separate geometry' if plan!='C'else 'Rejected option','','','Fresh gravity, modal, elastic and nonlinear results unavailable.','PENDING'if plan!='C'else 'REFERENCE')
old,*rest=read(x/'Wall/Alternatives.csv')
for row in rest:
    for k,m,c in [('RC_max','Shear wall','Net RC stress'),('NMV_max','Steel plate','Axial, bending, shear'),('plate_V_ratio_max','Steel plate','In-plane shear')]:
        add(row['option'],m,c,'L5R40',row['option'],old[k],row[k],'375 signed cuts. Frozen force comparison. '+row['RC_flags']+' RC and '+row['NMV_flags']+' steel interaction flags. '+row['mesh_open']+' open mesh checks.')
b,c=read(x/'Columns/Summary.csv')
for k,check,basis in [('peak_PMM','Biaxial interaction','376 of 3161 clocks, both ends. Seven original columns exceed the sampled envelope.'),('axial_ref_max','Axial stress reference','All accepted states against 0.40 fck Ag. 154 original cages enlarged.')]:
    add('Column46','Column',check,'1300 square','1700 S1–12',b[k],c[k],basis)
add('Column46','Column','Remaining PMM clocks','','','','','2785 clocks lack concurrent moments.','MISSING')
h,=read(x/'Hinges/HeaderSummary.csv')
for k,label in [('sampled_design_ratio','Concurrent diagonals'),('upper_design_ratio','Diagonal upper bound')]:
    add('Header46','Coupling beam',label,'600 × 1500','Three sections',h[k],h['candidate_sampled_ratio' if k.startswith('sampled') else 'candidate_upper_design_ratio'],'100 beams. 376 simultaneous samples. The envelope bound uses separate absolute peaks. Hinge properties must be rebuilt.')
for v in read(x/'Devices/Levels.csv'):
    for k,l in [('force_ratio','Force'),('terminal_ratio','Terminal travel')]:
        add('P36','FVD',l+' S'+v['storey'],'5200 / 0.4','Unchanged',v[k],'','P36 histories only. Terminal travel differs from piston stroke.','REFERENCE',v['layout'])
    add('L5R40','FVD','Trial S'+v['storey'],'5200 / 0.4','Unchanged','','','Await revised damped histories.','PENDING',v['layout'])
for a in read(r45/'Impact.csv'):
    if (a['study'],a['layout'],a['method'],a['axis'])!=('L5R40','M5','NLTHA','XY') or a['status']=='NA':continue
    add('L5R40',a['member'],a['check'],'Kocaeli XY','',a['ratio'],'','Review 45. '+a['basis'],'REFERENCE' if a['status']!='WITHIN' else 'WITHIN')
save(x/'SizingTrials.csv',out)
print('Rows',len(out))

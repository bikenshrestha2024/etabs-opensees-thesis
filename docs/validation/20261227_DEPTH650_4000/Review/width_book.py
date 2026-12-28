"""Generate the released or interim workbook. Use bundled Python and its sibling Node runtime.
Required arguments are the conversation scratch directory (with node_modules junction)
and the spreadsheets skill's container_tools directory. Only accepted inputs are the
revised study, the preceding beam map and uniform reference weight ledgers.
"""
import csv
import hashlib
import io
import json
import math
import shutil
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile
from lxml import etree as ET
from openpyxl import load_workbook  # read-only checks of the delivered workbook

here = Path(__file__).resolve().parent
study = here.parent
build = study/'Build'
previous = study.parent/'Selective650_4000'
scratch, tools = (Path(p).resolve() for p in sys.argv[1:3])
out = scratch/'Depth650.xlsx'
assert __debug__ and (scratch/'node_modules').is_dir() and tools.is_dir()
node = Path(sys.executable).parent.parent/'node/bin/node.exe'

def csvrows(key, root=build):
    with (root/(key+'.csv')).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def close(u,v):
    assert math.isclose(float(u),float(v),rel_tol=1.e-10,abs_tol=1.e-6), (u,v)

def table(rows, cols):
    def value(row, field):
        a = row[field.lstrip('#%')]
        if not a:
            return None
        if field.startswith('#'):
            return float(a)
        if field.startswith('%'):
            return float(a)/100.
        return a
    return [[value(row,field) for field in cols.split()] for row in rows]

def inputs():
    devices = csvrows('LegsM2M4M6')
    design = csvrows('InstalledDesigns')
    quick = csvrows('QuickChecks')
    assert len(quick)==133 and len(design)==7 and len(devices)==80
    register=[]
    for i,row in enumerate(design):
        name='M'+str(i)
        assert row['layout']==name and row['steel_MPa']=='550.0'
        active=[x for x in devices if x['layout']==name]
        assert all(x['model_sha256']==row['model_sha256'] for x in active)
        assert len(active)==int(row['devices'])==[0,0,20,0,20,0,40][i]
        assert len({x['source'] for x in active})==len(active)
        settings=set((float(x['Cd']),float(x['alpha']),float(x['K'])) for x in active)
        assert settings==({(5200,.4,362478.46104403114)} if active else set())
        register.append([name,int(row['brace_count']),len(active),*(list(settings)[0] if active else ['No FVD','—','—']),
                         int(row['beam_spans']),int(row['column_storeys']),int(row['coupling_beams'])])
    windows=[]
    for i in range(19):
        group=quick[7*i:7*i+7]
        assert [x['model_sha256'] for x in group]==[x['model_sha256'] for x in design]
        assert len(set(tuple(r[k] for k in ('rank','event','orientation','part','start_s','end_s','duration_s')) for r in group))==1
        r=group[0]
        assert int(r['rank'])==i+1
        close(float(r['end_s'])-float(r['start_s']),float(r['duration_s']))
        windows.append([i+1,r['event'],r['orientation'],int(r['part']),float(r['start_s']),float(r['end_s']),len(group)])
    sched = study/'ScreenWidths.json'
    widths = json.loads(sched.read_bytes())
    depths = json.loads((study/'Depths.json').read_bytes())
    heights=[3800 if i in (13,25) else 4000 for i in range(1,26)]
    assert len(depths)==750 and set(depths)==set(widths)
    assert all(widths[k]<=depths[k] for k in widths)
    assert sum(w==650 for w in widths.values())==672
    assert sum(d==1150 for d in depths.values())==28
    loc = csvrows('Locations')
    floors = csvrows('FloorWidths')
    mass = csvrows('MassChange')
    truss = csvrows('TrussLocations')
    joints = csvrows('JointMap')
    revisions = csvrows('Revisions')
    prior = {r['span']:r for r in csvrows('Locations',previous/'Build')}
    flags = csvrows('UpdateWarnings',previous/'Frame')
    trials={r['beam']:r for r in csvrows('NextScreen',previous/'Frame')}
    chains={r['beam']:r for r in csvrows('HeldChainScreen',previous/'Frame') if r['mode']=='1'}
    assert len(chains)==28 and all(r['held_action_fit']=='True' for r in chains.values())
    sources = {r['layout']:r['model_sha256'] for r in csvrows('SourceWeights',study.parent/'U900_4000/Build')}
    cases = [f'M{i}' for i in range(7)]
    assert len(mass)==7 and [r['layout'] for r in mass]==cases and set(sources)==set(cases)
    assert len(loc)==len(widths)==750 and len(revisions)==28 and len(truss)==14
    assert {r['span']:int(r['width_mm']) for r in loc}==widths
    assert set(widths.values())=={650,700,750,800,850,900,1100}
    assert {r['span']:int(r['depth_mm']) for r in loc}==depths
    assert len(joints)==len({(r['layout'],r['span']) for r in joints})==424
    places = {r['span']:r for r in loc}
    inline = set()
    for r in joints:
        assert all(r[k]==places[r['span']][k] for k in ('level','axis','width_mm','depth_mm'))
        if {r['CHS'],r['FVD']}.intersection(('apex','end')):
            inline.add(r['span'])
    assert [int(r['level']) for r in floors]==list(range(1,26))
    for floor in floors:
        rows = [r for r in loc if r['level']==floor['level']]
        assert len(rows)==30
        assert int(floor['deep'])==sum(depths[r['span']]==1150 for r in rows)
        close(floor['height_m'],heights[int(floor['level'])-1]/1000)
        close(floor['elevation_m'],sum(heights[:int(floor['level'])])/1000)
        wide = {r['span'] for r in rows if widths[r['span']]>650}
        assert len(wide)==int(floor['widened'])
        assert len(wide&inline)==int(floor['widened_with_contact'])
        assert sum(r['span'] in inline for r in rows)==int(floor['in_plane_contacts'])
        for width in set(widths.values()):
            assert sum(widths[r['span']]==width for r in rows)==int(floor['n'+str(width)])
        close(sum(float(r['beam_kN']) for r in rows),floor['beam_weight_kN'])
    assert set(prior)==set(places)
    changed={k for k in prior if prior[k]['width_mm']!=places[k]['width_mm'] or prior[k]['depth_mm']!=places[k]['depth_mm']}
    unresolved={r['beam']:r for r in flags}
    assert changed=={r['span'] for r in revisions}==set(chains)
    assert set(unresolved)<=changed and len(changed)==len(revisions)==28
    assert {r['layouts'] for r in flags}=={'M0 M1 M2 M3 M4 M5 M6'}
    assert sorted(int(r['trial_width']) for r in flags)==[950]*2+[1000]*12
    for r in revisions:
        i=r['span']
        assert all(r[k]==places[i][k]==prior[i][k] for k in ('axis','level'))
        assert r['previous_mm']==prior[i]['width_mm'] and r['width_mm']==places[i]['width_mm']==chains[i]['width']
        assert r['depth_mm']==places[i]['depth_mm']=='1150'
        trial=trials[i]['trial_width']
        assert trial==(unresolved[i]['trial_width'] if i in unresolved else r['previous_mm'])
        r.update(support=places[i]['support'],old=prior[i]['beam_kN'],new=places[i]['beam_kN'],
                 trial=trial,reason_short='900 mm flag' if i in unresolved else 'Continuity')
    for r in loc:
        r['inline']='Yes' if r['span'] in inline else 'No'
        exact = float(r['face_span_m'])*1000/4
        close(r['limit_depth_mm'],exact)
        assert int(r['width_mm'])<=int(r['depth_mm'])<=exact
        r['clear_m']=(heights[int(r['level'])-1]-int(r['depth_mm']))/1000
        close(r['clear_m'],r['clear_headroom_m'])
        close(r['height_m'],heights[int(r['level'])-1]/1000)
        close(r['elevation_m'],sum(heights[:int(r['level'])])/1000)
        close(r['beam_kN'],float(r['weight_length_m'])*24.992618*int(r['width_mm'])*int(r['depth_mm'])/1e6)
    assert len({(r['layout'],r['system']) for r in truss})==14
    pairs=[]
    current={}
    for r in mass:
        c = r['layout']
        assert r['reference_hash']==sources[c]
        assert r['width_schedule_hash']==sha(sched)
        assert r['depth_schedule_hash']==sha(study/'Depths.json')
        assert r['selective_hash']==sha(study/'Cases'/c/'OpenSees_Complete_Model_Data_V118.json')
        current[c] = r['selective_hash']
        cfg=json.loads((study/'Cases'/c/'OpenSees_Complete_Model_Config_V118.json').read_bytes())
        assert cfg['member_scope']['study']==study.name and cfg['beam_depths_mm']==depths
        assert cfg['beam_widths_mm']==widths and cfg['storey_heights_mm']==heights
        close(r['beam_delta_kN'],sum(float(i['change_vs_900_kN']) for i in loc))
        close(r['weight_change_kN'],sum(float(r[f+'_delta_kN']) for f in ('beam','columns','wall','brace_host')))
        close(r['mass_change_t'],float(r['weight_change_kN'])/9.81)
        for k in ('gravity','seismic'):
            close(float(r[k+'_new_kN'])-float(r[k+'_ref_kN']),r['weight_change_kN'])
        lookup = {i['system']:i for i in truss if i['layout']==c}
        pairs.append([c]+[int(lookup[a][b]) for a in ('outrigger','cap') for b in ('CHS','FVD')])
    response = []
    if (build/'Comparison.csv').exists():
        response = csvrows('Comparison')
        spectra = csvrows('Spectrum')
        periods = csvrows('Periods')
        assert len(periods)==28 and len(spectra)==84
        assert len({(a['layout'],a['state'],a['case']) for a in spectra})==84
        assert len(response)==28 and {(r['layout'],r['state'],r['axis']) for r in response}=={(c,a,x) for c in cases for a in ('ULS','SLS') for x in 'XY'}
        for r in response:
            c = r['layout']
            assert r['model_sha256']==current[c]==(study/'Done'/c).read_text().strip()
            assert int(r['spectral_cases'])==3
            assert r['ESM_eligible'] in {'True','False'} and float(r['mass_pct'])>=90
            assert float(r['limit_pct'])>0 and all(float(r[k])>=0 for k in ('drift_pct','spectral_drift_pct','CQC_error_pct'))
            period, = (a for a in periods if all(a[k]==r[k] for k in ('layout','state','axis')))
            assert all(r[k]==v for k,v in period.items())
            selected = [a for a in spectra if a['layout']==c and a['state']==r['state'] and a['case'].startswith(r['axis']+'_')]
            assert len(selected)==3 and all(a['model_sha256']==current[c] for a in selected)
            for a in selected:
                ratio = float(a['corrected_support_CQC_kN'])/float(a['inertia_CQC_kN'])
                assert math.isclose(float(a['corrected_CQC_pct']),100*abs(ratio-1),abs_tol=1.e-10)
            for target,src in [('CQC_error_pct','corrected_CQC_pct'),('spectral_drift_pct','peak_drift_pct'),('spectral_shear_kN','inertia_CQC_kN')]:
                assert math.isclose(float(r[target]),max(float(a[src]) for a in selected),abs_tol=1.e-12)
            j = cases.index(c)
            close(r['active_weight_kN'],mass[j]['seismic_new_kN'])
            close(r['full_gravity_kN'],mass[j]['gravity_new_kN'])
    if '--complete' in sys.argv:
        assert response, 'Comparison.csv required for final export'
    return dict(
        masses=table(mass,'layout #gravity_ref_kN #gravity_new_kN #seismic_ref_kN #seismic_new_kN'),
        changes=table(mass,'layout #beam_delta_kN #columns_delta_kN #wall_delta_kN #brace_host_delta_kN'),
        legs=pairs, register=register, windows=windows,
        floors=table(floors,'#level role #n650 #n700 #n750 #n800 #n850 #n900 #n1100 #in_plane_contacts #widened_with_contact #beam_weight_kN #height_m #deep'),
        spans=table(loc,'#level span axis #width_mm #depth_mm inline support #x1 #y1 #x2 #y2 #face_span_m #weight_length_m #beam_kN #change_vs_900_kN #change_vs_650_kN #segments #limit_depth_mm #strong_I_m4 #weak_I_m4 #J_m4 #clear_m'),
        contacts=table(joints,'layout #level span axis #width_mm #depth_mm CHS CHS_inline CHS_transverse FVD FVD_inline FVD_transverse'),
        revisions=table(revisions,'#level span axis support #previous_mm #trial #width_mm #depth_mm #old #new reason_short'),
        response=table(response,'layout state axis #T1_s %mass_pct #used_s ESM_eligible #ESM_kN %drift_pct #spectral_shear_kN %spectral_drift_pct %limit_pct %CQC_error_pct'),
    )

def panes_and_filters():
    # This exporter omits split panes and has no standalone autoFilter interface.
    ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    xml = lambda tag: ns+tag
    with ZipFile(io.BytesIO(out.read_bytes())) as z:
        content = [(a,z.read(a)) for a in z.infolist()]
    tabs = ET.fromstring(dict((a.filename,b) for a,b in content)['xl/workbook.xml']).find(xml('sheets'))
    index = {f'xl/worksheets/sheet{i}.xml':tab.get('name') for i,tab in enumerate(tabs,1)}
    with ZipFile(out,'w') as z:
        for a,b in content:
            name = index.get(a.filename)
            if name and name!='Summary':
                root = ET.fromstring(b)
                views = root.find(xml('sheetViews'))
                view = views.find(xml('sheetView'))
                for e in list(view):
                    if e.tag in (xml('pane'),xml('selection')):
                        view.remove(e)
                x = {'Levels':3,'Response':4,'Spans':3,'Contacts':4,'Revisions':3}[name]
                y = 7
                first=chr(65+x)+str(y+1)
                view.insert(0,ET.Element(xml('pane'),xSplit=str(x),ySplit=str(y),topLeftCell=first,activePane='bottomRight',state='frozen'))
                for i,(key,adr) in enumerate([('topRight',first[0]+'1'),('bottomLeft','A8'),('bottomRight',first)],1):
                    view.insert(i,ET.Element(xml('selection'),pane=key,activeCell=adr,sqref=adr))
                for e in root.findall(xml('autoFilter')):
                    root.remove(e)
                if name in ('Spans','Contacts'):
                    end={'Spans':'W757','Contacts':'M431'}[name]
                    data = root.find(xml('sheetData'))
                    data.addnext(ET.Element(xml('autoFilter'),ref='B7:'+end))
                b=ET.tostring(root,encoding='UTF-8',xml_declaration=True)
            z.writestr(a,b)

def checks(d):
    output = {'Summary':'J', 'Levels':'R','Revisions':'M'}
    if d['response']:
        output['Response']='P'
    source={'Spans':'W','Contacts':'M'}
    roles = sum((['--print-output',t] for t in output),[])+sum((['--print-input',t] for t in source),[])
    def check(name,*args):
        # Windows inherits file permissions. Supply a process-local POSIX stub.
        adapter = ('import os,sys,runpy; sys.argv=sys.argv[1:]; sys.path.insert(0,os.path.dirname(sys.argv[0])); '
                   'os.fchmod=getattr(os,"fchmod",lambda fd,mode:None); runpy.run_path(sys.argv[0],run_name="__main__")')
        subprocess.run([sys.executable,'-B','-c',adapter,str(tools/(name+'.py')),str(out),*args],check=True)
    # The workbook print names normalize on the second pass after calcPr creation.
    for _ in range(2):
        check('set_default_font','--middle',*roles)
    style=[]
    for t,end in {**output,**source}.items():
        style.extend(['--title',f'{t}!B2:{end}2','--gutter',t+'!A'])
        if t!='Summary':
            style.extend(['--neutral-header',f'{t}!B7:{end}7'])
    for adr in ['B7:J7','B16:J16','B28:H28','B42:I42','B53:J53','B66:J66']:
        style.extend(['--neutral-header','Summary!'+adr])
    check('check_style','--middle',*roles,*style,'--authored-prose','Summary!B36:B38','--decision-range','Summary!B7:J8')
    check('check_formulas','--direct-link','Summary!B8:I8','--direct-link','Summary!H43:H49','--subtotal','Summary!G43:G49','--subtotal','Levels!D33:P33','--subtotal','Levels!R33','--subtotal','Summary!G29:H35','--subtotal','Revisions!J36:K36','--subtotal','Revisions!M36')
    check('check_worksheet_order')
    wb = load_workbook(out,data_only=True)
    assert wb.sheetnames==list(output)+list(source)
    assert all(cell.data_type!='e' for s in wb for row in s for cell in row)
    for sheet,key in [('Spans','spans'),('Contacts','contacts'),('Revisions','revisions'),('Response','response')]:
        if not d[key]:
            continue
        ws=wb[sheet]
        assert ws.freeze_panes and ws.max_row>=len(d[key])+7
        for row,j in enumerate(d[key],8):
            for col,expected in enumerate(j,2):
                got=ws.cell(row,col).value
                if isinstance(expected,(int,float)):
                    close(got,expected)
                else:
                    assert got==expected,(sheet,row,col,got,expected)
            if sheet=='Response':
                close(ws[f'O{row}'].value,j[8]/j[11])
                close(ws[f'P{row}'].value,j[10]/j[11])
            if sheet=='Revisions':
                close(ws[f'M{row}'].value,j[9]-j[8])
    close(wb['Revisions']['M36'].value,sum(j[9]-j[8] for j in d['revisions']))
    for i,j in enumerate(d['floors'],8):
        assert [x.value for x in wb['Levels'][f'B{i}:N{i}'][0]]==j[:9]+[30,sum(j[3:9])]+j[9:11]
        close(wb['Levels'][f'O{i}'].value,j[11])
        close(wb['Levels'][f'P{i}'].value,j[12])
        close(wb['Levels'][f'Q{i}'].value,sum(y[12] for y in d['floors'][:i-7]))
        close(wb['Levels'][f'R{i}'].value,j[13])
    s=wb['Summary']
    assert [s[k+'8'].value for k in 'BCDEFGH']==[750,672,78,116,76,3,28]
    close(s['I8'].value,sum(r[13] for r in d['spans']))
    close(s['J8'].value,672/750)
    for i,j in enumerate(d['masses'],17):
        close(s[f'G{i}'].value,j[1]-j[2])
        close(s[f'H{i}'].value,j[3]-j[4])
        close(s[f'I{i}'].value,(j[3]-j[4])/9.81)
        close(s[f'J{i}'].value,(j[3]-j[4])/j[3])
    for i,j in enumerate(d['legs'],29):
        assert [s[f'{k}{i}'].value for k in 'BCDEFGH']==j+[j[1]+j[3],j[2]+j[4]]
    for i,j in enumerate(d['changes'],43):
        close(s[f'G{i}'].value,sum(j[1:]))
        close(s[f'H{i}'].value,-sum(j[1:]))
        close(s[f'I{i}'].value,0)
    for i,j in enumerate(d['register'],54):
        assert [s[f'{k}{i}'].value for k in 'BCDEFGHIJ']==j
    for i,j in enumerate(d['windows'],67):
        assert [s[f'{k}{i}'].value for k in 'BCDEFGH']==j
        close(s[f'I{i}'].value,j[5]-j[4])
        close(s[f'J{i}'].value,(j[5]-j[4])*j[6])
    close(s['H86'].value,133)
    close(s['J86'].value,sum((r[5]-r[4])*r[6] for r in d['windows']))
    wb.close()
    print('Reconciled all workbook data, 25 levels, 750 spans, 28 revisions, 424 contacts and',len(d['response']),'revised response rows')

if __name__=='__main__':
    payload = inputs()
    (scratch/'data.json').write_text(json.dumps({**payload,'path':str(out)},allow_nan=False),encoding='utf8')
    if '--recheck' not in sys.argv:
        subprocess.run([node,'--max-old-space-size=1100','--input-type=module'],cwd=scratch,input=(here/'width_book.mjs').read_bytes(),check=True)
        panes_and_filters()
    checks(payload)
    if '--recheck' not in sys.argv:
        shutil.copyfile(out,here/out.name)

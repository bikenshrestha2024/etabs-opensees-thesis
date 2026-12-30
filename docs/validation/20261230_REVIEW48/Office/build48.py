"""Run from an empty report staging folder with the outputs directory as the sole argument."""
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH

OUT = Path(sys.argv[1]).resolve()
BOOK = 'Depth650_Review_48'
SOURCES = {}


def source(f):
    data = f.read_bytes()
    SOURCES[f.relative_to(OUT).as_posix()] = hashlib.sha256(data).hexdigest()
    return data


def records(f):
    return list(csv.DictReader(source(f).decode('utf-8-sig').splitlines()))


def read(axis):
    key = f'L5R40_M5_Kocaeli_{axis}_ULS_1'
    root = OUT/'Study42/Trials'
    run = root/'Runs'/key
    member = OUT/'Study45/Members'/key
    wall = OUT/'Study45/CutCheck'/key
    done = json.loads(source(run/'Finished.json'))
    assert hashlib.sha256(source(run/'Identity.json')).hexdigest() == done['identity_sha256']
    assert hashlib.sha256(source(run/done['run']/'Completed.json')).hexdigest() == done['completed_sha256']
    case = json.loads(source(run/done['run']/'NONLINEAR_RC'/axis/'Case_Summary.json'))
    audit, = records(root/'CompletedAudits'/key/'Summary.csv')
    summary, = records(wall/'Summary.csv')
    cuts = records(wall/'Cuts.csv')
    floors = records(wall/'Floors.csv')
    inventory = records(member/'Inventory.csv')
    governing = records(member/'Governing.csv')
    gate = done['gate']
    assert audit['orientation'] == axis and audit['run'] == done['run']
    assert audit['status'] == 'INVENTORY CHECKED' and audit['errors'] == '' and audit['energy_balance'] == 'PASS'
    assert audit['unread_elements'] == audit['unavailable_responses'] == audit['fvd'] == '0'
    assert audit['plate_mm'].split() == ['55']*5 + ['36']*20
    assert audit['model_sha256'] == summary['model_sha256'] and summary['job'] == key
    assert gate['status'] == 'TRUNCATED_DIAGNOSTIC' and not gate['full_record_completed']
    assert gate['time_monotonic'] and gate['accepted_channels_finite']
    assert done['signed']['states'] == gate['accepted_states'] == int(audit['accepted_states']) == int(summary['states'])
    assert int(summary['state_cut_pairs']) == 375*gate['accepted_states']
    assert len(cuts) == len(set(r['cut'] for r in cuts)) == 375 == done['signed']['peak_matches']
    assert len(floors) == 50 and len(inventory) == 28 and len(governing) == 31
    assert case['diagnostics']['accepted_test_tolerance'] == 1e-7 and not case['diagnostics'].get('relaxed_tolerance_steps')
    assert all(r['source'] == key and r['model_sha256'] == summary['model_sha256'] for r in governing)
    columns = {r['key']: r for r in inventory}
    metrics = {}
    for r in governing:
        if r['role'] == 'Coverage':
            continue
        k = r['key']
        assert k not in metrics
        i = columns[k]
        assert not i['expected'] or i['expected'] == i['entries']
        ratio = float(r['ratio'])
        assert ratio == float(i['peak']) and r['status'] == i['status']
        assert math.isclose(ratio, float(r['demand'])/float(r['capacity']), rel_tol=1e-7)
        check = {'beam_shear_torsion':'Concurrent shear and torsion', 'brace_fracture':'Deformation range',
                 'coupling_shear':'Shear at yield', 'column_axial':'Compression with gravity'}.get(k, r['check'])
        metrics[k] = [r['member'],check,r['role'],ratio,int(r['storey']),r['object'],int(i['above_one']),int(i['entries'])]
    assert len(metrics) == 28
    for c in cuts:
        assert float(c['gross_mm']) == float(c['net_mm'])+float(c['plate_mm']) == 600
        assert float(c['plate_mm']) == (55 if int(c['storey']) <= 5 else 36)
        assert abs(sum(float(c[k+'_V_kN']) for k in ['plate','rc','link'])-float(c['total_V_kN'])) < 1e-7
    for handle, group, check, role, high, above in [
        ('storey_screen','Shear wall','Storey shear','Screen','storey','storeys_above'),
        ('pier_screen','Shear wall','Whole pier shear','Screen','pier_cut','piers_above'),
        ('plate_screen','Steel plate','Plate shear','Screen','plate_cut','plate_above'),
        ('NMV_reference','Steel plate','Axial, bending and shear','Comparison','NMV_cut','NMV_above'),
        ('RC_stress_reference','Shear wall','Net concrete stress','Comparison','RC_cut','RC_at_or_above')]:
        storey = handle == 'storey_screen'
        arr = floors if storey else cuts
        c = max(arr, key=lambda row:float(row[handle]))
        assert float(c[handle]) == float(summary[handle])
        if not storey:
            assert c['cut'] == summary[high]
        metrics[handle] = [group,check,role,float(c[handle]),int(c['storey']),c['axis'] if storey else c['cut'],int(summary[above]),len(arr)]
    peak, = [c for c in cuts if c['cut'] == summary['pier_cut']]
    return dict(audit=audit, metrics=metrics, cuts=cuts, summary=summary, peak=peak, bisections=case['diagnostics']['bisections'])


yx, xy = read('YX'), read('XY')
assert yx['audit']['config_sha256'] == xy['audit']['config_sha256']
assert yx['audit']['model_sha256'] == xy['audit']['model_sha256']
assert set(yx['metrics']) == set(xy['metrics'])
for run, count in [(yx,9),(xy,11)]:
    assert sum(m[2]=='Screen' for m in run['metrics'].values()) == 18
    assert all(m[3]<=1 for m in run['metrics'].values() if m[2]=='Screen')
    assert sum(m[3]>1 for m in run['metrics'].values()) == count
assert sum(r[7] for r in list(yx['metrics'].values())[:28]) == 39409
assert sum(r[6] for r in list(yx['metrics'].values())[:28]) == 1246
groups = sorted(yx['metrics'], key=lambda k:(yx['metrics'][k][2]!='Screen',yx['metrics'][k][0],-yx['metrics'][k][3]))
metric_rows = [yx['metrics'][k]+[xy['metrics'][k][3]] for k in groups]
cut_rows = [[int(c['storey']), c['cut']]+[float(c[k]) for k in ('plate_mm','total_record_s','total_V_kN','plate_V_kN','rc_V_kN','link_V_kN','pier_screen','plate_screen','NMV_reference','RC_stress_reference')] for c in yx['cuts']]
comparisons = []
for data in (yx,xy):
    a,c = data['audit'],data['peak']
    comparisons.append([float(a['start_s']),float(a['end_s']),int(a['accepted_states']),int(a['accepted_steps']),data['bisections'],
                        int(a['reduced_steps']),float(a['min_dt_s']),int(a['member_snapshots']),int(c['storey']),float(c['total_record_s']),
                        float(c['total_V_kN']),float(c['plate_V_kN']),float(c['rc_V_kN']),float(c['link_V_kN'])])
Path('data48.json').write_text(json.dumps(dict(metrics=metric_rows, cuts=cut_rows, comparison=comparisons, source=SOURCES),allow_nan=False),encoding='utf-8')


def make_doc():
    doc = Document()
    s = doc.sections[0]
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Inches(1)
    doc.core_properties.title = 'M5 Kocaeli YX short interval, Review 48'
    doc.core_properties.author = 'Depth650 research'
    for name,sz,before in [('Normal',12,0),('Title',18,0),('Heading 1',15,8)]:
        style=doc.styles[name]
        style.font.name='Times New Roman'
        style.font.size=Pt(sz)
        style.font.color.rgb=RGBColor.from_string('000000')
        style.font.bold = name!='Normal'
        style.paragraph_format.space_before=Pt(before)
        style.paragraph_format.space_after=Pt(6)
        style.paragraph_format.line_spacing=1.1
        for el in style.element.xpath('./w:rPr/w:rFonts'):
            for att in list(el.attrib):
                if 'theme' in att.lower():
                    del el.attrib[att]
        for border in style.element.xpath('./w:pPr/w:pBdr/w:bottom'):
            border.set(qn('w:val'),'nil')
    doc.add_paragraph('M5 Kocaeli YX short interval', 'Title')
    p=doc.add_paragraph()
    p.add_run('All 18 numerical screens stayed within their limits. ').bold=True
    p.add_run('Nine reference checks exceeded unity. The 5.5 s interval leaves the full 29.99 s record and four storey 13 elastic beam flags open. M5 has no fluid viscous dampers.')
    doc.add_heading('Which checks governed?',1)
    p=doc.add_paragraph('The table pairs a numerical screen with a separate reference for each family. A ratio above one in the last column calls for review. The two peaks can occur at different locations and times.')
    p.paragraph_format.keep_with_next=True
    t=doc.add_table(rows=0, cols=5)
    t.autofit=False
    widths=[1.12,1.64,.76,2.04,.94]
    for col,w in zip(t.columns,widths):
        col.width=Inches(w)
    def row(vals,idx):
        tr=t.add_row()
        if idx==0:
            tr._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
        for j,(cell,val) in enumerate(zip(tr.cells,vals)):
            cell.width=Inches(widths[j])
            cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p=cell.paragraphs[0]
            fmt=p.paragraph_format
            fmt.space_before=fmt.space_after=Pt(3)
            fmt.line_spacing=1.0
            fmt.keep_with_next=idx==0
            if j in (2,4):p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
            r=p.add_run(val)
            r.font.size=Pt(10.5)
            r.bold=idx==0
            if not idx:r.font.color.rgb=RGBColor.from_string('FFFFFF')
            el=OxmlElement('w:shd')
            el.set(qn('w:fill'),'233B50' if idx==0 else 'EEF3F6' if idx%2==0 else 'FFFFFF')
            cell._tc.get_or_add_tcPr().append(el)
    row(['Family','Screen','Ratio','Reference','Ratio'],0)
    m=yx['metrics']
    for i,(label,desc,key,ref,other) in enumerate([
        ('Beam','Shear and torsion','beam_shear_torsion','Bar yield strain','beam_yield'),
        ('Column','Shear','column_shear','Axial compression','column_axial'),
        ('Wall','Whole pier shear','pier_screen','Net concrete stress','RC_stress_reference'),
        ('Steel plate','In-plane shear','plate_screen','Combined forces','NMV_reference'),
        ('Coupling','Hinge rotation','coupling_turn','Diagonal strength','coupling_design_ref'),
        ('Brace','Shortening','brace_shortening','Design compression','brace_design_compression')],1):
        row([label,desc,f'{m[key][3]:.4f}',ref,f'{m[other][3]:.4f}'],i)
    p=doc.add_paragraph()
    p.paragraph_format.space_before=Pt(6)
    p.add_run('Beam 798 at storey 6 reached 11.76 times the bar yield strain. Brace 1367 at storey 13 reached 8,186 kN in compression. The other three flags concern nominal brace compression, brace design tension and coupling shear at yield. See the Checks sheet for all 33 ratios.')
    doc.add_heading('How the governing wall shared shear',1)
    c = yx['peak']
    assert (int(c['storey']),float(c['plate_mm'])) == (25,36)
    doc.add_paragraph(f"At {float(c['total_record_s']):.4f} s on the record, the Y12 pier at storey 25 carried {float(c['total_V_kN']):,.1f} kN. The 36 mm plate carried {float(c['plate_V_kN']):,.1f} kN ({float(c['plate_fraction']):.2%}) and the reinforced concrete carried {float(c['rc_V_kN']):,.1f} kN ({float(c['rc_fraction']):.2%}). Link shear was zero at that cut and instant. The 600 mm wall uses 55 mm plates on storeys 1–5 and 36 mm above.".replace('-', '−'))
    doc.add_paragraph('The earlier XY interval peaked at storey 13 with 37.28% in the plate. Both intervals began at 2.125 s. YX ended at 7.625 s and XY at 9.625 s. The different durations prevent attributing the change to orientation alone.')
    doc.add_heading('Record coverage',1)
    doc.add_paragraph('OpenSees accepted 2,358 steps after 158 bisections at a tolerance of 1 × 10⁻⁷. The wall audit checked 375 cuts at all 2,359 states. Member histories contain 276 snapshots, so sampled peaks can miss intermediate values.')
    r=doc.add_paragraph().add_run('Review 48, L5R40 M5 Kocaeli ULS, part 1. The workbook lists the run records in Intervals, member and wall checks in Checks, and simultaneous YX forces in Cuts.')
    r.italic=True
    r.font.size=Pt(10.5)
    doc.save(f'{BOOK}.docx')


make_doc()
print('Validated', len(groups), 'governing checks and',len(cut_rows),'YX cuts')

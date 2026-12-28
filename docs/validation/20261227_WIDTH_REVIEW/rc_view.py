"""Create the RC candidate view beside the original native exports in a staging copy."""
import csv, sys, runpy, re
from pathlib import Path
here=Path(__file__).resolve().parent
vf=here/'Level800/Views'
d=vf/'U800'
sys.path.insert(0,str(vf))
import locator
from unittest.mock import patch

def run():
    reader=locator.data
    seed={(r['layout'],r['beam']):r for r in reader(here/'CBCuts.csv')if r['width_mm']=='800'}
    opt,=[r for r in reader(here/'CBOptions.csv')if r['group']=='L3_5' and r['width_mm']=='800'
          and r['angle_deg']=='27.1'and r['pitch_mm']=='72'and r['c_mm']=='30']
    count=[]
    def data(path):
        if str(path).startswith('Frame/'):
            return reader(here/'Offset/U800'/Path(path).name)
        rows=reader(path)
        if path=='Plate/Headers.csv':
            for r in rows:
                t=seed[r['layout'],r['beam']]
                assert t['model_sha256']==r['model_sha256']
                if int(r['floor'])in (3,4,5):
                    r.update(angle_deg=opt['angle_deg'],link_mm=opt['link_diameter_mm'],link_pitch_mm=opt['link_pitch_mm'],
                             seat_margin_mm=opt['staggered_seat_margin_mm'],use=t['271_use'])
                    count.append(r['beam'])
        return rows
    output=d/'index.html'
    original=output.read_bytes()
    try:
        with patch.object(locator,'data',data),patch.object(sys,'argv',['index.py',str(d)]):
            runpy.run_path(str(vf/'index.py'),run_name='__main__')
        page=output.read_text('utf8')
    finally:
        output.write_bytes(original)
    assert len(count)==84
    page=page.replace("layout.value='M6';floor.value='13'","layout.value='M0';floor.value='1'")
    page=re.sub(r'gravity split option [0-9.]+ \(conditional\)','full axial force',page)
    page=page.replace('Level800 · Member review','U800 · RC candidate').replace('<main>','<main><p><a href="../../../index.html">System review</a> · <a href="index.html">Amplified schedule</a> · <a href="../../../System.xlsx">RC workbook</a></p>')
    page=page.replace('Design hold. Check the beam shear, column interaction and coupling demands before use.',
        'Research hold. Offset/U800 frame and 27.1° diagonal option at levels 3–5. Fixed forces only. Larger brace reaction, steel amplification, anchorages and 12 coupling seats remain open.')
    assert 'gravity split option'not in page and '27.10' in page
    (d/'RC.html').write_text(page,encoding='utf8',newline='\n')
    print('Rebuilt the RC view and checked',len(count),'modified coupling instances.')
if __name__=='__main__':run()

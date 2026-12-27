"""Recreate both size-grouped Studio projects from the current direct models only."""
import sys,os,csv,json
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from components.ui.opensees_studio_case import load_case
from components.ui.studio_line_beams import write_pair,beam_project
from components.ui.studio_member_groups import complete,BEAMS,CURRENT_COLUMN,BRACES,SIZED
from components.model.common_sections import require_current_study,CURRENT_STUDY
os.environ['OPENSEES_LINTEL_FY_MPA']='550'
m=Path(__file__).resolve().parents[1]
cases=m/'Cases'
dst=m/'Studios'
def generate(write=True):
    if not __debug__ or m.name!=CURRENT_STUDY:raise RuntimeError('Use the active study with Python assertions enabled')
    require_current_study(cases)
    dst.mkdir(exist_ok=True)
    rows=[]
    for i in range(7):
        case=load_case(cases/f'M{i}')
        if write:write_pair(case,dst)
        counts=None
        for edition in ('openseespy','tcl'):
            path=beam_project(case,edition)
            meta=json.loads(path.with_suffix('.materials.json').read_bytes())
            g=meta['member_group_counts']
            if i==0:print(g,flush=True)
            assert complete(meta) and (counts is None or g==counts)
            counts=g
            beams={k:v for k,v in g.items() if k.startswith(BEAMS)}
            braces=sum(v for k,v in g.items() if k.startswith(BRACES))
            assert sum(beams.values())==3300 and len(beams)==8
            assert g[CURRENT_COLUMN]==450 and g[SIZED['COUPLING BEAM']]==200
            assert braces==[0,20,0,56,36,112,72][i] and g[SIZED['FVD']]==[0,0,20,0,20,0,40][i]
            assert path.with_suffix('.cmd').is_file()
            rows.append(dict(layout=case.root.name,edition=edition,filename=path.name,beam_sizes=len(beams),
                beam_segments=sum(beams.values()),column_segments=g[CURRENT_COLUMN],coupling_segments=200,braces=braces,
                dampers=g[SIZED['FVD']],model_sha256=case.model_sha256,config_sha256=case.config_sha256,
                project_sha256=meta['studio_project_sha256'],scope='Review geometry only'))
        print(case.root.name,'both editions checked',flush=True)
    table=m/'Build'/'StudioViews.csv'
    if write:
        with table.open('w',newline='',encoding='utf8')as f:
            w=csv.DictWriter(f,rows[0],lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
    else:
        with table.open(encoding='utf8')as f:
            assert list(csv.DictReader(f))==[{k:str(v)for k,v in row.items()}for row in rows]
if __name__=='__main__':generate('--verify' not in sys.argv)

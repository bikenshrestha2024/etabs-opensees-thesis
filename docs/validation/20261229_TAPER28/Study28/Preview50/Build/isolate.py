"""Materialize the elastic-only Preview50 engine from the pinned project source.
The live tree, Depth650 case code and every nonlinear queue remain unchanged.
"""
from pathlib import Path
import subprocess,sys,shutil,os
root=Path(__file__).resolve().parents[1]
engine=root/'Engine'
assert __debug__ and root.name=='Preview50'
assert Path('components/model/run_all_checks.py').is_file()
rev='7ffdeecb'
assert Path('components/nonlinear_time_history/composite_shear.py').is_file()
engine.mkdir(exist_ok=False)
for path in [Path('engineering/model_candidates/lintel_wall_objects.json')]+list(Path.cwd().glob('*.py'))+[p for n in ('Material_Catalog','src') for p in Path(n).rglob('*') if p.is_file() and '__pycache__' not in p.parts]:
 dst=engine/path.resolve().relative_to(Path.cwd())
 dst.parent.mkdir(exist_ok=True,parents=True)
 shutil.copyfile(path,dst)
for name in subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z','components']).decode().split('\0'):
 if name:
  dst=engine/name
  dst.parent.mkdir(parents=True,exist_ok=True)
  shutil.copyfile(name,dst)
def change(path,pairs):
 p=engine/'components'/path
 s=p.read_text(encoding='utf-8')
 for old,new in pairs:
  assert s.count(old)==1,old
  s=s.replace(old,new)
 p.write_text(s,encoding='utf-8')
change('model/common_sections.py',[
 ('CURRENT_STUDY = "Depth650_4000"', 'CURRENT_STUDY = "Preview50"'),
 ('if plates != {PLATE}:','if plates != {PLATE,.040,.045,.050,.055}:'),
 ('("SHEAR WALL", PLATE): 3200', '("SHEAR WALL", PLATE): 2560, ("SHEAR WALL", .04): 128, ("SHEAR WALL", .045): 128, ("SHEAR WALL", .05): 128, ("SHEAR WALL", .055): 256'),
 ('    counts = Counter((s["category"]', '''    trial = cfg["core_trial"]
    if trial["plate_schedule_mm"] != [55,55,50,45,40]+[36]*20:
        raise ValueError("Wrong lower wall plate schedule")
    for s in payload["shells"]:
        if s["properties"].get("steel_plate_m"):
            z = min(payload["nodes"][str(n)][2] for n in s["nodes"]) - payload["base_z_m"]
            expected_mm = trial["plate_schedule_mm"][int((z+0.00001)//4)]
            if trial["plate_by_object_mm"][str(s["object"])] != expected_mm or s["properties"]["steel_plate_m"] != expected_mm/1000:
                raise ValueError("Plate elevation or allocation differs")
    counts = Counter((s["category"]''')])
change('model/headless_stage_runs.py',[('"--modes", type=int, default=40','"--modes", type=int, default=96')])
assert sys.argv[1:] in ([], ['--reproduce48'])
if not sys.argv[1:]:
    change('model/run_all_checks.py', [
        ('"{scratch}", "--publish", "--state", state, *site_args]',
         '"{scratch}", "--publish", "--modes", "96", "--state", state, *site_args]')])
print("Isolated Preview50 engine, 96 modal modes and",48 if sys.argv[1:] else 96,"combination modes",engine)

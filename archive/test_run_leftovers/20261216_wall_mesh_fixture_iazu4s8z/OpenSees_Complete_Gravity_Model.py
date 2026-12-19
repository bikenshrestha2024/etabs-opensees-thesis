# Generated complete-model entry; units kN, m, s.
from pathlib import Path
import sys, json, os
os.environ.setdefault('OPENSEES_GRAVITY_PROFILE','GRAVITY_1.0D_1.0L')
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'OpenSees_Runtime_V118'))
GRAVITY_GUI_INPUTS = {'support_node_tags': [], 'total_downward_load_kN': None, 'load_steps': 10, 'coverage_note': 'Assembled frame/area distributed loads and self-weight; see V118 report for unsupported source actions and validation limits.'}
from OpenSees_Complete_Export_V118 import build_complete_model
MODEL_REPORT = build_complete_model(HERE, mode='elastic', preload=False, limit_state=os.environ.get('OPENSEES_LIMIT_STATE','ULS'))
PD_FILE=HERE/'OpenSees_IS16700_Initial_PDelta_Results.json'
IS16700_INITIAL_PDELTA_RESULTS=json.loads(PD_FILE.read_text(encoding='utf-8-sig')) if PD_FILE.is_file() else {}

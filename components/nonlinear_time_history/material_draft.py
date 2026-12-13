"""Prepare an isolated, unapproved wall-material draft from an assembled export. [REF R01 PEER 2015/12 Appendix B.3 (research wall material applied by apply_peer_research_material)]"""
from pathlib import Path
import json, math, hashlib, shutil

ROOT = Path(__file__).resolve().parents[2]

def prepare(source, destination, basis='PEER_2015_12_SINGLE_SOURCE',
            steelmpf_transition='OPENSEES_DOCUMENTED'):
    """[REF R01 PEER 2015/12 Appendix B.3; components/nonlinear_time_history/material_source_sets.py]"""
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if destination == source:
        raise ValueError('Choose a separate destination for the draft.')
    if destination.exists():
        raise FileExistsError('Destination already exists: ' + str(destination))
    names = ['OpenSees_Complete_Model_Data_V118.json', 'OpenSees_Complete_Model_Config_V118.json',
             'OpenSees_Load_Conversion_Audit.json', 'OpenSees_Source_Model_Metadata_V118.json']
    for name in names:
        if not (source / name).is_file(): raise FileNotFoundError(source / name)
    from components.nonlinear_time_history.material_source_sets import BASES
    if basis not in BASES: raise ValueError('Unknown material basis')
    read = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))
    data, cfg = read(source / names[0]), read(source / names[1])
    properties = {}
    for e in data['shells']:
        if e['category'] != 'SHEAR WALL': continue
        p = e['properties']; key = p['property']; thickness = float(p['thickness'])
        if thickness <= 0 or (key in properties and properties[key] != thickness):
            raise ValueError('Invalid or inconsistent wall thickness for ' + key)
        properties[key] = thickness
    if not properties: raise ValueError('No shear-wall properties found in this export')
    catalog = 'M30_Fe500_SFI_MVLEM_3D.json' if basis == 'M30_FE500_SENSITIVITY' else 'PEER_Web_ESFI_Patch.json'
    reference = read(ROOT / 'Material_Catalog' / catalog)
    single = None
    if basis == 'PEER_2015_12_SINGLE_SOURCE':
        # [REF R01 PEER Report 2015/12 Appendix B.3; material_source_sets.py]
        # Preserve SAME-paper ConcreteCM/SteelMPF values and the
        # equation-adjusted SteelMPF cR1=a1/R0, never silently override them
        # with an OpenSees example transition card.
        from components.nonlinear_time_history.material_source_sets import peer_single_source
        single = peer_single_source()
    tags = {name: 962000+i for i,name in enumerate(sorted(properties))}
    # Historical layout only: two curtains of 20 mm bars at 200 mm spacing.
    # This is not extracted reinforcement and is never represented as verified.
    if single:
        from components.nonlinear_time_history.material_source_sets import peer_fsam_panel_values
        peer_fsam = peer_fsam_panel_values()
        # Uniform WEB material is a stated research transfer. No boundary
        # model/geometry is invented from a specimen's boundary reinforcement.
        ratios = {name:peer_fsam['web']['rho_x'] for name in properties}
    else:
        peer_fsam = None
        ratios = {name: 2*math.pi*20**2/4/(200*thickness*1000)
                  for name,thickness in properties.items()}
    from components.nonlinear_time_history.research_building_materials import _steelmpf_transition
    transition = _steelmpf_transition(steelmpf_transition)
    s = dict(single['wall_steel'] if single else reference['wall_steel'])
    if not single:
        s.update(R0=transition['R0'], cR1=transition['cR1'], cR2=transition['cR2'])
    # The wall prototype includes FSAM transfer assumptions from the
    # E-SFI author formulation; the 2015 specimen paper alone does not
    # supply EVERY required 3D element constant or project bar schedule.
    card = dict(basis=basis, source=(single['source'] if single else reference['source']),
                citation=reference['citation'],
                element_source='https://doi.org/10.1016/j.engstruct.2023.116700',
                concrete=(single['wall_concrete'] if single else reference['wall_concrete']),
                steel=s, fsam=reference['fsam'],
                single_source_parameter_table=(single['rows'] if single else None),
                steelmpf_transition_profile=('PEER_APPENDIX_CONVERTED' if single else steelmpf_transition),
                steelmpf_transition_basis=('PEER a1 / R0 transformation; same paper' if single else transition['basis']),
                thickness_m=properties, fsam_tags=tags, assumed_rho=ratios,
                source_boundary_fsam=(dict(peer_fsam['boundary']) if peer_fsam else None),
                wall_region_assignment=('UNCONFINED_WEB_ONLY' if single else 'ASSUMED_UNREVIEWED_LAYOUT'),
                reinforcement_assumption=(
                    'Published PEER 2015/12 Appendix B.3 web rhoX=rhoY=0.0074 '
                    'adopted uniformly as research transfer; boundary region is NOT '
                    'assigned without source geometry. No project bar schedule inferred.'
                    if single else
                    'Two curtains, 20 mm bars at 200 mm each way; confirm from project drawings.'),
                status='RESEARCH DRAFT; NOT PROJECT CALIBRATED OR APPROVED',
                provenance_limits=('PEER specimen inputs are not project data; FSAM geometry/reinforcement, '
                                   '3D element parameters, SHS and FVD/BRB still require independent sources; '
                                   'post-peak frame Concrete01 terms are modeling assumptions.'),
                units='MPa converted to kN/m2 by 1000')
    destination.mkdir(parents=True)
    for name in names: shutil.copy2(source/name, destination/name)
    for name in ('OpenSees_Element_Overrides_V125.json','OpenSees_Complete_Story_Masters_V118.csv'):
        if (source/name).is_file(): shutil.copy2(source/name,destination/name)
    (destination/'Research_Wall_Parameters.json').write_text(json.dumps(card,indent=2),encoding='utf-8')
    from components.nonlinear_time_history.wall_material_review import (
        ESFI_CITATION, ESFI_DOI, PARENT_WALL_CITATION, PARENT_WALL_DOI,
        PEER_AUTHOR, PEER_PUBLICATION, PEER_REPORT_URL, PEER_TITLE,
    )
    material_source = f'''"""Unapproved research wall material in kN–m–s.

[REF R01/L006] {PEER_AUTHOR}. {PEER_TITLE}.
{PEER_PUBLICATION}. {PEER_REPORT_URL}
Appendix B.3, printed pp. 89–91 (PDF pp. 102–104), specimen RW-A15-P10-S78.
The generated research card declares which specimen values it transfers.
Printed A1/R0 is used for cR1 on the converted PEER steel basis. Optional
isotropic hardening terms are runtime defaults. The FSAM web assignment
requires project reinforcement and confinement evidence.

[REF L007] {ESFI_CITATION}
https://doi.org/{ESFI_DOI} (Section 2 and Fig. 2, PDF pp. 2–3, element formulation).
[REF L047] {PARENT_WALL_CITATION}
https://doi.org/{PARENT_WALL_DOI} (Section 4, p. 5, and Table 1, p. 7, parent element defaults).
Research_Wall_Parameters.json contains the active values and their basis.
"""
from pathlib import Path
import json


def define_materials(ops):
    """Load the adjacent card and convert MPa to kN/m² exactly once."""
    d = json.loads((Path(__file__).parent / 'Research_Wall_Parameters.json').read_text(encoding='utf-8'))
    s, c, f = d['steel'], d['concrete'], d['fsam']
    sk = ('fyp', 'fyn', 'E0', 'bp', 'bn', 'R0', 'cR1', 'cR2', 'a1', 'a2', 'a3', 'a4')
    ck = ('fpcc', 'epcc', 'Ec', 'rc', 'xcrn', 'ft', 'et', 'rt', 'xcrp')
    ops.uniaxialMaterial('SteelMPF', 961001, *[
        s[key] * (1000 if key in ('fyp', 'fyn', 'E0') else 1) for key in sk
    ])
    ops.uniaxialMaterial('ConcreteCM', 961002, *[
        c[key] * (1000 if key in ('fpcc', 'Ec', 'ft') else 1) for key in ck
    ])
    for name, tag in d['fsam_tags'].items():
        rho = d['assumed_rho'][name]
        ops.nDMaterial('FSAM', tag, 0., 961001, 961001, 961002, rho, rho, f['nu'], f['alpha'])
'''
    (destination/'Research_Wall_Materials.py').write_text(material_source,encoding='utf-8')
    cfg['nonlinear_materials_file']='Research_Wall_Materials.py'; cfg['nonlinear_wall_fsam_tags']=tags
    cfg['nonlinear_parameters_reviewed']=False
    cfgfile=destination/names[1]; cfgfile.write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    # The data copy is unchanged other than its config fingerprint; the source is untouched.
    data['config_sha256']=hashlib.sha256(cfgfile.read_bytes()).hexdigest()
    (destination/names[0]).write_text(json.dumps(data,separators=(',',':')),encoding='utf-8')
    return card


_CFG_NAME = 'OpenSees_Complete_Model_Config_V118.json'
_DATA_NAME = 'OpenSees_Complete_Model_Data_V118.json'
_ADDED = ('Research_Wall_Materials.py', 'Research_Wall_Parameters.json')


def apply_peer_research_material(folder, *, declared_by, declare_review):
    """Apply the PEER 2015/12 research wall material to this model folder, in place, with backup.

    [REF R01 PEER Report 2015/12 Appendix B.3; docs/source/components/nonlinear_time_history/material_draft.py.md]
    Writes ``Research_Wall_Materials.py`` and ``Research_Wall_Parameters.json``
    and sets ``nonlinear_materials_file`` and ``nonlinear_wall_fsam_tags`` in the
    model config; ``config_sha256`` in the model data is updated to the new
    config hash. With ``declare_review`` True the flag
    ``nonlinear_parameters_reviewed`` is set and a USER_DECLARED basis (research
    transfer, numerical trial only, not calibration) is recorded; otherwise it
    stays False. Originals are copied to ``PEER_APPLY_BACKUP_<time>`` first.
    Refuses (ValueError, nothing changed) when a project material file is already
    configured. Never approves readiness. Existing modal and gravity evidence
    tied to the old config hash no longer matches and must be re-run.
    """
    import tempfile
    from datetime import datetime
    folder = Path(folder).resolve()
    cfg_path, data_path = folder / _CFG_NAME, folder / _DATA_NAME
    for p in (cfg_path, data_path):
        if not p.is_file(): raise FileNotFoundError(p)
    read = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))
    cfg = read(cfg_path)
    if str(cfg.get('nonlinear_materials_file') or '').strip():
        raise ValueError('A nonlinear_materials_file is already configured; it is not replaced by the PEER research draft.')
    with tempfile.TemporaryDirectory() as scratch:
        card = prepare(folder, Path(scratch) / 'draft')
        stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup = folder / ('PEER_APPLY_BACKUP_' + stamp)
        backup.mkdir()
        existing = [n for n in _ADDED if (folder / n).is_file()]
        for n in (_CFG_NAME, _DATA_NAME, *existing): shutil.copy2(folder / n, backup / n)
        (backup / 'RESTORE_INFO.json').write_text(json.dumps(dict(
            created=stamp, previously_present=existing, added_files=list(_ADDED)), indent=2), encoding='utf-8')
        for n in _ADDED: shutil.copy2(Path(scratch) / 'draft' / n, folder / n)
    cfg['nonlinear_materials_file'] = _ADDED[0]
    cfg['nonlinear_wall_fsam_tags'] = card['fsam_tags']
    cfg['nonlinear_parameters_reviewed'] = bool(declare_review)
    if declare_review:
        cfg['nonlinear_parameters_review_basis'] = dict(
            status='USER_DECLARED', declared_by=str(declared_by), date=datetime.now().date().isoformat(),
            scope='research transfer of PEER 2015/12 Appendix B.3 specimen values; numerical trial only, not calibration',
            limits=card['provenance_limits'])
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding='utf-8')
    data = read(data_path)
    data['config_sha256'] = hashlib.sha256(cfg_path.read_bytes()).hexdigest()
    data_path.write_text(json.dumps(data, separators=(',', ':')), encoding='utf-8')
    return dict(backup_dir=str(backup), fsam_tags=card['fsam_tags'], status=card['status'],
                parameters_reviewed=bool(declare_review))


def restore_peer_apply(backup_dir):
    """Undo ``apply_peer_research_material`` from its backup folder (config, data, added files).

    [REF docs/source/components/nonlinear_time_history/material_draft.py.md]
    """
    backup = Path(backup_dir).resolve()
    info = json.loads((backup / 'RESTORE_INFO.json').read_text(encoding='utf-8'))
    folder = backup.parent
    for n in (_CFG_NAME, _DATA_NAME, *info['previously_present']): shutil.copy2(backup / n, folder / n)
    for n in info['added_files']:
        if n not in info['previously_present'] and (folder / n).exists(): (folder / n).unlink()

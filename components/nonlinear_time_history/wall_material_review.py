"""Compare saved wall material cards without importing a user-supplied Python file.

[REF docs/source/components/nonlinear_time_history/wall_material_review.py.md]
[REF R01, L006, L007, L047; register: components/sections/verified_source_values.py]
"""
import hashlib
import json
import math

from components.sections.verified_source_values import KSI_TO_MPA, get


PEER_AUTHOR = 'Kristijan Kolozvari, Kutay Orakcal, and John W. Wallace'
PEER_TITLE = ('Shear-Flexure Interaction Modeling for Reinforced Concrete Structural Walls '
              'and Columns under Reversed Cyclic Loading')
PEER_PUBLICATION = 'PEER Report 2015/12, University of California, Berkeley (2015)'
PEER_REPORT_URL = 'https://peer.berkeley.edu/publications/2015-12'
ESFI_DOI = '10.1016/j.engstruct.2023.116700'
ESFI_CITATION = ('Kristijan Kolozvari, Cristobal N. Lopez, and Leonardo M. Massone (2023). '
                 'Efficient three-dimensional shear-flexure interaction model for reinforced '
                 'concrete walls. Engineering Structures 294, 116700.')
PARENT_WALL_DOI = '10.1016/j.jobe.2021.102946'
PARENT_WALL_CITATION = ('Kristijan Kolozvari, Kamiar Kalbasi, Kutay Orakcal, and John W. Wallace (2021). '
                       'Three-dimensional shear-flexure interaction model for analysis of non-planar '
                       'reinforced concrete walls. Journal of Building Engineering 44, 102946.')
ESFI_CONSTRUCTOR_URL = 'https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/E_SFI_MVLEM_3D.html'

# Argument names used by the generated driver and references to canonical printed values.
SOURCE_KEYS = {
    'concrete': dict(fpcc='fpc', epcc='ec0', Ec='Ec', rc='ru', xcrn='xcrnu',
                     ft='ft', et='et', rt='rt', xcrp='xcrp'),
    'steel': dict(fyp='fyX', fyn='fyX', E0='Es', bp='byw', bn='byw',
                  R0='R0', cR1='A1', cR2='A2'),
    'fsam': dict(nu='nu', alpha='alfadow'),
}
STRESS_FIELDS = {'fpcc', 'Ec', 'ft', 'fyp', 'fyn', 'E0'}


def _expected(value, key):
    stress_conversion = f'ksi × {KSI_TO_MPA} × 1000'
    if key == 'fpcc':
        return -value.value, f'Negative compression; {stress_conversion}'
    if key == 'cR1':
        return value.value / get('peer_b3.steel.R0').value, 'Printed A1 ÷ R0'
    if key in STRESS_FIELDS:
        return value.value, stress_conversion
    return value.value, 'Direct'


def material_review(root, cards, run_cards=(), card_aliases=()):
    """Return saved value, assignment and reference tables.

    [REF docs/source/components/nonlinear_time_history/wall_material_review.py.md]
    """
    outputs, assignments, files, run_assignments = [], [], [], []
    driver_path = root / 'Research_Wall_Materials.py'
    if driver_path.is_file():
        files.append((driver_path.name, hashlib.sha256(driver_path.read_bytes()).hexdigest(),
                      'Saved Python driver; argument mapping reviewed. Driver was not imported.'))
    for card_path, digest, is_run in (
        [(path, checksum, False) for path, checksum in cards]
        + [(path, checksum, True) for path, checksum in run_cards]
    ):
        try:
            raw = card_path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError('File changed during export')
            card = json.loads(raw)
        except (OSError, ValueError) as exc:
            files.append((card_path.relative_to(root).as_posix(), digest, str(exc)))
            continue
        location = card_path.relative_to(root).as_posix()
        basis = card.get('basis', '')
        files.append((location, digest, card.get('status', basis)))
        peer_basis = basis == 'PEER_2015_12_SINGLE_SOURCE'
        scope = 'Saved run assembly' if is_run else 'Draft driver input'
        model_sha = card.get('serialized_model_sha256')
        for family, tag in (('concrete', 961002), ('steel', 961001), ('fsam', None)):
            card_key = 'wall_' + family if is_run and family in ('concrete', 'steel') else family
            for key, adopted in card.get(card_key, {}).items():
                printed_key = SOURCE_KEYS[family].get(key)
                printed = get(f'peer_b3.{family}.{printed_key}') if peer_basis and printed_key else None
                unit = 'kN/m²' if key in STRESS_FIELDS else '1'
                solver = adopted * 1000 if key in STRESS_FIELDS and isinstance(adopted, (int, float)) else adopted
                if printed is not None:
                    expected, conversion = _expected(printed, key)
                    status = ('Matches printed specimen after conversion'
                              if isinstance(adopted, (int, float)) and math.isclose(
                                  adopted, expected, rel_tol=1e-10, abs_tol=1e-12)
                              else 'Review value against printed specimen')
                else:
                    conversion = 'Optional SteelMPF isotropic hardening inputs' if family == 'steel' and key in (
                        'a1', 'a2', 'a3', 'a4') else 'Review saved basis'
                    status = 'Runtime default or assumption; see saved card'
                outputs.append((location, digest, family, key, tag, printed.printed_value if printed else None,
                                printed.printed_unit if printed else None, adopted, conversion, solver, unit,
                                printed.locator if printed else card.get('citation'), status,
                                PEER_REPORT_URL if printed else card.get('source'), scope, model_sha))
        for name, tag in card.get('fsam_tags', {}).items():
            ratio = card.get('assumed_rho', {}).get(name)
            web = get('peer_b3.rho.rouXw')
            assignments.append((location, digest, name, tag, ratio, ratio,
                                'Matches specimen web ratio' if peer_basis and ratio == web.value else 'Review ratio',
                                'Draft assignment; reinforcement and calibration require project evidence'))
            if peer_basis:
                for axis, source_key in (('rho_x', 'rouXw'), ('rho_y', 'rouYw')):
                    printed = get(f'peer_b3.rho.{source_key}')
                    outputs.append((location, digest, 'fsam', axis, tag, printed.printed_value, printed.printed_unit,
                                    ratio, 'Direct', ratio, '1', printed.locator,
                                    'Specimen web transfer' if ratio == printed.value else 'Review value against printed specimen',
                                    PEER_REPORT_URL, scope, model_sha))
        if is_run:
            for name in ('CoR', 'ThickMod', 'Poisson'):
                printed = get(f'element3d.{name}_default')
                outputs.append((location, digest, 'E-SFI-MVLEM-3D', name, None,
                                printed.printed_value, printed.printed_unit, None, 'Direct', None, '1',
                                'Parent SFI-MVLEM-3D §4, p. 5, and Table 1, p. 7',
                                'Documented constructor default; verify adoption in the selected build',
                                ESFI_CONSTRUCTOR_URL, scope, model_sha))
            for region in card.get('wall_regions', ()):
                reinforcement = region.get('reinforcement', {})
                x = reinforcement.get('fsam_rouX_horizontal')
                y = reinforcement.get('fsam_rouY_vertical')
                tag = region.get('fsam_tag')
                run_assignments.append((location, digest, model_sha, region.get('property'), tag,
                                        region.get('thickness_m'), x, y, region.get('source_region'),
                                        region.get('confinement'), card.get('approval')))
                if peer_basis and region.get('source_region') == 'PEER_B3_WEB_NOT_BOUNDARY':
                    for axis, ratio, source_key in (('rho_x', x, 'rouXw'), ('rho_y', y, 'rouYw')):
                        printed = get(f'peer_b3.rho.{source_key}')
                        outputs.append((location, digest, 'fsam', axis, tag, printed.printed_value, printed.printed_unit,
                                        ratio, 'Direct', ratio, '1', printed.locator,
                                        'Specimen web transfer' if ratio == printed.value else 'Review value against printed specimen',
                                        PEER_REPORT_URL, scope, model_sha))
    return (
        ('Material value schedule', ('Source path', 'SHA-256', 'Material', 'Argument', 'Material tag',
                                     'Printed value', 'Printed unit', 'Saved card value', 'Conversion',
                                     'OpenSees input', 'OpenSees unit', 'Locator', 'Source check', 'Source URL',
                                     'Evidence scope', 'Model SHA-256'), outputs),
        ('Wall draft assignments', ('Source path', 'SHA-256', 'Section', 'FSAM tag', 'Horizontal ratio',
                                    'Vertical ratio', 'Source check', 'Status'), assignments),
        ('Wall material files', ('Source path', 'SHA-256', 'Status'), [*files, *card_aliases]),
        ('Run wall assignments', ('Source path', 'SHA-256', 'Model SHA-256', 'Section', 'FSAM tag',
                                  'Thickness (m)', 'Horizontal ratio', 'Vertical ratio',
                                  'Source region', 'Confinement', 'Approval'), run_assignments),
        ('Wall references', ('Reference', 'Locator', 'Application', 'DOI or report URL'), (
            (f'{PEER_AUTHOR}. {PEER_TITLE}. {PEER_PUBLICATION}.', 'Appendix B.3, printed pp. 89–91; PDF pp. 102–104',
             'RW-A15-P10-S78 specimen inputs for SteelMPF, ConcreteCM and FSAM web transfer.', PEER_REPORT_URL),
            (ESFI_CITATION, 'Section 2 and Fig. 2, PDF pp. 2–3', '3D wall formulation. See run assignment JSON for the adopted options.',
             f'https://doi.org/{ESFI_DOI}'),
            (PARENT_WALL_CITATION, 'Section 4, p. 5, and Table 1, p. 7',
             'Parent element parameters. The out-of-plane Poisson ratio is distinct from the FSAM friction coefficient.',
             f'https://doi.org/{PARENT_WALL_DOI}'),
            ('David Naish, Andy Fry, Ron Klemencic, and John W. Wallace (2013). Reinforced Concrete Coupling Beams—Part II: Modeling. ACI Structural Journal 110(6), 1067–1076.',
             'Table 1 and Figs. 5–10', 'Coupling-beam stiffness, anchorage and cyclic model benchmark. No input transferred.',
             'https://doi.org/10.14359/51686161'),
        )),
    )

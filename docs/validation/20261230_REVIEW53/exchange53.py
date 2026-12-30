"""Cross-reference decisions to existing Studio and IFC models without editing them.
[REF docs/source/docs/validation/20261230_REVIEW53/exchange53.py.md]
"""
import csv
import hashlib
import re
import sys
from zipfile import ZipFile
from pathlib import Path

BASE = Path(__file__).resolve().parents[3]
PUBLIC = BASE / 'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_52'


def rows(path):
    with path.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def mapping(folder):
    receivers = {('BEAM-'+r['beam'], int(r['storey'])) for r in rows(folder/'ReceiverZones53.csv')}
    assert len(receivers) == 56
    openings = {(r['layout'], 'COUPLING-'+r['opening'], int(r['storey'])):r['object']
                for r in rows(folder/'CouplingElastic.csv')}
    assert len(openings) == 700
    result = []
    for item in rows(PUBLIC/'Interfaces52.csv'):
        study, layout = item['study'], item['layout']
        source = (PUBLIC/'B21_M5_Studio_Revit.zip' if study.endswith('B21') else
                  Path(__file__).parents[1]/'20261230_OUTRIGGER_BEAMS/Trial1_IFC.zip')
        with ZipFile(source) as package:
            data = package.read(item['ifc_file'])
        assert hashlib.sha256(data).hexdigest() == item['ifc_sha256']
        lines = data.decode().splitlines()
        levels = {}
        for line in lines:
            if '=IFCRELCONTAINEDINSPATIALSTRUCTURE(' in line:
                level = int(re.search(r"Members (\d+)", line)[1])
                for ref in line.split(',(#')[1].split(')')[0].split(',#'):
                    assert ref not in levels
                    levels[ref] = level
        unique, tags = set(), set()
        for line in lines:
            if not line.startswith('#') or (ref:=line.split('=')[0][1:]) not in levels:
                continue
            s = levels[ref]
            guid, _, family, tag = re.findall(r"'([^']*)'", line)
            assert len(guid) == 22 and guid not in unique and tag not in tags
            unique.add(guid)
            tags.add(tag)
            if family == 'SLAB':
                continue
            key = {'PLATE':'W2','WALL':'W1','FVD':'F1','BRACE':'B1','COUPLING':'H1'}.get(family)
            if family == 'COLUMN':
                key = 'C1' if s <= 12 else 'C2' if s <= 14 else 'C3'
                if tag in ('COLUMN-193','COLUMN-199'):
                    assert s == 25
                    key = 'C4'
            if family == 'BEAM':
                key = 'R1' if (tag, s) in receivers else 'B3'
            assert key and 1 <= s <= 25
            # A coupling recorder number can also exist as a different frame member.
            recorder = openings[layout,tag,s] if family == 'COUPLING' else ''
            result.append(dict(model=item['ifc_file'], storey=s, tag=tag, guid=guid,
                               coupling_recorder=recorder, review=key))
        assert len(unique) == len(levels) == 2100 + int(item['braces']) + int(item['devices'])
        assert sum(r['model'] == item['ifc_file'] for r in result) == len(levels) - 350
    assert sum(r['review']=='R1' for r in result) == 448
    return result


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    records = mapping(folder)
    with (folder/'Exchange53.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer = csv.DictWriter(stream, list(records[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)
    print(len(records))

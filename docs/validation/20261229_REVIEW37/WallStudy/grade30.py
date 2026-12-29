"""Check exported sampled cut peaks with scalar arithmetic. Run after wall30.py.

The alternate 335 MPa value is a hypothetical sensitivity, never a grade assignment.
Only the governing sample at the nominal grade is revisited for each window and
schedule. A different yield strength can move the controlling time or location.
"""
import csv
import math
from pathlib import Path

here = Path(__file__).resolve().parent


def rows(name):
    with (here / ('Wall' + name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)


def evaluate(row):
    n, m, v, thickness, length, fy = (float(row[key]) for key in
        ['axial_kN', 'moment_kNm', 'shear_kN', 'plate_mm', 'width_mm', 'fy_MPa'])
    area = thickness * length
    a = (1000 * n / area) ** 2
    b = 4e6 * abs(m) / (area * length)
    tau = 1000 * abs(v) / area

    def interaction(yield_mpa):
        f = .9 * yield_mpa
        r = math.sqrt(max(f * f - 3 * tau ** 2, f * f * 1e-9))
        return max(a / r ** 2 + b / r, tau / (.6 * f))

    # At interaction = 1, r^2 - b*r - a = 0. Enforce the shear limit separately.
    required_r = (b + math.sqrt(b ** 2 + 4 * a)) / 2
    min_fy = max(math.hypot(required_r, math.sqrt(3) * tau), tau / .6) / .9
    if not math.isclose(interaction(fy), float(row['interaction']), rel_tol=1e-10):
        raise ValueError(row)
    if not math.isclose(interaction(min_fy), 1., rel_tol=1e-10):
        raise ValueError(row)
    return dict(layout=row['layout'], motion=row['motion'], direction=row['direction'],
                schedule=row['schedule'], cut=row['cut'], record_s=row['record_s'],
                plate_mm=thickness, assumed_Fy_MPa=fy, interaction=interaction(fy),
                sample_Fy_at_unity_MPa=min_fy, hypothetical_335_MPa=interaction(335),
                run=row['run'], basis='Same nominal-governing sample only. Fixed P36 actions. Grade unverified.')


if __name__ == '__main__':
    trials = {r['run']: r for r in rows('Trial')}
    data = []
    for cut in rows('Cuts'):
        item = evaluate(cut)
        if cut['governs'] == 'True':
            if not math.isclose(float(trials[cut['run']][cut['schedule']]), item['interaction'], rel_tol=1e-10):
                raise ValueError(cut)
            data.append(item)
    expected=4*sum(int(r["channels"])>=3 for r in trials.values())
    if len(data) != expected or len({(r['run'], r['schedule']) for r in data}) != expected:
        raise ValueError('Expected four schedules for each in-plane history.')
    with (here / 'WallGrade.csv').open('w', encoding='utf8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(data)
    print(max((r for r in data if r['schedule'] == 'fifth40'), key=lambda r: r['interaction']))

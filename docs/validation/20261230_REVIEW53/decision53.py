"""Write the research comparison and supporting references. No model writes.
[REF docs/source/docs/validation/20261230_REVIEW53/decision53.py.md]
"""
import csv
from pathlib import Path
import sys

DATA = [
    ('C1','Column','1–12','1400 square · 56Ø40','S1 PMM 0.836 · gross 1.404 at M45','Open · axial stress'),
    ('C2','Column','13–14','1300 square · 40Ø40','PMM bound 0.98134 · 11 legs','Check taper and joints'),
    ('C3','Column','15–25','1300 square · 24Ø40','PMM bound 0.92048 · 7 legs','Check taper and joints'),
    ('C4','193 / 199','25','24Ø40 · Ø16 ties at 75','Bounds 0.78028 / 0.84085','Within saved bounds'),
    ('B1','Brace','13 / 25','CHS 482.6 × 21','T 0.93731 · C 0.96532','Open · receiver demand'),
    ('B2','Brace alternative','13 / 25','CHS 457 × 22','T 0.94942 · C 0.98789','Open · less reserve'),
    ('B3','Other beams','1–25','Keep Trial 1 schedule below','Upper beam reduction unsupported','Keep transition sizes'),
    ('R1','Receiver with B1','13 / 25','1100 × 1150 · Ø16 at 75','30% residual · 0.93901 to 0.94735','Open · conditional'),
    ('R2','Receiver with B1','13 / 25','Same section · no residual','0% residual · 1.31788 to 1.32980','Open · shear + torsion'),
    ('H1','Coupling','1–25','600 × 1500 · model input','M2 turn 0.19275 · shear 1.14945','Open · combined 1.47899'),
    ('H2','Coupling option','1–25','600 × 1500–1800 · Fe500','Sampled 0.93572 · gross 1.81762','Open · fit and shear'),
    ('W1','Wall','1–25','600 gross including steel','Shared strain in saved model','Keep baseline'),
    ('W2','Plate option','1–7','80/70/65/55/55/40/40','36 mm above · installed peak 1.64333','Open · fixed actions'),
    ('F1','FVD','13 / 25','Cd 5200 · α 0.4 both levels','M2 / M4 / M6 · 20 / 20 / 40','Open · response coverage'),
]
SOURCES = [
    ('NBC 105:2025','Annex A §§2, 4.1–4.3, 5.5.2 and Annex B §6',
     'Materials, reinforcement, spacing and diagonal load path. Steel frame provisions are a comparison for the hybrid system.',
     'https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf'),
    ('Jnaid, Concordia, 2018','Chapter 3 and section 4.3',
     'OpenSees Steel02 outrigger diagonals. The referenced modelling approach uses rotational springs and rigid offsets.',
     'https://spectrum.library.concordia.ca/id/eprint/984330/1/Jnaid_PhD_F2018.pdf'),
    ('Lin and Takeuchi, 17WCEE','Paper 2g-0005, section 2',
     'Pin-ended vertical BRBs in a simplified OpenSees outrigger. Rigid moment transfer at the truss root.',
     'https://wcee.nicee.org/wcee/article/17WCEE/2g-0005.pdf#page=2'),
    ('Uriz and Mahin, PEER 2008/08','Brace modelling',
     'Distributed plasticity and initial imperfection for global buckling. This is general brace evidence.',
     'https://peer.berkeley.edu/sites/default/files/web_peer808_uriz_patxi_uriz_stephen_a._mahin.pdf'),
    ('ANSI/AISC 341-22','F2.3(b), F2.6c(3)',
     'Postbuckling compression ceiling and flexure or rotation accommodation. Supplementary mechanism only.',
     'https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf'),
    ('OpenSeesPy','zeroLength directions',
     'Directions 4, 5 and 6 refer to local rotations. Actual directions come from the model source.',
     'https://openseespydoc.readthedocs.io/en/latest/src/ZeroLength.html'),
    ('IS 16700:2023 base PDF','8.5.8, PDF page 15',
     'Supplementary shear stress. Project uses 2 MPa. Subject to verification of 2025 Amendment 1.',
     'https://www.services.bis.gov.in/tmp/CED20920094_14092023_1.pdf#page=15'),
    ('NIST GCR 11-917-11','Special structural walls and coupling beams',
     'Congestion, diagonal reinforcement, confinement and anchorage within wall ends.',
     'https://nehrp.nist.gov/pdf/nistgcr11-917-11.pdf'),
]


def write(path, fields, data):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(fields.split())
        w.writerows(data)


if __name__ == '__main__':
    root = Path(sys.argv[1])
    write(root/'Decision53.csv', 'id member level option check status', DATA)
    write(root/'Sources53.csv', 'reference section use link', SOURCES)

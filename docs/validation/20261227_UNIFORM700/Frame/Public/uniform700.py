"""Run the U700 frame check once, then reuse the same forces for sizing.
No additional structural analysis is performed by the sizing step.
"""
from pathlib import Path
import argparse
from frame import gather, run

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study',type=Path)
    parser.add_argument('dest',type=Path)
    parser.add_argument('--extra',action='store_true',help='Include the existing capped comparison in the initial report only')
    args=parser.parse_args()
    if not __debug__: raise RuntimeError('Run with Python assertions enabled.')
    args.dest.mkdir(exist_ok=False,parents=True)
    parts=gather(args.study,[f'M{i}' for i in range(7)],False,args.dest)
    run(parts,args.dest,False,args.extra)
    from recover700 import solve
    solve(parts,args.dest)

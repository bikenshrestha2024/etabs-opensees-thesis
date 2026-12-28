"""Rerun the exact beam search from each retained zone envelope and compare the selected patterns."""
import argparse,json
from run import HERE,direct,configure,pick_lines
from audit import read,close

def compare(folder):
    q=json.loads((folder/'Demand.json').read_bytes())
    bars=pick_lines(q)
    n=0
    for row in read(folder,'Beams'):
        for face,which in zip(('top','bottom'),(0,1)):
            pattern=bars[row['beam']][row['zone']][which]
            assert pattern.count==int(row[face+'_outer'])+int(row[face+'_inner'])
            assert pattern.outer==int(row[face+'_outer'])
            close(pattern.diameter,row[face+'_diameter_mm'])
            close(pattern.shift,row['inward_mm'])
            close(pattern.extra,row[face+'_extra_gap_mm'])
            n+=1
    print(folder.name, n, 'face schedules identical',flush=True)

if __name__=='__main__':
    configure()
    cli=argparse.ArgumentParser()
    cli.add_argument('branch',nargs='+',choices=('Base/Direct','Common/Direct','Common/AnnexB'))
    for branch in cli.parse_args().branch:compare(HERE/branch)

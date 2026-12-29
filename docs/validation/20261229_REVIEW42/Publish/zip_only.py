"""Stage one distinct verified ZIP independently of single-writer report indexes."""
import one
import sys
import msvcrt
import subprocess
def stage(layout, axis):
    assert layout in ('M1','M2','M3','M4','M5','M6','M0') and axis in ('XY','YX')
    name=layout+'_'+axis
    with (one.here/(name+'.lock')).open('a+b') as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        record=one.check(layout,axis,name)
        label=record['label']
        assert not (one.verified/(label+'.json')).exists()
        assert not (one.here/record['page']).exists()
        assert not list(one.verified.glob('*/'+label+'.zip'))
        assert subprocess.check_output(['git','remote','get-url','origin'],text=True).strip()==one.ra.REMOTE
        one.ra.readback=one.download
        one.guard(layout,axis,label)
        info=one.ra.publish(record['folder'],label,'window',axis,one.verified)
        one.verify_readback(info)
        assert info['member_sha256']==record['src']['member_sha256'] and info['model']==record['card']['model_sha256']
if __name__=='__main__':stage(*sys.argv[1:])

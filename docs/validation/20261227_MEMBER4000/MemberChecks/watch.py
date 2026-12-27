"""Postprocess only completed layouts. Run from repository root."""
from time import monotonic, sleep
import check as c
if __name__=='__main__':
    assert __debug__
    elapsed=monotonic()
    remaining=['M0','M1','M3','M5','M2','M4','M6']
    while remaining:
        if monotonic()-elapsed>2400:raise TimeoutError(remaining)
        ready=[x for x in remaining if (c.ROOT/'Done'/x).exists() and (c.ROOT/'Done'/x).stat().st_size==64]
        if not ready:
            sleep(5);continue
        for name in ready:
            dest=c.HERE/name/'Summary.csv'
            if not dest.exists() or c.read(dest)[0]['model_sha256']!=(c.ROOT/'Done'/name).read_text():
                c.run(name)
            remaining.remove(name)
    c.combine(c.BATCH)

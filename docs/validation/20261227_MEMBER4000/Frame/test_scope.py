"""Member scope invariants. Reject old receiver and host rows before design."""
import forces as f
from types import SimpleNamespace
assert f.LAYOUTS==tuple('M'+str(i)for i in range(7))
assert list(f.BRACES.values())==[0,20,0,56,36,112,72]
assert list(f.HOSTS.values())==[0,0,20,0,20,0,40]
cfg=dict(member_scope=dict(study="Member4000",layout="M2",hardware_mass=False),
         outrigger_layout=dict(variant="M2",damped=True))
f.scope(cfg,"M2")
for fake in ({**cfg,"connection_weights":{}},{**cfg,"member_scope":dict(cfg["member_scope"],hardware_mass=True)},
             {**cfg,"outrigger_layout":dict(cfg["outrigger_layout"],damped=False)}):
    try:f.scope(fake,"M2")
    except AssertionError:pass
    else:raise RuntimeError("stale connection or FVD branch was accepted")
a={"frames":[{"object":str(i)}for i in range(5)]}
f.checked_places(a,{0:0,1:1,3:2},["2","4"])
for invalid in ({0:0,1:1,2:2,3:3},{0:0,1:1},{0:1,1:1,3:2}):
    try:f.checked_places(a,invalid,["2","4"])
    except AssertionError:pass
    else:raise RuntimeError("stale elastic output or duplicate rows were accepted")
print("PASS seven layouts, no fittings, host omission and force identities")

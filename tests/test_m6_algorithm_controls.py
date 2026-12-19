from tools.kobe_recovery.m6_algorithm_controls import Strategy
from tools.kobe_recovery.m6_recovery_report import matrix_controls,solver_controls
import pytest

@pytest.mark.parametrize("name,expected",[("baseline","Newton"),("search","NewtonLineSearch"),("krylov","KrylovNewton"),("bisection","NewtonLineSearch")])
def test_algorithm_selection_does_not_change_tolerance(name,expected):
    class Fake:
        def algorithm(self,*args):return args
        def getTime(self):return 1.5
        def testIter(self):return 49
        def analyze(self,n,dt):return -3
    op=Strategy(Fake(),name)
    choice=op.algorithm("Newton")
    assert choice[0]==expected
    if name=="bisection":
        assert choice[1:]==("-type","Bisection","-maxIter",20)
    assert op.analyze(1,.01)==-3
    assert op.calls==[(.5,.01,expected,-3,49)]
    assert op.algorithm("NewtonLineSearch")[0]=="NewtonLineSearch"


def test_reject_wrong_region_or_attempt_count():
    def skip(*args):pass
    def record(key):
        return dict(node=19579,model="source",fit="original",split=1,changes=40,end=2.9,name="krylov",csv_sha256="hash",calls=[],attempts=1)
    with pytest.raises(ValueError,match="Unmatched"):
        matrix_controls(record,skip,"source")
    with pytest.raises(ValueError,match="Solver log"):
        solver_controls(record,skip,"source")


def test_pairing_uses_only_common_clock_and_reference_peak(tmp_path):
    from tools.kobe_recovery.m6_recovery_report import paired
    fields="time_s,watch_m,base_X_kN,base_Y_kN,base_Z_kN\n"
    common="2.935,-10,-10,-10,-10\n"
    for name,rows in (("baseline","1,5,5,5,5\n"),("krylov","0.5,80,80,80,80\n1,6,6,6,6\n")):
        (tmp_path/name).write_text(fields+rows+common)
    def get_file(key):
        return tmp_path/("krylov" if "krylov" in key else "baseline")
    result=paired(get_file)
    assert result[0][2:]==[2,.1,.1,.1,.1]
    (tmp_path/"baseline").write_text(fields+common+common)
    with pytest.raises(ValueError,match="collision"):
        paired(get_file)

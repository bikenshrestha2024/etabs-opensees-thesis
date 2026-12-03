"""Behaviour tests for the stateful concrete driver (L060 Sec. 3.9). Compression-positive API: eps>0 compression, stress>0 compression."""
import math
import pytest
from components.sections import concrete_cyclic_driver_chang_mander_1994 as D
from components.sections import concrete_cyclic_rules_chang_mander_1994 as R

P = D.ConcreteParams(ec=27000.0, e_cc=0.002, f_cc=30.0, r_c=3.0, x_cr_c=2.0, e_t=0.0001, f_t=3.0, r_t=1.0, x_cr_t=10.0)


def run(history, step=2e-5):
    m = D.ConcreteCyclicModel(P)
    out, e = [], 0.0
    for tgt in history:
        n = max(1, int(abs(tgt - e) / step))
        for k in range(1, n + 1):
            out.append((e + (tgt - e) * k / n, m.set_strain(e + (tgt - e) * k / n), m.rule))
        e = tgt
    return m, out


def test_monotonic_compression_matches_envelope():
    m = D.ConcreteCyclicModel(P)
    for e in (0.0005, 0.001, 0.002, 0.004):
        assert m.set_strain(e) == pytest.approx(R.compression_envelope(e, P.ec, P.e_cc, P.f_cc, P.r_c, P.x_cr_c)[0], rel=1e-9)
    assert m.rule == 1


def test_monotonic_tension_matches_envelope():
    m = D.ConcreteCyclicModel(P)
    for e in (-0.00005, -0.0001):
        assert m.set_strain(e) == pytest.approx(-R.tension_envelope(e, 0.0, P.ec, P.e_t, P.f_t, P.r_t, P.x_cr_t)[0], rel=1e-9)
    assert m.rule == 2


def test_compression_reversal_flow_3_9_8_2():
    m, out = run([0.003, -0.0003, 0.005, -0.0006])
    assert m.rule_log[:5] == [1, 3, 9, 8, 2] and m.rule_log[-1] in (3, 9, 8, 2, 6)
    assert m.rule_log[5:9] == [4, 10, 7, 1]


def test_tension_reversal_flow_2_4_10_7_1():
    m, out = run([0.003, -0.0003, 0.005])
    assert m.rule_log == [1, 3, 9, 8, 2, 4, 10, 7, 1]


def test_tension_reversal_without_compression_memory_uses_zero_stress_rule():
    m, out = run([-0.00015, 0.004])
    assert m.rule_log == [2, 4, 13, 1]


def test_stress_is_continuous_through_all_rule_changes():
    m, out = run([0.003, -0.0003, 0.004, -0.0002, 0.0035])
    for (e0, s0, _), (e1, s1, _) in zip(out, out[1:]):
        assert abs(s1 - s0) < 1.5 * P.ec * abs(e1 - e0) + 1e-6


def test_returns_to_compression_envelope_after_cycle():
    m, out = run([0.003, -0.0003, 0.006])
    e, s, r = out[-1]
    assert r == 1
    assert s == pytest.approx(R.compression_envelope(e, P.ec, P.e_cc, P.f_cc, P.r_c, P.x_cr_c)[0], rel=1e-6)


def test_partial_reversal_on_rule_3_uses_rule_7_star():
    m, out = run([0.003, 0.0012, 0.003])
    assert m.rule_log[:3] == [1, 3, 7]


def test_partial_reversal_on_rule_9_uses_rules_11_and_12():
    m, out = run([0.003, -0.00005, 0.0])
    assert 11 in m.rule_log


def test_spalling_enters_rule_5_and_zero_stress():
    m = D.ConcreteCyclicModel(P)
    m.set_strain(0.02)
    assert m.rule == 5 and m.stress == 0.0


def test_unsupported_reversal_is_refused():
    m = D.ConcreteCyclicModel(P)
    m.set_strain(0.02)
    with pytest.raises(NotImplementedError):
        m.set_strain(0.015)


def test_post_cracking_rules_6_13_14_15():
    m = D.ConcreteCyclicModel(P)
    for e in (0.003, -0.004):
        m.set_strain(e)
    assert m.cracked and m.rule == 6 and m.stress == 0.0
    for e in (0.0, 0.002, 0.0015, 0.0018):
        m.set_strain(e)
    assert m.rule_log[-4:] == [13, 14, 15, 13] or m.rule_log[-3:] == [13, 14, 15]


def test_explicit_rules_1_2_5_6():
    assert D.rule_1(0.001, P)[0] == pytest.approx(R.compression_envelope(0.001, P.ec, P.e_cc, P.f_cc, P.r_c, P.x_cr_c)[0])
    assert D.rule_2(-0.00005, P)[0] < 0.0
    assert D.rule_5(0.01, P) == (0.0, 0.0)
    assert D.rule_6(-0.005, P) == (0.0, 0.0)
    with pytest.raises(ValueError):
        D.rule_5(0.001, P)
    with pytest.raises(ValueError):
        D.rule_6(-0.00005, P)

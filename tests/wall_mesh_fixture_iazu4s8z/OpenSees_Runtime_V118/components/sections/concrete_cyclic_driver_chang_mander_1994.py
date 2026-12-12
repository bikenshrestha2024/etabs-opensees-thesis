"""Stateful rule-selection driver for the Chang and Mander (1994) cyclic concrete model, Sec. 3.9 (Rules 1 to 15), comparison only.

[REF L060 Chang and Mander 1994, NCEER-94-0006, Sec. 3.9.1-3.9.6, Eqs. 3-124 to 3-201, Figs. 3-27 to 3-33]
[REF components/sections/concrete_cyclic_rules_chang_mander_1994.py (rule geometry), components/sections/concrete_chang_mander_1994.py (unloading regression)]
[REF docs/source/components/sections/concrete_cyclic_driver_chang_mander_1994.py.md]

Strain controlled; API sign convention is the rule module's: compression positive (strain and stress), tension negative.
``ConcreteCyclicModel.set_strain(eps)`` returns the stress and sets ``rule``; ``rule_log`` lists every rule entered.
Flow implemented (text of Sec. 3.9 and Figs. 3-31 to 3-33):
  compression-envelope reversal   1 -> 3 -> 9 -> 8 -> 2      (cracked: 1 -> 3 -> 6)
  tension-envelope reversal       2 -> 4 -> 10 -> 7 -> 1      (no compression memory: zero stress until e = 0, then 1)
  partial reversal on 3 / 4       3 -> 7* -> 1,  4 -> 8* -> 2  (Eqs. 3-182 to 3-195; logged as 7 / 8)
  partial reversal on 9           9 -> 11 -> 10 (point B, Eq. 3-196), 11 -> 12 -> 9 (back to A)
  post-cracking                   6 -> 13 -> 7 -> 1, reversal 13 -> 14 -> 6, 14 -> 15 -> 13
  spalling / cracking             1 -> 5 beyond the spalling strain, 2 -> 6 beyond the cracking strain
Interpretations (explicit):
- Tension memory and origin shift follow Eqs. 3-170 to 3-174: if the stored tension ductility is below the compression ductility the origin is reset to zero and the
  target is x_c e_t on the envelope; otherwise the shifted origin of Eq. 3-173 is used (compression plastic strain enters as a negative strain in the tension-positive axis).
- A spalled compression excursion is treated as having no compression memory.
- Reversals not defined in the report raise NotImplementedError: from rule 5, on 7*/8*, 10, 7, 8 and on 9/11/12 without compression memory.
Nothing is applied to the building model.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import concrete_chang_mander_1994 as C
from . import concrete_cyclic_rules_chang_mander_1994 as R


@dataclass(frozen=True)
class ConcreteParams:
    """Envelope parameters in one consistent unit system; e_cc, f_cc, e_t, f_t are magnitudes. [REF L060 Eq. 3-124 to 3-144]"""
    ec: float
    e_cc: float
    f_cc: float
    r_c: float
    x_cr_c: float
    e_t: float
    f_t: float
    r_t: float
    x_cr_t: float


def _degenerate(seg: R.Segment) -> bool:
    sec = (seg.f_f - seg.f_i) / (seg.e_f - seg.e_i)
    return abs(sec - seg.E_i) <= 1e-9 * (abs(seg.E_i) + abs(sec)) or abs(seg.E_f - sec) <= 1e-12 * (abs(sec) + 1.0) and abs(seg.E_i - sec) <= 1e-9 * (abs(sec) + 1.0)


def seg_stress(seg: R.Segment, e: float) -> float:
    """Transition-curve stress, tolerant of straight segments. [REF L060 Eq. 3-145 to 3-149]"""
    if e == seg.e_i or seg.e_f == seg.e_i:
        return seg.f_i
    if _degenerate(seg):
        return seg.f_i + seg.E_i * (e - seg.e_i)
    return seg.stress(e)


def seg_tangent(seg: R.Segment, e: float) -> float:
    """dF/de of the transition curve, E_I + A (R+1)|e - eI|^R. [REF L060 Eq. 3-146]"""
    if seg.e_f == seg.e_i or _degenerate(seg):
        return seg.E_i
    sec = (seg.f_f - seg.f_i) / (seg.e_f - seg.e_i)
    r = (seg.E_f - sec) / (sec - seg.E_i)
    a = (sec - seg.E_i) / abs(seg.e_f - seg.e_i) ** r
    return seg.E_i + a * (r + 1.0) * abs(e - seg.e_i) ** r


def _tp(e, f, E):
    """Tension-positive magnitudes -> compression-positive signed point."""
    return (-e, -f, E)


@dataclass
class ConcreteCyclicModel:
    """Fifteen-rule cyclic concrete, compression positive. [REF L060 Sec. 3.9, Fig. 3-33]"""
    p: ConcreteParams
    eps: float = 0.0
    stress: float = 0.0
    rule: int = 0
    e_o: float = 0.0
    cracked: bool = False
    rule_log: list = field(default_factory=list)

    def __post_init__(self):
        self._seg = None
        self._target = None
        self._dir = 0
        self._ecmax = 0.0
        self._tens = None
        self._u = None          # compression unloading data of the last compression reversal
        self._T = None          # tension unloading data used by rules 9/8 or 4/10
        self._c = {}

    # ---- envelopes (compression-positive stress) ---------------------------------------------------------------------
    def _fc(self, e):
        q = self.p
        return R.compression_envelope(e, q.ec, q.e_cc, q.f_cc, q.r_c, q.x_cr_c)

    def _ft(self, e_t):
        q = self.p
        return R.tension_envelope(e_t, self.e_o, q.ec, q.e_t, q.f_t, q.r_t, q.x_cr_t)

    def _go(self, rule, seg=None, target=None):
        self.rule, self._seg, self._target = rule, seg, target
        self.rule_log.append(rule)

    def _comp_memory(self):
        if self._ecmax <= 0.0:
            return None
        q = self.p
        f_un = self._fc(self._ecmax)[0]
        if f_un <= 0.0:
            return None
        u = C.compression_unloading(self._ecmax, f_un, q.e_cc, q.ec)
        u["e_un"], u["f_un"] = self._ecmax, f_un
        return u

    def _comp_targets(self, u):
        f_re, E_re = self._fc(u["e_re"])
        return (u["e_un"], u["f_new"], u["E_new"]), (u["e_re"], f_re, E_re)

    # ---- reversal handling -------------------------------------------------------------------------------------------
    def _reverse(self):
        r, q, e, f = self.rule, self.p, self.eps, self.stress
        if r == 1:
            u = C.compression_unloading(e, f, q.e_cc, q.ec)
            u["e_un"], u["f_un"] = e, f
            self._u = u
            self._go(3, R.rule_3((e, f), (u["e_pl"], u["E_pl"]), q.ec), u["e_pl"])
        elif r == 2:
            et, ft = -e, -f
            T = C.tension_unloading(et, ft, self.e_o, q.e_t, q.ec)
            T["e_un"], T["f_un"] = et, ft
            self._T = T
            self._tens = {"x_u": R.tension_ductility(et, self.e_o, q.e_t), "f_un": ft, "E_sec": T["E_sec"]}
            self._go(4, R.rule_4((e, f), (-T["e_pl"], T["E_pl"]), q.ec), -T["e_pl"])
        elif r == 3:
            u = self._u
            m = R.modified_rule_new_point(u["e_un"], u["f_un"], u["df"], e, u["e_pl"], u["de"], f)
            f_re, E_re = self._fc(m["e_re"])
            s1, s2 = R.rule_7_star((e, f), (u["e_un"], m["f_new"], m["E_new"]), (m["e_re"], f_re, E_re), q.ec)
            self._c["star"] = (s2, m["e_re"], 1)
            self._go(7, s1, u["e_un"])
        elif r == 4:
            T = self._T
            m = R.modified_rule_new_point(T["e_un"], T["f_un"], T["df"], -e, T["e_pl"], T["de"], -f)
            f_re, E_re = self._ft(m["e_re"])
            s1, s2 = R.rule_7_star((e, f), _tp(T["e_un"], m["f_new"], m["E_new"]), _tp(m["e_re"], f_re, E_re), q.ec)
            self._c["star"] = (s2, -m["e_re"], 2)
            self._go(8, s1, -T["e_un"])
        elif r == 9:
            u = self._u
            cm = self._comp_memory()
            if cm is None:
                raise NotImplementedError("reversal on rule 9 without compression memory is not defined in L060")
            T = self._T
            new, re = self._comp_targets(cm)
            seg10 = R.rule_10((-T["e_pl"], T["E_pl"]), new)
            e_b = R.rule_11_target(e, u["e_pl"], -T["e_un"], new[0], -T["e_pl"])
            f_b, E_b = seg_stress(seg10, e_b), seg_tangent(seg10, e_b)
            A = (e, f, seg_tangent(self._seg, e))
            self._c["AB"] = {"A": A, "B": (e_b, f_b, E_b), "seg10": seg10, "new": new, "re": re,
                             "seg9_rest": R.Segment(*A, *_tp(T["e_un"], T["f_new"], T["E_new"]))}
            self._go(11, R.Segment(e, f, q.ec, e_b, f_b, E_b), e_b)
        elif r == 11:
            AB = self._c["AB"]
            self._go(12, R.Segment(e, f, q.ec, *AB["A"]), AB["A"][0])
        elif r == 12:
            AB = self._c["AB"]
            self._go(11, R.Segment(e, f, q.ec, *AB["B"]), AB["B"][0])
        elif r == 6:
            cm = self._comp_memory()
            if cm is None:
                self._c["zero"] = True
                self._go(13, None, 0.0)
            else:
                new, re = self._comp_targets(cm)
                self._c.update(cm=cm, new=new, re=re, zero=False)
                self._go(13, R.rule_13(e, new), new[0])
        elif r == 13 and self._seg is not None:
            cm = self._c["cm"]
            self._c["A13"] = (e, f, seg_tangent(self._seg, e))
            self._c["seg13"] = self._seg
            e_b = R.rule_14_target(e, f, cm["E_sec"])
            self._go(14, R.rule_14(e, f, q.ec, e_b), e_b)
        elif r == 14:
            A = self._c["A13"]
            self._go(15, R.rule_15(e, f, q.ec, *A), A[0])
        elif r == 15:
            self._go(14, R.rule_14(e, f, q.ec, self._c["seg14_target"]), self._c["seg14_target"])
        else:
            raise NotImplementedError(f"reversal from rule {r} is not defined in L060 Sec. 3.9")

    # ---- targets reached ---------------------------------------------------------------------------------------------
    def _on_target(self):
        r, q = self.rule, self.p
        star = self._c.get("star")
        if r in (7, 8) and star is not None and self._seg is not star[0]:
            self._go(r, star[0], star[1])
        elif r in (7, 8) and star is not None:
            self._c.pop("star")
            self._go(star[2])
        elif r == 3:
            self._after3()
        elif r == 9:
            T = self._T
            f_re, E_re = self._ft(T["e_re"])
            self._go(8, R.rule_8(_tp(T["e_un"], T["f_new"], T["E_new"]), _tp(T["e_re"], f_re, E_re)), -T["e_re"])
        elif r == 8:
            self._go(2)
        elif r == 4:
            cm = self._comp_memory()
            T = self._T
            if cm is None:
                self._c["zero"] = True
                self._go(13, None, 0.0)
            else:
                new, re = self._comp_targets(cm)
                self._c["new10"], self._c["re10"] = new, re
                self._go(10, R.rule_10((-T["e_pl"], T["E_pl"]), new), new[0])
        elif r == 10:
            self._go(7, R.rule_7(self._c["new10"], self._c["re10"]), self._c["re10"][0])
        elif r == 7:
            self._go(1)
        elif r == 11:
            AB = self._c["AB"]
            self._go(10, AB["seg10"], AB["new"][0])
            self._c["new10"], self._c["re10"] = AB["new"], AB["re"]
        elif r == 12:
            AB = self._c["AB"]
            self._go(9, AB["seg9_rest"], -self._T["e_un"])
        elif r == 13:
            if self._c.get("zero"):
                self._go(1)
            else:
                self._go(7, R.rule_7(self._c["new"], self._c["re"]), self._c["re"][0])
        elif r == 14:
            self._c["seg14_target"] = self._target
            self._go(6)
        elif r == 15:
            self._go(13, self._c["seg13"], self._c["new"][0])
        else:
            raise NotImplementedError(f"target of rule {r}")

    def _after3(self):
        q, u = self.p, self._u
        if self.cracked:
            self._go(6)
            return
        x_c = u["e_un"] / q.e_cc
        t = self._tens
        if t is None or t["x_u"] < x_c:
            self.e_o = 0.0
            e_un_t = x_c * q.e_t
            f_un_t = self._ft(e_un_t)[0]
            x_u = x_c
        else:
            self.e_o, e_un_t, _ = R.tension_origin_shift(-u["e_pl"], t["E_sec"], u["E_pl"], t["f_un"], t["x_u"], q.e_t)
            f_un_t, x_u = t["f_un"], t["x_u"]
        if f_un_t <= 0.0:
            self.cracked = True
            self._go(6)
            return
        T = C.tension_unloading(e_un_t, f_un_t, self.e_o, q.e_t, q.ec)
        T["e_un"], T["f_un"] = e_un_t, f_un_t
        self._T = T
        self._tens = {"x_u": x_u, "f_un": f_un_t, "E_sec": T["E_sec"]}
        self._go(9, R.rule_9((u["e_pl"], u["E_pl"]), _tp(e_un_t, T["f_new"], T["E_new"])), -e_un_t)

    # ---- evaluation --------------------------------------------------------------------------------------------------
    def _stress_at(self, e):
        r = self.rule
        if r == 1:
            return self._fc(e)[0]
        if r == 2:
            return -self._ft(-e)[0]
        if r in (5, 6) or (r == 13 and self._seg is None):
            return 0.0
        return seg_stress(self._seg, e)

    def _reached(self, e):
        t = self._target
        if t is None:
            return False
        return e >= t if self._dir > 0 else e <= t

    def set_strain(self, eps_new: float) -> float:
        """Advance to ``eps_new`` (compression positive) and return the stress. [REF L060 Sec. 3.9, Fig. 3-33]"""
        d = eps_new - self.eps
        if d == 0.0:
            return self.stress
        direction = 1 if d > 0 else -1
        q = self.p
        if self.rule == 0:
            self.rule = 1 if direction > 0 else 2
            self.rule_log.append(self.rule)
        elif direction != self._dir:
            self._dir = direction
            self._reverse()
        self._dir = direction
        for _ in range(80):
            if self._reached(eps_new) and self.rule not in (1, 2, 5, 6):
                t = self._target
                self.eps, self.stress = t, self._stress_at(t)
                self._on_target()
                continue
            break
        if self.rule == 1:
            self._ecmax = max(self._ecmax, eps_new)
            n = q.ec * q.e_cc / q.f_cc
            if eps_new / q.e_cc > R.spalling_strain_ratio(q.x_cr_c, n, q.r_c):
                self._go(5)
        elif self.rule == 2:
            et = -eps_new
            n = q.ec * q.e_t / q.f_t
            if abs(et - self.e_o) / q.e_t > R.spalling_strain_ratio(q.x_cr_t, n, q.r_t):
                self.cracked = True
                self._go(6)
        self.eps = eps_new
        self.stress = self._stress_at(eps_new)
        return self.stress


def rule_1(eps: float, p: ConcreteParams) -> tuple[float, float]:
    """Rule 1, compression envelope (stress, tangent), compression positive. [REF L060 Eq. 3-127 to 3-135]"""
    return R.compression_envelope(eps, p.ec, p.e_cc, p.f_cc, p.r_c, p.x_cr_c)


def rule_2(eps: float, p: ConcreteParams, e_o: float = 0.0) -> tuple[float, float]:
    """Rule 2, tension envelope for compression-positive eps (stress negative in tension), origin e_o in the tension-positive axis. [REF L060 Eq. 3-136 to 3-144]"""
    f, E = R.tension_envelope(-eps, e_o, p.ec, p.e_t, p.f_t, p.r_t, p.x_cr_t)
    return -f, E


def rule_5(eps: float, p: ConcreteParams) -> tuple[float, float]:
    """Rule 5, spalled compression envelope: zero stress and tangent beyond the spalling strain; ValueError before it. [REF L060 Sec. 3.9.1]"""
    n = p.ec * p.e_cc / p.f_cc
    if eps / p.e_cc <= R.spalling_strain_ratio(p.x_cr_c, n, p.r_c):
        raise ValueError("strain is before the spalling strain; Rule 1 applies")
    return 0.0, 0.0


def rule_6(eps: float, p: ConcreteParams, e_o: float = 0.0) -> tuple[float, float]:
    """Rule 6, cracked tension envelope: zero stress and tangent beyond the cracking strain; ValueError before it. [REF L060 Sec. 3.9.1]"""
    n = p.ec * p.e_t / p.f_t
    if abs(-eps - e_o) / p.e_t <= R.spalling_strain_ratio(p.x_cr_t, n, p.r_t):
        raise ValueError("strain is before the cracking strain; Rule 2 applies")
    return 0.0, 0.0

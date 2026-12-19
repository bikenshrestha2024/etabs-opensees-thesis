"""Stateful rule-selection driver for the Chang and Mander (1994) cyclic reinforcing-steel model (Rules 1 to 10), comparison only.

[REF L060 Chang and Mander 1994, NCEER-94-0006, Sec. 2.4.1-2.4.6, Eqs. 2-45 to 2-85, Fig. 2-16 (flow of rules)]
[REF components/sections/steel_cyclic_chang_mander_1994.py (stateless building blocks used here)]
[REF docs/source/components/sections/steel_cyclic_driver_chang_mander_1994.py.md]

The driver is strain controlled. ``SteelCyclicModel.set_strain(eps)`` returns the stress and keeps the history needed to choose the rule.
All branch work is done in a frame in which the reversal family is 'tension first' (sigma = +1: rules 1, 3, 5, 7, 9; sigma = -1: rules 2, 4, 6, 8, 10 by mirroring
strain and stress), so one set of formulas serves both families. Rule flow follows Fig. 2-16 as read from the rendered page:
  reversal:       1->3, 3->5, 5->7, 7->9, 9->7  (and 2->4, 4->6, 6->8, 8->10, 10->8)
  target reached: 3->2, 5->1, 7->3, 9->5        (and 4->1, 6->2, 8->4, 10->6)
Interpretations the report does not print in readable form (kept explicit, not hidden):
- Eq. 2-53 (rendered p. 2-12) prints '|e_min| > |e_sh-|' as a condition on the actual maximum compressive excursion of a strain-hardened reversal; the driver takes the larger of the previous extreme on that side and the reversal excursion (NOT page-confirmed beyond that condition).
- An elastic reversal (excursion below the yield strain) leaves the opposite envelope origin unchanged; a plateau reversal uses Eqs. 2-47 to 2-52; a strain-hardened
  reversal uses Eqs. 2-54 to 2-61.
- Eq. 2-73 (rendered p. 2-15) reads  d_e_a = (e_b5 - e_a5)/2: half the strain range of the branch, as used (PAGE-CONFIRMED).
- The target of a transition branch is the start strain of the branch being reversed: Eq. 2-77 e_b7 = e_a5 is PAGE-CONFIRMED (rendered p. 2-24); the extension to the 9->7 reversal of Fig. 2-16 is not.
- Strength degradation: the scale s is updated at every reversal after the first from half the range between consecutive reversal points (Eqs. 2-81 to 2-85); the
  stored branch state is unscaled and the reported stress is s times it (Eq. 2-83). The unscaled start stress of the new branch is the reported stress divided by the
  new scale, so the reported stress does not jump when s changes at a reversal.
- The envelope of Eq. 2-45 rounds the knee at the yield strain (exponent 10), so it differs from the piecewise monotonic curve there (about 7 percent of fy at e_y).
When the Menegotto-Pinto solver cannot fit a branch it falls back to a straight line and counts it in ``fallbacks``. Nothing is applied to the building model.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import steel_cyclic_chang_mander_1994 as S


@dataclass(frozen=True)
class SteelParams:
    """Monotonic steel parameters in one consistent unit system (for example MPa and strain). [REF L060 Eq. 2-1 to 2-6]"""
    es: float
    fy: float
    eps_sh: float
    eps_su: float
    fsu: float
    esh_mod: float

    @property
    def ey(self) -> float:
        return self.fy / self.es


class _Curve:
    """One Menegotto-Pinto branch in the mirrored frame. [REF L060 Eq. 2-7, 2-15 to 2-24]"""

    def __init__(self, x0, y0, e0, xb, yb, eb, r):
        self.x0, self.y0, self.e0, self.xb, self.yb, self.eb = x0, y0, e0, xb, yb, eb
        self.fallback = False
        try:
            self.q, self.fch, self.r = S.mp_parameters(x0, y0, e0, xb, yb, eb, r)
        except (ValueError, ZeroDivisionError):
            self.fallback = True

    def stress(self, x):
        if self.fallback or self.xb == self.x0:
            return self.y0 + (self.yb - self.y0) * (x - self.x0) / (self.xb - self.x0) if self.xb != self.x0 else self.y0
        return S.mp_stress(x, self.x0, self.y0, self.e0, self.q, self.r, self.fch)

    def tangent(self, x):
        if self.fallback or self.xb == self.x0:
            return (self.yb - self.y0) / (self.xb - self.x0) if self.xb != self.x0 else self.e0
        return S.mp_tangent(x, self.x0, self.y0, self.e0, self.q, self.r, self.fch)


_RULE = {0: (1, 2), 1: (3, 4), 2: (5, 6), 3: (7, 8), 4: (9, 10)}  # level -> (rule for sigma=+1, rule for sigma=-1)


@dataclass
class SteelCyclicModel:
    """Strain-controlled cyclic steel with the ten rules of Sec. 2.4. [REF L060 Sec. 2.4, Fig. 2-16]"""
    p: SteelParams
    eps: float = 0.0
    stress_unscaled: float = 0.0
    scale: float = 1.0
    sigma: int = 0          # 0 until the first strain increment fixes the family
    level: int = 0
    origin: dict = field(default_factory=lambda: {1: 0.0, -1: 0.0})  # real-strain origins of the tension (+1) and compression (-1) envelopes
    fallbacks: int = 0
    rule_log: list = field(default_factory=list)

    def __post_init__(self):
        self._fam = {1: {}, -1: {}}
        self._extreme = {1: None, -1: None}   # most extreme real strain reached on each side
        self._last_rev = None                  # (eps, stress_unscaled) of the previous reversal
        self._dir = 0

    # ---- frame helpers -------------------------------------------------------------------------------------------------------
    def _oT(self):
        return self.sigma * self.origin[self.sigma]

    def _oC(self):
        return self.sigma * self.origin[-self.sigma]

    def _set_oC(self, x):
        self.origin[-self.sigma] = self.sigma * x

    def _envT(self, x):
        u = x - self._oT()
        q = self.p
        return S.envelope_stress(u, q.es, q.fy, q.eps_sh, q.eps_su, q.fsu, q.esh_mod), S.envelope_tangent(u, q.es, q.fy, q.eps_sh, q.eps_su, q.fsu, q.esh_mod)

    def _envC(self, x):
        u = -(x - self._oC())
        q = self.p
        return -S.envelope_stress(u, q.es, q.fy, q.eps_sh, q.eps_su, q.fsu, q.esh_mod), S.envelope_tangent(u, q.es, q.fy, q.eps_sh, q.eps_su, q.fsu, q.esh_mod)

    @property
    def rule(self) -> int:
        if self.sigma == 0:
            return 1
        return _RULE[self.level][0 if self.sigma > 0 else 1]

    # ---- branch definitions (mirrored frame) -------------------------------------------------------------------------------------
    def _make(self, x0, y0, xb, yb, eb, loading: bool):
        q = self.p
        dea = abs(x0 - xb) / 2.0
        e0 = S.initial_modulus_loading(q.es, dea) if loading else S.initial_modulus_unloading(q.es, dea)
        r = S.r_loading(q.fy, q.es, dea) if loading else S.r_unloading(q.fy, q.es, dea)
        c = _Curve(x0, y0, e0, xb, yb, eb, r)
        self.fallbacks += int(c.fallback)
        return c

    def _define_rule3(self, xa, ya):
        """Rule 3 (4) from a reversal on the envelope: origin shift and target on the opposite envelope. [REF L060 Eq. 2-47 to 2-62, 2-67]"""
        q = self.p
        emax = xa - self._oT()
        if emax <= q.ey * (1.0 + 1e-12):
            pass  # elastic reversal: opposite origin unchanged
        elif emax <= q.eps_sh:
            self._set_oC(xa - ya / q.es)
        else:
            self._set_oC(S.shifted_origin_compression(self._oT(), q.eps_sh, emax, q.fy, ya, q.es, q.ey))
        oc = self._oC()
        if q.ey * (1.0 + 1e-12) < emax <= q.eps_sh:
            pr, emin = S.plateau_reversal_min_strain(q.ey, q.eps_sh, emax)
            xb, yb, eb = oc - emin, -q.fy, S.plateau_reversal_target_slope(q.es, q.esh_mod, pr)
        else:
            prev = self._extreme[-self.sigma]
            prev_exc = oc - self.sigma * prev if prev is not None else 0.0
            emin = max(prev_exc, emax)
            xb = oc - emin
            yb, eb = self._envC(xb)
        return self._make(xa, ya, xb, yb, eb, loading=False)

    def _reverse(self):
        """Switch rule at a reversal (Fig. 2-16) and build the new branch from the reversal point. [REF L060 Fig. 2-16, Eq. 2-67 to 2-79]"""
        e_real, f_un = self.eps, self.stress_unscaled
        f_reported = f_un * self.scale
        self._update_scale(e_real, f_un)
        if self.scale > 0.0:
            f_un = f_reported / self.scale  # keep the reported stress continuous when the scale changes at the reversal
            self.stress_unscaled = f_un
        if self.level == 0:
            self.sigma = self.sigma  # family set by the envelope direction
            x, y = self.sigma * e_real, self.sigma * f_un
            self._fam[self.sigma] = {"c1": self._define_rule3(x, y), "a1": x}
            self.level = 1
        else:
            s = self.sigma
            x, y = s * e_real, s * f_un
            fam = self._fam[s]
            q = self.p
            if self.level == 1:       # 3 -> 5
                d = S.returning_strain_increment(fam["a1"], x, q.fy, q.es)
                xb = fam["a1"] + d
                yb, eb = self._envT(xb)
                fam["c2"], fam["a2"], fam["b2"] = self._make(x, y, xb, yb, eb, loading=True), x, xb
                self.level = 2
            elif self.level == 2:     # 5 -> 7, rule 3 redefined from the modified start strain (Eq. 2-76)
                xs = S.modified_start_strain(x, fam["a2"], fam["b2"], fam["a1"])
                ys, _ = self._envT(xs)
                c1 = fam["c1"]
                a1c = fam.setdefault("c1_target", (c1.xb, c1.yb, c1.eb))
                fam["c1"] = self._make(xs, ys, a1c[0], a1c[1], a1c[2], loading=False)
                fam["a1"] = xs
                tx = fam["a2"]
                fam["c3"] = self._make(x, y, tx, fam["c1"].stress(tx), fam["c1"].tangent(tx), loading=False)
                fam["a3"] = x
                self.level = 3
            elif self.level == 3:     # 7 -> 9, aims rule 5 at the strain where rule 7 started
                tx = fam["a3"]
                fam["c4"] = self._make(x, y, tx, fam["c2"].stress(tx), fam["c2"].tangent(tx), loading=True)
                fam["a4"] = x
                self.level = 4
            else:                     # 9 -> 7, aims the modified rule 3 at the strain where rule 9 started
                tx = fam["a4"]
                fam["c3"] = self._make(x, y, tx, fam["c1"].stress(tx), fam["c1"].tangent(tx), loading=False)
                fam["a3"] = x
                self.level = 3
        self.rule_log.append(self.rule)

    def _update_scale(self, e_real, f_un):
        if self._last_rev is not None:
            ea = abs(e_real - self._last_rev[0]) / 2.0
            fa = abs(f_un - self._last_rev[1]) / 2.0 * self.scale
            ep = max(ea - fa / self.p.es, 0.0)
            k = S.degradation_k(self.scale, self.p.fy, self.p.es, ea, fa) if ep > 1e-9 else 1.0  # round-off in an elastic cycle is not plastic strain
            self.scale = max(S.update_scale(self.scale, min(k, 1.0)), 0.0)
        self._last_rev = (e_real, f_un)

    # ---- evaluation ---------------------------------------------------------------------------------------------------------------
    def _branch_y(self, x):
        fam = self._fam[self.sigma]
        if self.level == 0:
            return self._envT(x)[0]
        return fam[{1: "c1", 2: "c2", 3: "c3", 4: "c4"}[self.level]].stress(x)

    def _target(self):
        fam = self._fam[self.sigma]
        if self.level == 0:
            return None
        return fam[{1: "c1", 2: "c2", 3: "c3", 4: "c4"}[self.level]].xb

    def _target_reached(self, x):
        t = self._target()
        if t is None:
            return False
        return x <= t if self.level in (1, 3) else x >= t

    def _on_target(self):
        """Fig. 2-16 'reached target' changes: 3->2, 5->1, 7->3, 9->5. [REF L060 Fig. 2-16]"""
        s = self.sigma
        fam = self._fam[s]
        if self.level == 1:
            self.sigma, self.level = -s, 0
        elif self.level == 2:
            self.level = 0
        elif self.level == 3:
            self.level = 1
        else:
            self.level = 2
        self.rule_log.append(self.rule)

    def set_strain(self, eps_new: float) -> float:
        """Advance to ``eps_new`` and return the stress (scaled by the degradation factor). [REF L060 Sec. 2.4, Fig. 2-16]"""
        d = eps_new - self.eps
        if d == 0.0:
            return self.stress_unscaled * self.scale
        direction = 1 if d > 0 else -1
        if self.sigma == 0:
            self.sigma = direction
            self.rule_log.append(self.rule)
        elif direction != self._dir and self._dir != 0:
            # reversal: for a level-0 envelope the family is the side just left; for other levels it is unchanged
            self._reverse()
        self._dir = direction
        for _ in range(40):
            x_new = self.sigma * eps_new
            if self.level and self._target_reached(x_new):
                t = self._target()
                fam = self._fam[self.sigma]
                self.eps, self.stress_unscaled = self.sigma * t, self.sigma * self._branch_y(t)
                self._on_target()
                continue
            break
        self._extreme[direction] = eps_new if self._extreme[direction] is None else (max if direction > 0 else min)(self._extreme[direction], eps_new)
        x_new = self.sigma * eps_new
        self.stress_unscaled = self.sigma * self._branch_y(x_new)
        self.eps = eps_new
        return self.stress_unscaled * self.scale


def rule_1(eps: float, p: SteelParams, origin: float = 0.0) -> tuple[float, float]:
    """Rule 1, tension envelope (stress, tangent) with strain measured from the shifted origin. [REF L060 Eq. 2-45, Sec. 2.4.1]"""
    u = eps - origin
    return (S.envelope_stress(u, p.es, p.fy, p.eps_sh, p.eps_su, p.fsu, p.esh_mod),
            S.envelope_tangent(u, p.es, p.fy, p.eps_sh, p.eps_su, p.fsu, p.esh_mod))


def rule_2(eps: float, p: SteelParams, origin: float = 0.0) -> tuple[float, float]:
    """Rule 2, compression envelope (stress, tangent), antisymmetric to Rule 1. [REF L060 Eq. 2-46, Sec. 2.4.1]"""
    s, t = rule_1(-eps, p, -origin)
    return -s, t

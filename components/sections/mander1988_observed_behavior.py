"""Measured confined-concrete behaviour of Mander, Priestley and Park (1988b), for comparison only.

Loads the per-specimen tables (circular spiral columns, rectangular walls) transcribed from the paper into LITERATURE/Components and exposes the
experimental-over-theoretical ratios the paper reports. The theory is checked in concrete_chang_mander_1994 (K, eps_cc, fl' relations). Nothing here
is applied to the building model. [REF L032 Mander et al. 1988b, J. Struct. Eng. 114(8)]
"""
from __future__ import annotations

import csv
import os
from statistics import mean

from . import verified_source_values as _v

_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "LITERATURE", "Components")


def _num(v: str):
    try:
        return float(v)
    except ValueError:
        return v


def _load(name: str) -> list:
    with open(os.path.join(_DIR, name), newline="") as fh:
        return [{k: (v if k in ("unit", "wall") else _num(v)) for k, v in r.items()} for r in csv.DictReader(fh)]


def load_circular_columns() -> list:
    """Per-specimen table of the spiral columns and plain cylinders. [REF L032 Table 2]"""
    return _load("mander1988b_circular_columns.csv")


def load_rectangular_walls() -> list:
    """Per-specimen table of the rectangular walls; results blank for walls 7, 8, 15, 16. [REF L032 Table 3]"""
    return _load("mander1988b_rectangular_walls.csv")


def mean_ratios(rows: list) -> dict:
    """Mean experimental/theoretical f'cc, eps_cc and eps_cu over the rows. [REF L032 Table 2, 3]"""
    return {k: mean(r[k] for r in rows if isinstance(r[k], float)) for k in ("fcc_ratio", "ecc_ratio", "ecu_ratio")}


def reported_circular_means() -> dict:
    """The averages the paper states for the spiral columns. [REF L032 Comparison of Theory and Experiment]"""
    return {"fcc_ratio": _v.value("mander1988b.agreement.fcc_exp_over_theory"),
            "ecc_ratio": _v.value("mander1988b.agreement.ecc_exp_over_theory"),
            "ecu_ratio": _v.value("mander1988b.agreement.ecu_exp_over_theory")}


def ke_in_reported_range(ke: float, circular: bool) -> bool:
    """Whether ke lies in the range stated in the conclusions. [REF L032 Conclusions 2]"""
    lo, hi = (("circular_min", "circular_max") if circular else ("rect_wall_min", "rect_wall_max"))
    return _v.value("mander1988b.ke." + lo) <= ke <= _v.value("mander1988b.ke." + hi)

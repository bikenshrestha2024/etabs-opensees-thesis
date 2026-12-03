"""Differential tests for the period-batched diagnostic, not native parity."""
import math
import numpy as np
import pytest

from components.response_spectrum import site_spectrum_and_scaling as site


def reference(samples, periods, dt, damping):
    tail = int(math.ceil(5.0 * float(np.max(periods)) / dt))
    ag = np.concatenate((samples * site.GRAVITY_M_S2, np.zeros(tail)))
    return site._response_spectrum_scalar(ag, periods, dt, damping)


def assert_bits_equal(a, b):
    np.testing.assert_array_equal(a.view(np.uint64), b.view(np.uint64))


def test_batch_matches_scalar_on_ordered_and_duplicate_periods(monkeypatch):
    rng = np.random.default_rng(1928)
    original = site._response_spectrum_batched
    calls = []
    def observed(*args):
        calls.append(True)
        return original(*args)
    monkeypatch.setattr(site, "_response_spectrum_batched", observed)
    for i in range(12):
        samples = rng.normal(0., .15, 80 + i)
        periods = rng.uniform(.05, 3., 40 + i)
        periods[1] = periods[0]
        dt = (.005, .01, .02)[i % 3]
        damping = (.02, .05, .1)[i % 3]
        assert_bits_equal(site.response_spectrum_5pct(samples, dt, periods, damping),
                          reference(samples, periods, dt, damping))
    assert len(calls) == 12


def test_scalar_fallback_and_validation(monkeypatch):
    def unexpected(*args):
        pytest.fail("Scalar fallback unexpectedly entered batched path")
    monkeypatch.setattr(site, "_response_spectrum_batched", unexpected)
    samples = np.array([0., .1, -.1, 0.])
    periods = np.array([.1, 1., 2.])
    assert_bits_equal(site.response_spectrum_5pct(samples, .01, periods),
                      reference(samples, periods, .01, .05))
    periods = np.linspace(.2, 1., 32)
    with np.errstate(all="raise"):
        assert_bits_equal(site.response_spectrum_5pct(samples, .01, periods),
                          reference(samples, periods, .01, .05))
    for bad in ([0., float("nan")], [0.]):
        with pytest.raises(ValueError, match="finite acceleration samples"):
            site.response_spectrum_5pct(bad, .01, periods)
    with pytest.raises(ValueError, match="positive"):
        site.response_spectrum_5pct(samples, .01, [0., 1.])


def test_batch_invariant_coefficients_long_record_bitwise():
    """Preserve exact ordinates for realistic-size and zero input records."""
    rng = np.random.default_rng(1928)
    periods = np.linspace(.36, 6., 100)
    periods[1] = periods[0]
    for samples, dt, damping in (
        (rng.normal(0., .15, 3000), .01, .05),
        (np.zeros(200), .02, .10),
    ):
        actual = site.response_spectrum_5pct(samples, dt, periods, damping)
        assert_bits_equal(actual, reference(samples, periods, dt, damping))

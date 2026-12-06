import pytest
from tools import audit_karzad_brb_workbook as audit


def test_signed_peak_deviations_keep_compression_and_tension_separate():
    result = audit.peak_magnitude_comparison([-80.0, 60.0], [-76.0, 63.0])
    assert result['compression_deviation_pct'] == pytest.approx(-5.0)
    assert result['tension_deviation_pct'] == pytest.approx(5.0)
    assert result['comparison_only'] is True


def test_missing_sign_is_not_a_zero_response_or_acceptance():
    result = audit.peak_magnitude_comparison([0.0, 40.0], [-1.0, 0.0])
    assert result['compression_deviation_pct'] is None
    assert result['tension_deviation_pct'] is None


@pytest.mark.parametrize('bad', [[], [float('nan')], [float('inf')]])
def test_peak_comparison_rejects_empty_or_nonfinite_history(bad):
    with pytest.raises(ValueError):
        audit.peak_magnitude_comparison(bad, [-1.0, 1.0])

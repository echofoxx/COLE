"""Unit tests for the sensitivity-sweep grid (pure, no DB)."""
from app.services.sensitivity import _linspace


def test_linspace_endpoints_and_midpoint():
    v = _linspace(-0.15, 0.15, 5)
    assert len(v) == 5
    assert abs(v[0] + 0.15) < 1e-9      # low endpoint
    assert abs(v[-1] - 0.15) < 1e-9     # high endpoint
    assert v[2] == 0.0                  # exact nominal midpoint present


def test_linspace_symmetric_odd():
    v = _linspace(-0.2, 0.2, 7)
    assert 0.0 in v
    # symmetric around zero
    assert abs(v[0] + v[-1]) < 1e-9


def test_linspace_zero_band_is_all_nominal():
    v = _linspace(0.0, 0.0, 5)
    assert all(abs(x) < 1e-9 for x in v)

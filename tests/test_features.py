"""Feature library shared by the batch and speed layers."""
import numpy as np
import pytest

from gridguard.config import SERIES_DAYS, WINDOW
from gridguard.features import FEATURES, LONG, SHORT, anomalies, compute, history, reasons


@pytest.fixture
def X():
    return 8 + np.random.default_rng(0).normal(0, 1, (4, WINDOW))


def test_27_features_all_computed(X):
    assert len(FEATURES) == len(set(FEATURES)) == 27
    assert set(compute(X)) == set(SHORT)
    assert set(history(X)) == set(LONG)


def test_zero_run_and_drop(X):
    X[1, -12:] = 0
    X[2, -30:] *= 0.3
    f = compute(X)
    assert f["zero_days_30d"][1] == f["max_zero_run"][1] == 12
    assert f["drop_90d"][2] == pytest.approx(0.7, abs=0.05)
    assert abs(f["drop_90d"][0]) < 0.1


def test_gap_is_relative_to_the_district_median(X):
    X[:] = 10.0
    X[3] = 5.0
    gap = compute(X, np.array(["a", "a", "a", "a"]))["gap_district"]
    assert gap.tolist() == pytest.approx([0, 0, 0, -0.5])


def test_meter_without_any_reading_stays_finite(X):
    X[0] = np.nan
    for f in (compute(X), history(X)):
        assert all(np.isfinite(v).all() for v in f.values())


@pytest.mark.parametrize("days, value, kind", [(12, 0.0, "zeros"), (45, np.nan, "muet"), (40, 5.0, "plate")])
def test_anomaly_kind_and_span(X, days, value, kind):
    X[0, -days:] = value
    k, start, duration, _ = anomalies(X)
    assert k[0] == kind
    assert start[0] == pytest.approx(SERIES_DAYS - days, abs=1)
    assert start[0] + duration[0] == SERIES_DAYS


def test_reasons_add_up_to_the_score(X):
    X[1, -12:] = 0
    f = {**compute(X), **history(X)}
    top = reasons({n: f[n][1] for n in FEATURES}, dict.fromkeys(FEATURES, 1 / 27), 0.9)
    assert len(top) == 3
    assert sum(r["weight"] for r in top) == pytest.approx(0.9, abs=0.02)

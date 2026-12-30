"""Serving views: vigilance levels, loss cube slices and the expected consumption curve."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from api.store import Store, expected_profile, level


def test_vigilance_thresholds():
    assert [level(s) for s in (0.69, 0.7, 0.8, 0.9)] == ["vert", "jaune", "orange", "rouge"]


def cube(last_month_mwh):
    def row(grouping, month, mwh, district=None, tariff=None):
        return {"grouping_level": grouping, "month": month, "district_id": district, "tariff": tariff, "injected_mwh": mwh,
                "lost_mwh": mwh / 10, "loss_pct": 10.0, "lost_dh": mwh * 118}
    months = {"2026-09": 100.0, "2026-10": 100.0, "2026-11": last_month_mwh}
    return pd.DataFrame([r for m, mwh in months.items() for r in (
        row(5, m, mwh), row(1, m, mwh, "anfa"), row(0, m, mwh, "anfa", "Résidentiel"))])


@pytest.mark.parametrize("mwh, last", [(20.0, "2026-10"), (90.0, "2026-11")])
def test_barely_started_month_is_left_out(mwh, last):
    s = Store()
    s.cube = cube(mwh)
    assert s.district_loss() == ({"anfa": 10.0}, last)
    cells, labels = s.cube_cells()
    assert len(cells) == len(labels)  # finest grain only, no subtotal counted twice


def test_expected_profile_uses_the_level_before_the_anomaly():
    series = np.full(180, 10.0)
    series[120:] = 2.0
    series[5] = -1  # missing reading
    assert expected_profile(series, 120, date(2026, 11, 20)) == pytest.approx(np.full(180, 10.0))

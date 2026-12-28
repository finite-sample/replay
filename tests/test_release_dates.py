import numpy as np
import pandas as pd
import pytest

from src import s13_streaming as streaming
from src.s07_falsification import adjacent_friday_contrast


def test_controls_are_slots_not_positive_differences():
    dates = pd.date_range("2020-01-03", periods=6, freq="W-FRI")
    daily = pd.DataFrame({"date": dates, "fatalities": [8, 8, 10, 15, 9, 7]})
    albums = [("a", "first", dates[2]), ("b", "second", dates[3])]
    pooled = adjacent_friday_contrast(daily, albums).iloc[-1]
    assert pooled.n_controls == 8
    assert pooled.ratio == pytest.approx((10 / 10 + 15 / 8.5) / 2)
    clean = adjacent_friday_contrast(daily, albums, exclude_releases=True).iloc[-1]
    assert clean.n_controls == 6
    assert clean.delta == pytest.approx(12.5 - (25 / 3 + 8) / 2)


def test_duplicating_every_release_within_date_preserves_uncertainty(monkeypatch):
    dates = pd.date_range("2020-01-03", periods=24, freq="W-FRI")
    effects = pd.Series(np.sin(np.arange(24)), index=dates)
    rows = pd.DataFrame({"date": dates, "first_day_millions": np.arange(24)})
    monkeypatch.setattr(streaming, "measured_first_day", lambda x, **kw: x)
    _, bins, original = streaming.dose_response_all(rows, effects, n_bins=2)
    _, doubled, repeat = streaming.dose_response_all(
        pd.concat([rows, rows]), effects, n_bins=2
    )
    assert repeat["n_dates"] == original["n_dates"] == 24
    assert repeat["pearson_ci"] == pytest.approx(original["pearson_ci"])
    np.testing.assert_allclose(doubled.effect_se, bins.effect_se)
    assert bins.effect_se.iloc[0] == pytest.approx(effects.iloc[:12].sem())

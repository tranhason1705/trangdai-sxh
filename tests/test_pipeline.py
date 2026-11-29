"""Unit tests: tuần ISO, lag, horizon và chống rò rỉ dữ liệu. Chạy: python -m pytest tests -q"""
import sys
from pathlib import Path
import numpy as np, pandas as pd, pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common import week_start_of  # noqa: E402
from features import build_supervised, feature_columns, case_features, fourier, oracle_weather_features  # noqa: E402
from backtesting import _train_mask  # noqa: E402
from evaluate import diebold_mariano  # noqa: E402


def toy_master(n=120, seed=0):
    rng = np.random.default_rng(seed)
    weeks = pd.date_range("2020-01-06", periods=n, freq="7D")
    y = rng.poisson(5, n).astype(float)
    df = pd.DataFrame({"week_start": weeks, "weekly_cases_raw": y, "week_complete": True})
    for c in ("pw_tmean", "pw_tmax_mean", "pw_tmin_mean", "pw_dtr", "pw_rh", "pw_rain_sum", "pw_rain_days", "pw_heavy_rain_days"):
        df[c] = rng.normal(size=n)
    return df


def test_week_start_is_monday():
    for d in ["2026-06-13", "2024-02-29", "2020-01-01", "2025-12-29"]:
        ws = week_start_of(d)
        assert ws.weekday() == 0 and 0 <= (pd.Timestamp(d) - ws).days <= 6


def test_iso_week_boundary_2020():
    # 01/01/2020 thuộc tuần ISO 1/2020, bắt đầu thứ Hai 30/12/2019
    assert week_start_of("2020-01-01") == pd.Timestamp("2019-12-30")
    assert pd.Timestamp("2021-01-03").isocalendar()[:2] == (2020, 53)


def test_case_lags_alignment():
    y = pd.Series(np.arange(20, dtype=float))
    f = case_features(y, 12)
    assert f.cases_lag_1.iloc[15] == 15 and f.cases_lag_2.iloc[15] == 14 and f.cases_lag_12.iloc[15] == 4
    assert f.cases_ma4.iloc[15] == np.mean([12, 13, 14, 15])
    assert np.isnan(f.cases_lag_12.iloc[10])


def test_target_is_h_steps_ahead_and_features_past_only():
    m = toy_master()
    for h in (1, 2, 4, 8):
        s = build_supervised(m, "weekly_cases_raw", h)
        i = 50
        assert s.target_week.iloc[i] == s.issue_week.iloc[i] + pd.Timedelta(weeks=h)
        assert s.y.iloc[i] == m.weekly_cases_raw.iloc[i + h]
        assert s.cases_lag_1.iloc[i] == m.weekly_cases_raw.iloc[i]
        # khí tượng lag L tại tuần t = giá trị tuần t-L (quá khứ)
        assert s["wx_rain_rain_L3"].iloc[i] == m.pw_rain_sum.iloc[i - 3]
        assert s["wx_temp_tmean_L0"].iloc[i] == m.pw_tmean.iloc[i]
        # các dòng cuối không có nhãn (chưa quan sát) -> NaN, không được điền 0
        assert s.y.iloc[-h:].isna().all()


def test_no_future_weather_in_operational_configs():
    m = toy_master(); s = build_supervised(m, "weekly_cases_raw", 4, oracle=True)
    for cfg in ("A", "B", "C", "D", "E", "F", "F_all"):
        cols = feature_columns(s, cfg)
        assert not any(c.startswith("orc_") for c in cols)
    assert any(c.startswith("orc_") for c in feature_columns(s, "O"))
    # oracle T0 tại h=4 chính là khí tượng của tuần đích (t+4) -> tương lai, chỉ dành cho thí nghiệm oracle
    o = oracle_weather_features(m, "pw", 4)
    assert o["orc_rain_rain_T0"].iloc[50] == m.pw_rain_sum.iloc[54]


def test_train_mask_excludes_unobserved_labels():
    m = toy_master(); h = 8
    s = build_supervised(m, "weekly_cases_raw", h)
    t = s.issue_week.iloc[60]
    mask = _train_mask(s, t, False, None, None)
    tr = s[mask]
    assert (tr.target_week <= t).all(), "nhãn Y_{s+h} phải đã quan sát tại t"
    assert tr.issue_week.max() == t - pd.Timedelta(weeks=h)
    assert tr.y.notna().all()


def test_train_mask_exclude_years():
    m = toy_master(); s = build_supervised(m, "weekly_cases_raw", 1)
    t = s.issue_week.iloc[100]
    tr = s[_train_mask(s, t, False, None, None, exclude_years=(2021,))]
    assert not (tr.target_week.dt.year == 2021).any()


def test_fourier_period():
    pos = pd.Series([0.0, 52.18, 104.36, 26.09])
    F = fourier(pos, 1, "x")
    assert abs(F.season_sin1_x.iloc[0] - F.season_sin1_x.iloc[1]) < 1e-9 and abs(F.season_cos1_x.iloc[0] - F.season_cos1_x.iloc[2]) < 1e-9
    assert abs(F.season_cos1_x.iloc[3] + 1) < 1e-9  # nửa năm -> cos = -1


def test_dm_test_detects_better_model():
    rng = np.random.default_rng(1)
    e1 = rng.normal(0, 1, 200); e2 = rng.normal(0, 3, 200)
    r = diebold_mariano(e1, e2, h=4)
    assert r["p"] < 0.01 and r["dm"] < 0
    r2 = diebold_mariano(e1, e1 + 1e-9, h=1)
    assert r2["p"] > 0.5 or np.isnan(r2["p"])


def test_negbin_converges_on_real_data_at_known_failure_origin():
    """Hồi quy cho lỗi A1 (kiểm toán 2026-11-23): tại mốc 2025-08-04, h=2, bộ ước lượng cũ trả về mọi hệ số = 0 (dự báo 1,0)."""
    from common import load_master, PROC
    from models import CountGLM
    if not (PROC / "weekly_master.csv").exists(): pytest.skip("Không có data/processed/weekly_master.csv (gói mã nguồn công khai không kèm dữ liệu ca bệnh thật)")
    m = load_master(); h = 2
    s = build_supervised(m, "weekly_cases_raw", h, include_weather=False)
    cols = feature_columns(s, "GLM"); t = pd.Timestamp("2025-08-04")
    tr = s[(s.target_week <= t) & s.y.notna()].dropna(subset=cols)
    g = CountGLM("nb", cols).fit(tr[cols], tr.y, {})
    assert g.fit_info["converged"] and g.alpha > 0
    pred = float(g.predict(s[s.issue_week == t][cols], {})[0])
    assert pred > 20, f"dự báo suy biến: {pred}"

"""Kiểm thử module mô phỏng vận hành hồi cứu (app/simulation.py). Dùng CSDL tạm + dữ liệu giả lập."""
import os, sys, tempfile
from pathlib import Path
import pandas as pd, pytest

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from app.db import connect, ensure_area, set_setting  # noqa: E402
from app.weather_service import seed_from_csv  # noqa: E402
from app.cli import AREA  # noqa: E402
from app.simulation import apply_delay, simulate_operations, SCENARIOS, list_simulations, get_simulation, simulation_runs, playback_frame, compare_simulations  # noqa: E402


@pytest.fixture(scope="module")
def db():
    d = tempfile.mkdtemp(); path = Path(d) / "sim.sqlite"; os.environ["CDC_SXH_DB"] = str(path)
    conn = connect(path); area = ensure_area(conn, **AREA); set_setting(conn, "demo_mode", True, "test")
    seed_from_csv(conn, area, ROOT / "data/weather/nasa_power_daily.csv")
    return {"conn": conn, "area": area}


def test_apply_delay_deflates_only_recent_complete_weeks():
    wk = pd.DataFrame({"week_start": pd.date_range("2025-06-02", periods=5, freq="7D"), "cases": [10, 20, 30, 40, 50], "cases_dedup": [10, 20, 30, 40, 50], "is_complete": [1, 1, 1, 1, 0]})
    out = apply_delay(wk, pd.Timestamp("2025-06-23"), SCENARIOS["S2_moderate"]["factors"])
    assert out.cases.tolist() == [10, 20, 27, 24, 50]          # t−1: 30×0,9=27; t: 40×0,6=24; tuần chưa hoàn chỉnh giữ nguyên
    assert wk.cases.tolist() == [10, 20, 30, 40, 50]            # không sửa khung gốc
    out0 = apply_delay(wk, pd.Timestamp("2025-06-23"), SCENARIOS["S0_none"]["factors"]); assert out0.cases.tolist() == wk.cases.tolist()


def test_simulate_two_weeks_records_runs_and_metrics(db):
    conn, area = db["conn"], db["area"]; seen = []
    res = simulate_operations(conn, area, "test", "2025-07-06", "2025-07-13", scenario="S2_moderate", progress=lambda i, n, m: seen.append((i, n)))
    assert len(res["run_ids"]) == 2 and seen == [(1, 2), (2, 2)]
    assert res["n_evaluated"] == 16                                   # 2 lượt × 8 horizon, mọi tuần đích đã có số thực tế
    m = res["metrics"]; assert set(m.h) == set(range(1, 9)) and (m.n == 2).all() and m.MAE.notna().all()
    sims = list_simulations(conn, area); assert len(sims) == 1 and sims.scenario.iloc[0] == "S2_moderate"
    s = get_simulation(conn, int(sims.id.iloc[0])); assert s["factors"] == [0.6, 0.9, 1.0] and len(s["metrics"]) == 8
    runs = simulation_runs(conn, s["id"]); assert len(runs) == 2 and (runs["mode"] == "ensemble_nb_rfF").all()
    # lượt phát dùng số ca ĐÃ KHẤU TRỪ (phiên bản 'weekly' gắn nhãn), còn thực tế lấy từ phiên bản đầy đủ
    fr = playback_frame(conn, area, int(runs.run_id.iloc[0]))
    t = fr["t"]; known = fr["known"].set_index("week_start").cases; actual = fr["actual"].set_index("week_start").cases
    assert known.loc[t] <= actual.loc[t] and fr["forecasts"].y_true.notna().all()
    note = conn.execute("SELECT note FROM forecast_runs WHERE id=?", (int(runs.run_id.iloc[0]),)).fetchone()[0]; assert "MÔ PHỎNG" in note
    cmp_ = compare_simulations(conn, area); assert list(cmp_["#"]) == [s["id"]] and "MAE h=1" in cmp_.columns


def test_invalid_scenario_and_order(db):
    with pytest.raises(ValueError): simulate_operations(db["conn"], db["area"], "test", "2025-07-06", "2025-07-13", scenario="S9")
    with pytest.raises(ValueError): simulate_operations(db["conn"], db["area"], "test", "2025-07-13", "2025-07-06")

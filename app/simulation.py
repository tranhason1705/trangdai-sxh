"""Mô phỏng vận hành HỒI CỨU (retrospective operational simulation) của phần mềm dự báo SXHD.

Ý tưởng: "quay ngược thời gian" về một mốc t0, chỉ cho phần mềm nhìn thấy dữ liệu đến t0, phát dự báo 8 tuần như một
cán bộ sẽ làm sáng thứ Hai; rồi tiến từng tuần đến t1. Cuối cùng nạp số ca thực tế (đã hoàn thiện) và tự đối chiếu sai số.
Mọi phiên bản dữ liệu / lượt phát sinh ra đều được gắn nhãn "[MÔ PHỎNG HỒI CỨU]" và lưu bất biến trong CSDL, giống lượt phát thật.

Kịch bản trễ báo cáo (giả định, chưa có phân phối trễ thật – xem src/asof_delay_simulation.py và LEAKAGE_AND_ASOF_AUDIT):
tại mốc phát, số ca "đã biết" của tuần t−k = floor(Y_{t−k} × c_k). Dùng để trả lời câu hỏi "nếu tuần cuối mới nhập 60% ca
thì dự báo xấu đi bao nhiêu" – điều backtest trên chuỗi đã hoàn thiện không trả lời được.

Dùng từ UI (trang "Mô phỏng vận hành") hoặc CLI: python -m app.cli simulate --t0 2025-06-29 --t1 2025-09-28 --scenario S2_moderate
"""
from __future__ import annotations
import json
import numpy as np, pandas as pd
from app.db import now_iso, log_action, get_setting
from app.data_import import latest_weekly, save_version
from app.forecast_service import run_forecast, get_run
from app.alerts import evaluate_alerts
from app.evaluation import evaluate_pending, evaluated_table, metrics_by_horizon

SIM_TAG = "[MÔ PHỎNG HỒI CỨU]"
SCENARIOS = {
    "S0_none":     {"factors": (1.0, 1.0, 1.0),  "label": "S0 – Không trễ (chuỗi đã hoàn thiện, giới hạn trên)"},
    "S1_mild":     {"factors": (0.85, 0.97, 1.0), "label": "S1 – Trễ nhẹ (tuần cuối 85%, tuần trước 97%)"},
    "S2_moderate": {"factors": (0.6, 0.9, 1.0),  "label": "S2 – Trễ vừa (tuần cuối 60%, tuần trước 90%)"},
    "S3_severe":   {"factors": (0.3, 0.7, 0.9),  "label": "S3 – Trễ nặng (30% / 70% / 90%)"},
}


def apply_delay(weekly: pd.DataFrame, t: pd.Timestamp, factors) -> pd.DataFrame:
    """Khấu trừ số ca của các tuần hoàn chỉnh gần mốc t theo hồ sơ hoàn thiện `factors` (c_0 cho tuần t, c_1 cho t−1, ...)."""
    w = weekly.copy()
    idx = w.index[(w.is_complete == 1) & (w.week_start <= t)]
    for k, c in enumerate(factors):
        if k >= len(idx): break
        i = idx[-1 - k]
        w.loc[i, "cases"] = int(np.floor(w.loc[i, "cases"] * c)); w.loc[i, "cases_dedup"] = int(np.floor(w.loc[i, "cases_dedup"] * c))
    return w


def _loader(conn):
    from app.cli import load_history_from_demo, load_history_from_workbook  # import trễ để tránh vòng lặp import
    return load_history_from_demo if get_setting(conn, "demo_mode", False) else load_history_from_workbook


def simulate_operations(conn, area_id: int, username: str, t0: str, t1: str, scenario: str = "S0_none",
                        last_week_confirmed: bool = True, progress=None, note: str = "") -> dict:
    """Chạy mô phỏng tuần-qua-tuần từ t0 đến t1 (bước 7 ngày). Trả về bản ghi mô phỏng kèm chỉ tiêu theo horizon.
    progress(i, n, message) được gọi sau mỗi lượt để UI hiển thị tiến trình."""
    if scenario not in SCENARIOS: raise ValueError(f"Kịch bản không hợp lệ: {scenario}")
    factors = SCENARIOS[scenario]["factors"]; loader = _loader(conn)
    t = pd.Timestamp(t0); t_end = pd.Timestamp(t1)
    if t > t_end: raise ValueError("t0 phải ≤ t1")
    issues = pd.date_range(t, t_end, freq="7D"); n = len(issues); run_ids = []; log = []
    for i, ti in enumerate(issues):
        vid = loader(conn, area_id, username, through=str(ti.date()), note=f"{SIM_TAG} dữ liệu đến {ti.date()}")
        if scenario != "S0_none":
            _, wk = latest_weekly(conn, area_id, vid)
            t_last = wk[(wk.is_complete == 1) & (wk.week_start + pd.Timedelta(days=6) <= ti)].week_start.max()
            wk2 = apply_delay(wk, t_last, factors)
            vid = save_version(conn, area_id, "weekly", wk2, ti, username, f"{SIM_TAG} kịch bản trễ {scenario}", note=f"{SIM_TAG}[TRỄ {scenario}] số ca đã biết tại {ti.date()}")
        r = run_forecast(conn, area_id, username, data_version_id=vid, issue_date=str(ti.date()), last_week_confirmed=last_week_confirmed,
                         note=f"{SIM_TAG}[{scenario}] phát tại {ti.date()}" + (" – tuần cuối coi như đã chốt" if last_week_confirmed else ""))
        _, wk = latest_weekly(conn, area_id, vid); al = evaluate_alerts(conn, r, wk, username)
        run_ids.append(r["run_id"]); log.append({"run_id": r["run_id"], "issue_date": str(ti.date()), "last_complete_week": r["last_complete_week"], "mode": r["mode"], "n_alerts": len(al)})
        if progress: progress(i + 1, n, f"Lượt {i + 1}/{n}: phát tại {ti.date()} ({r['mode']}, {len(al)} tín hiệu)")
    # nạp toàn bộ số thực tế đã hoàn thiện (phiên bản mới nhất) rồi đối chiếu
    loader(conn, area_id, username, note=f"{SIM_TAG} nạp số thực tế đầy đủ để đối chiếu")
    evaluate_pending(conn, area_id)
    d = evaluated_table(conn, area_id); d = d[d.run_id.isin(run_ids)] if len(d) else d
    m = metrics_by_horizon(d) if len(d) else pd.DataFrame()
    cur = conn.execute("INSERT INTO simulations(created_at, username, area_id, t0, t1, scenario, factors_json, last_week_confirmed, run_ids_json, n_runs, metrics_json, note) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                       (now_iso(), username, area_id, str(t.date()), str(t_end.date()), scenario, json.dumps(factors), int(last_week_confirmed), json.dumps(run_ids), n,
                        m.to_json(orient="records") if len(m) else "[]", note))
    sim_id = int(cur.lastrowid); conn.commit()
    log_action(conn, username, "simulate", {"sim_id": sim_id, "t0": str(t.date()), "t1": str(t_end.date()), "scenario": scenario, "runs": n})
    return {"sim_id": sim_id, "scenario": scenario, "t0": str(t.date()), "t1": str(t_end.date()), "run_ids": run_ids, "log": log, "metrics": m, "n_evaluated": int(len(d))}


def list_simulations(conn, area_id: int) -> pd.DataFrame:
    return pd.read_sql_query("SELECT id, created_at, username, t0, t1, scenario, last_week_confirmed, n_runs, note FROM simulations WHERE area_id=? ORDER BY id DESC", conn, params=(area_id,))


def get_simulation(conn, sim_id: int) -> dict:
    r = dict(conn.execute("SELECT * FROM simulations WHERE id=?", (sim_id,)).fetchone())
    r["run_ids"] = json.loads(r["run_ids_json"]); r["factors"] = json.loads(r["factors_json"]); r["metrics"] = pd.DataFrame(json.loads(r["metrics_json"]))
    return r


def refresh_metrics(conn, area_id: int, sim_id: int) -> pd.DataFrame:
    """Tính lại chỉ tiêu của một mô phỏng từ bảng evaluations (phiên bản dữ liệu mới nhất)."""
    s = get_simulation(conn, sim_id); evaluate_pending(conn, area_id)
    d = evaluated_table(conn, area_id); d = d[d.run_id.isin(s["run_ids"])] if len(d) else d
    return metrics_by_horizon(d) if len(d) else pd.DataFrame()


def simulation_runs(conn, sim_id: int) -> pd.DataFrame:
    s = get_simulation(conn, sim_id)
    if not s["run_ids"]: return pd.DataFrame()
    ids = ",".join(str(i) for i in s["run_ids"])
    return pd.read_sql_query(f"SELECT id AS run_id, issue_date, last_complete_week, mode, data_version_id FROM forecast_runs WHERE id IN ({ids}) ORDER BY id", conn, parse_dates=["issue_date", "last_complete_week"])


def playback_frame(conn, area_id: int, run_id: int) -> dict:
    """Dữ liệu cho một 'khung hình' phát lại: chuỗi đã biết tại mốc phát, dự báo 8 tuần, số thực tế (biết sau) và tín hiệu đã phát."""
    run = get_run(conn, run_id)
    _, known = latest_weekly(conn, area_id, run["data_version_id"])
    _, actual = latest_weekly(conn, area_id)
    fc = pd.DataFrame(run["forecasts"]); fc["target_week_start"] = pd.to_datetime(fc.target_week_start)
    act = actual[actual.is_complete == 1].set_index("week_start").cases
    fc["y_true"] = fc.target_week_start.map(act); fc["abs_err"] = (fc.point - fc.y_true).abs(); fc["naive_abs_err"] = (fc.naive_point - fc.y_true).abs()
    fc["in80"] = (fc.lo80 <= fc.y_true) & (fc.y_true <= fc.hi80)
    al = pd.read_sql_query("SELECT level, h, value, threshold, message FROM alerts WHERE run_id=?", conn, params=(run_id,))
    return {"run": run, "known": known, "actual": actual, "forecasts": fc, "alerts": al, "t": pd.Timestamp(run["last_complete_week"])}


def compare_simulations(conn, area_id: int, horizons=(1, 2, 4, 8)) -> pd.DataFrame:
    """Bảng so sánh các mô phỏng (một dòng/mô phỏng): MAE và cải thiện so với Naive theo horizon."""
    sims = list_simulations(conn, area_id); rows = []
    for s in sims.itertuples():
        m = get_simulation(conn, int(s.id))["metrics"]
        row = {"#": int(s.id), "Kịch bản": s.scenario, "Từ": s.t0, "Đến": s.t1, "Lượt": int(s.n_runs)}
        for h in horizons:
            g = m[m.h == h] if len(m) else pd.DataFrame()
            row[f"MAE h={h}"] = round(float(g.MAE.iloc[0]), 2) if len(g) else np.nan
            row[f"vs Naive h={h} (%)"] = round(float(g["cai_thien_vs_naive_%"].iloc[0]), 1) if len(g) else np.nan
        rows.append(row)
    return pd.DataFrame(rows)

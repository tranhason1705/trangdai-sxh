"""Đối chiếu dự báo đã phát với số ca thực tế (phiên bản dữ liệu mới nhất) và tính chỉ tiêu theo cửa sổ 13/26/52 tuần.
Phân biệt: (a) đánh giá TIẾN CỨU/vận hành = các dự báo trong bảng forecasts (kể cả mô phỏng hồi cứu, được gắn nhãn),
(b) backtest LỊCH SỬ = bảng trong results/metrics (nghiên cứu)."""
from __future__ import annotations
import numpy as np, pandas as pd
from app.db import now_iso
from app.data_import import latest_weekly


def evaluate_pending(conn, area_id: int) -> int:
    """Với mỗi dự báo có tuần đích đã hoàn chỉnh trong phiên bản dữ liệu mới nhất, ghi evaluations (không ghi đè, một dòng/forecast/phiên bản)."""
    vid, wk = latest_weekly(conn, area_id)
    if vid is None: return 0
    wk = wk[wk.is_complete == 1].set_index("week_start").cases
    fc = pd.read_sql_query("SELECT f.id, f.target_week_start, f.point, f.lo80, f.hi80, f.lo95, f.hi95 FROM forecasts f JOIN forecast_runs r ON r.id=f.run_id WHERE r.area_id=?", conn, params=(area_id,), parse_dates=["target_week_start"])
    n = 0
    for r in fc.itertuples():
        if r.target_week_start not in wk.index: continue
        y = float(wk.loc[r.target_week_start])
        conn.execute("INSERT OR IGNORE INTO evaluations(forecast_id, data_version_id, y_true, err, abs_err, in80, in95, evaluated_at) VALUES(?,?,?,?,?,?,?,?)",
                     (int(r.id), vid, y, float(r.point - y), float(abs(r.point - y)), int(r.lo80 <= y <= r.hi80) if pd.notna(r.lo80) else None, int(r.lo95 <= y <= r.hi95) if pd.notna(r.lo95) else None, now_iso())); n += conn.total_changes and 1
    conn.commit(); return n


def evaluated_table(conn, area_id: int, weeks: int | None = None, latest_version_only: bool = True) -> pd.DataFrame:
    q = """SELECT r.id AS run_id, r.issue_date, r.last_complete_week, r.mode, r.note AS run_note, f.id AS forecast_id, f.h, f.target_week_start, f.point, f.lo80, f.hi80, f.lo95, f.hi95,
                  f.naive_point, f.ma2_point, f.model_used, e.y_true, e.err, e.abs_err, e.in80, e.in95, e.data_version_id
           FROM forecasts f JOIN forecast_runs r ON r.id=f.run_id JOIN evaluations e ON e.forecast_id=f.id WHERE r.area_id=? ORDER BY f.target_week_start, f.h"""
    d = pd.read_sql_query(q, conn, params=(area_id,), parse_dates=["target_week_start", "issue_date"])
    if d.empty: return d
    if latest_version_only: d = d.sort_values("data_version_id").drop_duplicates("forecast_id", keep="last")
    if weeks: d = d[d.target_week_start >= d.target_week_start.max() - pd.Timedelta(weeks=weeks - 1)]
    return d


def metrics_by_horizon(d: pd.DataFrame) -> pd.DataFrame:
    if d.empty: return pd.DataFrame()
    rows = []
    for h, g in d.groupby("h"):
        e_n = (g.naive_point - g.y_true).abs(); e_m = (g.ma2_point - g.y_true).abs()
        rows.append({"h": int(h), "n": len(g), "MAE": g.abs_err.mean(), "RMSE": float(np.sqrt((g.err ** 2).mean())), "bias": g.err.mean(),
                     "MAE_naive": e_n.mean(), "MAE_ma2": e_m.mean(), "cai_thien_vs_naive_%": 100 * (g.abs_err.mean() / e_n.mean() - 1) if e_n.mean() > 0 else np.nan,
                     "bao_phu_80": g.in80.mean(), "bao_phu_95": g.in95.mean()})
    return pd.DataFrame(rows)


def accuracy_over_time(d: pd.DataFrame, h: int, window: int = 8) -> pd.DataFrame:
    g = d[d.h == h].sort_values("target_week_start")
    if g.empty: return g
    out = g[["target_week_start", "abs_err"]].copy(); out["MAE_truot"] = out.abs_err.rolling(window, min_periods=max(2, window // 2)).mean()
    out["MAE_naive_truot"] = (g.naive_point - g.y_true).abs().rolling(window, min_periods=max(2, window // 2)).mean().values
    return out

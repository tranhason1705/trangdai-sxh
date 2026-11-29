"""Động cơ dự báo V1: ensemble Negative Binomial + Random Forest F (đóng băng trong models/v1/config.json),
dự phòng NB khi khí tượng không đạt điều kiện. Dự báo từng tuần h = 1..8, KDB 80/95%, không âm.

Nguyên tắc as-of: chỉ dùng snapshot tuần của phiên bản dữ liệu được chọn; mốc t = tuần hoàn chỉnh cuối cùng đã chốt
(mặc định lùi 1 tuần nếu tuần vừa kết thúc chưa được xác nhận). Khí tượng chỉ dùng ≤ t.
Khoảng dự báo: NB → phân vị phân phối NB; RF → conformal từ sai số rolling-origin ĐÃ ĐÓNG BĂNG (models/v1/residuals_rf_F_h{h}.csv)
chỉ lấy các sai số có tuần đích ≤ t; ensemble → hợp hai khoảng. Mọi lần phát được lưu bất biến vào forecast_runs/forecasts.
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from app import APP_VERSION
from app.db import now_iso, log_action, get_setting
from app.data_import import latest_weekly
from app.weather_service import weekly_power, weather_status

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from features import build_supervised, feature_columns, select_weather_lags  # noqa: E402
from models import CountGLM, TreeModel, ConformalLog  # noqa: E402

V1_DIR = ROOT / "models" / "v1"
QS = (0.025, 0.1, 0.5, 0.9, 0.975)


def load_v1_config() -> dict:
    return json.loads((V1_DIR / "config.json").read_text(encoding="utf-8"))


def build_master(weekly: pd.DataFrame, weather_weekly: pd.DataFrame | None) -> pd.DataFrame:
    m = weekly.rename(columns={"cases": "weekly_cases_raw", "cases_dedup": "weekly_cases_deduplicated"}).copy()
    m["week_complete"] = m.is_complete.astype(bool)
    m.loc[~m.week_complete, ["weekly_cases_raw", "weekly_cases_deduplicated"]] = np.nan
    if weather_weekly is not None and len(weather_weekly):
        m = m.merge(weather_weekly, on="week_start", how="left")
    return m.sort_values("week_start").reset_index(drop=True)


def _rf_residuals(h: int, t: pd.Timestamp) -> np.ndarray:
    f = V1_DIR / f"residuals_rf_F_h{h}.csv"
    if not f.exists(): return np.array([])
    r = pd.read_csv(f, parse_dates=["target_week"]); r = r[r.target_week <= t]
    return r.resid_log.values


def _fit_predict(master: pd.DataFrame, t: pd.Timestamp, h: int, cfg: dict, use_weather: bool) -> dict:
    target = cfg["target"]
    sup = build_supervised(master, target, h, src="pw", include_weather=use_weather)
    Xi = sup[sup.issue_week == t]
    if Xi.empty: raise ValueError(f"Không có dòng đặc trưng tại mốc {t.date()}")
    # NB
    cols_nb = [c for c in feature_columns(sup, "GLM") if c in sup.columns]
    tr = sup[(sup.target_week <= t) & sup.y.notna()].dropna(subset=cols_nb + ["y"])
    if len(tr) < cfg["min_train_rows"]: raise ValueError(f"Chỉ có {len(tr)} mẫu huấn luyện (< {cfg['min_train_rows']})")
    nb = CountGLM("nb", cols_nb).fit(tr[cols_nb], tr.y, {})
    if not nb.fit_info.get("converged"): raise RuntimeError("NB không hội tụ – dừng phát dự báo")
    p_nb = float(nb.predict(Xi[cols_nb], {})[0]); q_nb = nb.predict_quantiles(Xi[cols_nb], {}, QS).iloc[0]
    out = {"nb_point": p_nb, "nb_lo80": float(q_nb[0.1]), "nb_hi80": float(q_nb[0.9]), "nb_lo95": float(q_nb[0.025]), "nb_hi95": float(q_nb[0.975]),
           "nb_alpha": nb.alpha, "nb_fit": nb.fit_info, "n_train": len(tr), "y_last": float(Xi.y_last.iloc[0]), "ma2": float(Xi.cases_ma2.iloc[0])}
    if use_weather:
        sel = select_weather_lags(sup, pd.Timestamp(cfg["lag_select_end"]))
        cols_rf = [c for c in feature_columns(sup, "F", selected_lags=sel) if c in sup.columns]
        if Xi[cols_rf].isna().any(axis=1).iloc[0]: raise ValueError("Thiếu đặc trưng khí tượng tại mốc phát")
        tr2 = sup[(sup.target_week <= t) & sup.y.notna()].dropna(subset=cols_rf + ["y"])
        rf = TreeModel("rf", cfg["rf_params"], cols_rf, seed=cfg["seed"]).fit(tr2[cols_rf], tr2.y, {})
        p_rf = float(rf.predict(Xi[cols_rf], {})[0])
        ci = ConformalLog(window=cfg["conformal_window"], min_n=cfg["conformal_min_n"]).intervals(p_rf, _rf_residuals(h, t))
        out.update({"rf_point": p_rf, "rf_lo80": ci["lo80"], "rf_hi80": ci["hi80"], "rf_lo95": ci["lo95"], "rf_hi95": ci["hi95"], "rf_n_resid": ci["n_resid"], "rf_n_train": len(tr2)})
    return out


def run_forecast(conn, area_id: int, username: str, data_version_id: int | None = None, issue_date: str | None = None,
                 last_week_confirmed: bool = False, force_fallback: bool = False, note: str = "") -> dict:
    cfg = load_v1_config()
    vid, weekly = latest_weekly(conn, area_id, data_version_id)
    if vid is None or weekly.empty: raise ValueError("Chưa có dữ liệu ca bệnh")
    dv = conn.execute("SELECT * FROM data_versions WHERE id=?", (vid,)).fetchone()
    issue = pd.Timestamp(issue_date) if issue_date else pd.Timestamp(dv["data_through_date"])
    complete = weekly[(weekly.is_complete == 1) & (weekly.week_start + pd.Timedelta(days=6) <= issue)]
    if complete.empty: raise ValueError("Không có tuần hoàn chỉnh nào trước ngày phát")
    t_last = complete.week_start.max()
    t = t_last if last_week_confirmed else t_last - pd.Timedelta(weeks=1)   # tuần đã chốt gần nhất
    warnings = []
    if not last_week_confirmed:
        warnings.append(f"Tuần {t_last.date()} chưa được xác nhận đầy đủ nên mốc dự báo lùi về tuần {t.date()} (tuần đã chốt gần nhất).")
    ws = weather_status(conn, area_id, t)
    use_weather = ws["ok"] and not force_fallback
    mode = "ensemble_nb_rfF" if use_weather else "fallback_nb"
    if not use_weather:
        warnings.append("Khí tượng không đủ điều kiện (" + (", ".join(ws["missing_weeks"][:3]) + ("…" if len(ws["missing_weeks"]) > 3 else "") if ws["missing_weeks"] else "bị buộc dự phòng") + ") → dùng mô hình dự phòng Negative Binomial.")
    master = build_master(weekly, weekly_power(conn, area_id) if use_weather else None)
    rows = []
    for h in range(1, 9):
        r = _fit_predict(master, t, h, cfg, use_weather)
        if use_weather:
            point = (r["nb_point"] + r["rf_point"]) / 2
            lo80 = np.nanmin([r["nb_lo80"], r["rf_lo80"]]); hi80 = np.nanmax([r["nb_hi80"], r["rf_hi80"]]); lo95 = np.nanmin([r["nb_lo95"], r["rf_lo95"]]); hi95 = np.nanmax([r["nb_hi95"], r["rf_hi95"]])
            model_used = f"ens_nb_rfF (NB α={r['nb_alpha']:.3f}; RF conformal n={r['rf_n_resid']})"; im = "union(nb_dist, conformal_rf_frozen)"
        else:
            point, lo80, hi80, lo95, hi95 = r["nb_point"], r["nb_lo80"], r["nb_hi80"], r["nb_lo95"], r["nb_hi95"]
            model_used = f"negbin (α={r['nb_alpha']:.3f})"; im = "negative_binomial_predictive"
        tw = t + pd.Timedelta(weeks=h)
        rows.append({"h": h, "target_week_start": str(tw.date()), "target_week_end": str((tw + pd.Timedelta(days=6)).date()), "point": round(max(float(point), 0.0), 2),
                     "lo80": round(max(float(lo80), 0.0), 2), "hi80": round(max(float(hi80), 0.0), 2), "lo95": round(max(float(lo95), 0.0), 2), "hi95": round(max(float(hi95), 0.0), 2),
                     "model_used": model_used, "interval_method": im, "validation_status": cfg["horizon_validation"].get(str(h), "experimental"),
                     "naive_point": r["y_last"], "ma2_point": r["ma2"], "y_last": r["y_last"], "n_train": r["n_train"]})
    for r in rows:
        if r["validation_status"] != "validated": warnings.append(f"Horizon {r['h']}: trạng thái '{r['validation_status']}' – kết quả kiểm định xem HORIZON_1_TO_8_VALIDATION.md.")
    warnings.append("Dự báo trung hạn (5–8 tuần) chủ yếu phục vụ theo dõi xu hướng mùa, chưa đủ tin cậy để dự đoán biên độ đỉnh dịch (FINAL_BACKTEST_RESULTS.md).")
    if t >= pd.Timestamp("2025-12-29"): warnings.append("Dữ liệu từ 2026 thuộc hệ thống báo cáo TT54 – theo dõi đứt gãy chuỗi.")
    cur = conn.execute("INSERT INTO forecast_runs(created_at, username, area_id, data_version_id, issue_date, last_complete_week, last_week_confirmed, model_version, mode, config_json, weather_status, warnings, status, app_version, note) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (now_iso(), username, area_id, vid, str(issue.date()), str(t.date()), int(last_week_confirmed), cfg["model_version"], mode, json.dumps(cfg, ensure_ascii=False),
                        json.dumps(ws, ensure_ascii=False, default=str), json.dumps(warnings, ensure_ascii=False), "ok", APP_VERSION, note))
    run_id = int(cur.lastrowid)
    conn.executemany("INSERT INTO forecasts(run_id, h, target_week_start, target_week_end, point, lo80, hi80, lo95, hi95, model_used, interval_method, validation_status, naive_point, ma2_point, y_last) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     [(run_id, r["h"], r["target_week_start"], r["target_week_end"], r["point"], r["lo80"], r["hi80"], r["lo95"], r["hi95"], r["model_used"], r["interval_method"], r["validation_status"], r["naive_point"], r["ma2_point"], r["y_last"]) for r in rows])
    conn.commit(); log_action(conn, username, "run_forecast", {"run_id": run_id, "data_version": vid, "t": str(t.date()), "mode": mode})
    return {"run_id": run_id, "data_version_id": vid, "issue_date": str(issue.date()), "last_complete_week": str(t.date()), "mode": mode, "weather": ws,
            "warnings": warnings, "forecasts": rows, "model_version": cfg["model_version"]}


def get_run(conn, run_id: int) -> dict:
    r = dict(conn.execute("SELECT * FROM forecast_runs WHERE id=?", (run_id,)).fetchone())
    r["forecasts"] = pd.read_sql_query("SELECT * FROM forecasts WHERE run_id=? ORDER BY h", conn, params=(run_id,)).to_dict("records")
    r["warnings"] = json.loads(r["warnings"] or "[]"); return r


def latest_run(conn, area_id: int) -> dict | None:
    r = conn.execute("SELECT id FROM forecast_runs WHERE area_id=? AND status='ok' ORDER BY id DESC LIMIT 1", (area_id,)).fetchone()
    return get_run(conn, int(r[0])) if r else None

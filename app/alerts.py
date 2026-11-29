"""Đánh giá nguy cơ và cảnh báo (chế độ THỬ NGHIỆM: chỉ ghi nhận, không kích hoạt can thiệp).

Ngưỡng và quy tắc lưu trong settings['alert_rules'] (quản trị viên cấu hình). Mặc định: ngưỡng nghiên cứu = P90 số ca tuần
của tập huấn luyện 2020–2022 (32,4 ca) – KHÔNG phải ngưỡng chính thức của CDC (official=false).
Mức:
  theo_doi      : dự báo điểm h=1 hoặc h=2 ≥ ngưỡng, hoặc cận trên KDB 80% ở h ≤ 4 ≥ ngưỡng, hoặc xu hướng 4 tuần tăng ≥ 30% và ≥ 5 ca
  canh_bao      : dự báo điểm ở ít nhất 2 horizon trong h ≤ 4 ≥ ngưỡng VÀ xu hướng 4 tuần tăng
  muc_cao       : số ca THỰC TẾ 2 tuần hoàn chỉnh liên tiếp ≥ ngưỡng (chỉ hiển thị là 'chuyên môn' khi official=true)
Dự báo h ≥ 5 KHÔNG tham gia quy tắc cảnh báo (chưa đủ tin cậy cho biên độ).
"""
from __future__ import annotations
import numpy as np, pandas as pd
from app.db import get_setting, set_setting, now_iso, log_action

DEFAULT_RULES = {"threshold": 32.4, "threshold_source": "P90 số ca tuần 2020–2022 (ngưỡng nghiên cứu, chưa chính thức)", "official": False,
                 "trend_up_ratio": 1.3, "trend_min_cases": 5, "use_hi80": True, "max_h_for_alerts": 4}
LEVELS = {"binh_thuong": ("Bình thường", "✅"), "theo_doi": ("Theo dõi", "🟡"), "canh_bao": ("Cảnh báo nguy cơ", "🟠"), "muc_cao": ("Mức cao", "🔴")}


def rules(conn) -> dict:
    r = dict(DEFAULT_RULES); r.update(get_setting(conn, "alert_rules", {}) or {}); return r


def save_rules(conn, new: dict, username: str) -> None:
    r = rules(conn); r.update(new); set_setting(conn, "alert_rules", r, username); log_action(conn, username, "update_alert_rules", r)


def trend(weekly: pd.DataFrame, t: pd.Timestamp) -> dict:
    w = weekly[(weekly.week_start <= t) & (weekly.is_complete == 1)].sort_values("week_start")
    last4 = w.cases.tail(4).sum(); prev4 = w.cases.tail(8).head(4).sum()
    ratio = (last4 / prev4) if prev4 > 0 else (np.inf if last4 > 0 else 1.0)
    label = "tăng" if ratio >= 1.3 else ("giảm" if ratio <= 0.7 else "ổn định")
    return {"last4": int(last4), "prev4": int(prev4), "ratio": float(ratio) if np.isfinite(ratio) else None, "label": label,
            "last2_weeks": [int(x) for x in w.cases.tail(2)]}


def evaluate_alerts(conn, run: dict, weekly: pd.DataFrame, username: str | None = None, persist: bool = True) -> list[dict]:
    R = rules(conn); thr = float(R["threshold"]); t = pd.Timestamp(run["last_complete_week"]); tr = trend(weekly, t)
    fc = pd.DataFrame(run["forecasts"]); fc = fc[fc.h <= R["max_h_for_alerts"]]
    out = []
    def add(level, rule, h, value, msg):
        out.append({"level": level, "rule": rule, "h": h, "value": float(value) if value is not None else None, "threshold": thr, "message": msg})
    # mức cao theo thực tế
    if len(tr["last2_weeks"]) == 2 and all(x >= thr for x in tr["last2_weeks"]):
        add("muc_cao", "actual_2w_ge_threshold", 0, tr["last2_weeks"][-1], f"Số ca thực tế 2 tuần liên tiếp ({tr['last2_weeks'][0]}, {tr['last2_weeks'][1]}) ≥ ngưỡng {thr:.0f}")
    # cảnh báo nguy cơ
    n_ge = int((fc.point >= thr).sum())
    if n_ge >= 2 and tr["label"] == "tăng":
        add("canh_bao", "forecast_2h_ge_threshold_and_trend_up", int(fc[fc.point >= thr].h.min()), float(fc.point.max()), f"Dự báo ≥ ngưỡng {thr:.0f} ở {n_ge} horizon (≤ 4 tuần) và xu hướng 4 tuần tăng ({tr['prev4']} → {tr['last4']})")
    # theo dõi
    for r in fc.itertuples():
        if r.h <= 2 and r.point >= thr: add("theo_doi", "forecast_point_ge_threshold", int(r.h), r.point, f"Dự báo điểm tuần +{r.h} = {r.point:.0f} ≥ ngưỡng {thr:.0f}")
        elif R["use_hi80"] and r.hi80 is not None and r.hi80 >= thr: add("theo_doi", "forecast_hi80_ge_threshold", int(r.h), r.hi80, f"Cận trên KDB 80% tuần +{r.h} = {r.hi80:.0f} ≥ ngưỡng {thr:.0f}")
    if tr["ratio"] is not None and tr["ratio"] >= R["trend_up_ratio"] and tr["last4"] >= R["trend_min_cases"]:
        add("theo_doi", "trend_4w_up", 0, tr["ratio"], f"Tổng 4 tuần gần nhất {tr['last4']} tăng {100*(tr['ratio']-1):.0f}% so với 4 tuần trước ({tr['prev4']})")
    if persist and run.get("run_id") or run.get("id"):
        rid = run.get("run_id") or run.get("id")
        if not conn.execute("SELECT 1 FROM alerts WHERE run_id=?", (rid,)).fetchone():
            conn.executemany("INSERT INTO alerts(run_id, created_at, level, rule, h, value, threshold, message, mode) VALUES(?,?,?,?,?,?,?,?,?)",
                             [(rid, now_iso(), a["level"], a["rule"], a["h"], a["value"], a["threshold"], a["message"], "thu_nghiem") for a in out]); conn.commit()
            if out: log_action(conn, username, "alerts_issued", {"run_id": rid, "n": len(out), "max_level": overall_level(out)})
    return out


def overall_level(alerts: list[dict]) -> str:
    order = ["binh_thuong", "theo_doi", "canh_bao", "muc_cao"]
    return max((a["level"] for a in alerts), key=order.index, default="binh_thuong")


def alert_history(conn, area_id: int, limit: int = 200) -> pd.DataFrame:
    return pd.read_sql_query("""SELECT a.id, a.created_at, r.id AS run_id, r.last_complete_week, a.level, a.rule, a.h, a.value, a.threshold, a.message, a.mode, a.acknowledged_by
                                FROM alerts a JOIN forecast_runs r ON r.id=a.run_id WHERE r.area_id=? ORDER BY a.id DESC LIMIT ?""", conn, params=(area_id, limit))


def alert_performance(conn, area_id: int) -> dict:
    """Độ nhạy / precision / tỷ lệ báo động giả của tín hiệu 'theo_doi' trở lên so với thực tế ≥ ngưỡng (khi đã có số thật)."""
    R = rules(conn); thr = float(R["threshold"])
    df = pd.read_sql_query("""SELECT f.id, f.run_id, f.h, f.target_week_start, f.point, f.hi80, e.y_true FROM forecasts f JOIN forecast_runs r ON r.id=f.run_id
                              JOIN evaluations e ON e.forecast_id=f.id WHERE r.area_id=? AND f.h<=4""", conn, params=(area_id,))
    if df.empty: return {"n": 0}
    df = df.sort_values("id").drop_duplicates(["run_id", "h"], keep="last")
    sig = (df.point >= thr) | (df.hi80 >= thr); act = df.y_true >= thr
    tp, fp, fn = int((sig & act).sum()), int((sig & ~act).sum()), int((~sig & act).sum())
    return {"n": int(len(df)), "sensitivity": tp / (tp + fn) if tp + fn else None, "precision": tp / (tp + fp) if tp + fp else None, "false_alarm_rate": fp / int(sig.sum()) if sig.sum() else None, "tp": tp, "fp": fp, "fn": fn, "threshold": thr}

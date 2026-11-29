"""Xuất dữ liệu từ CSDL demo (giả lập) ra docs/data.js cho trang demo tĩnh GitHub Pages (docs/index.html).
Chạy: python tools/export_static_demo.py [--db data/demo/cdc_sxh_demo.sqlite] [--out docs/data.js]
Chỉ xuất số liệu tổng hợp tuần, lượt dự báo, mô phỏng và bảng chỉ tiêu; không có bản ghi ca."""
from __future__ import annotations
import argparse, json, sys
from datetime import date
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from app import APP_VERSION  # noqa: E402
from app.db import connect, get_setting  # noqa: E402
from app.data_import import latest_weekly  # noqa: E402
from app.forecast_service import get_run, load_v1_config  # noqa: E402
from app.simulation import SCENARIOS, list_simulations, get_simulation, simulation_runs, playback_frame, compare_simulations  # noqa: E402
from app.alerts import LEVELS  # noqa: E402


def d(x) -> str: return str(pd.Timestamp(x).date())


def run_payload(conn, area_id: int, run_id: int, n_hist: int = 30) -> dict:
    fr = playback_frame(conn, area_id, run_id); run = fr["run"]; t = fr["t"]
    known = fr["known"]; known = known[(known.is_complete == 1) & (known.week_start <= t)].tail(n_hist)
    fc = fr["forecasts"]
    return {"run_id": run_id, "issue_date": run["issue_date"], "t": d(t), "mode": run["mode"], "note": run["note"] or "", "warnings": run["warnings"],
            "known": [[d(r.week_start), int(r.cases)] for r in known.itertuples()],
            "forecasts": [{"h": int(r.h), "tw": d(r.target_week_start), "point": r.point, "lo80": r.lo80, "hi80": r.hi80, "lo95": r.lo95, "hi95": r.hi95,
                           "y_true": None if pd.isna(r.y_true) else float(r.y_true), "naive": r.naive_point, "status": r.validation_status} for r in fc.itertuples()],
            "alerts": [{"level": a.level, "icon": LEVELS[a.level][1], "label": LEVELS[a.level][0], "message": a.message} for a in fr["alerts"].itertuples()]}


def main(db: str, out: str):
    conn = connect(db); area = conn.execute("SELECT id, name FROM areas ORDER BY id LIMIT 1").fetchone(); area_id = int(area["id"])
    rules = get_setting(conn, "alert_rules", {}); thr = float(rules.get("threshold", 0))
    _, weekly = latest_weekly(conn, area_id)
    latest = conn.execute("SELECT id FROM forecast_runs WHERE area_id=? AND status='ok' AND (note IS NULL OR note NOT LIKE '%MÔ PHỎNG%') ORDER BY id DESC LIMIT 1", (area_id,)).fetchone()
    sims = []
    for s in list_simulations(conn, area_id).sort_values("id").itertuples():
        g = get_simulation(conn, int(s.id)); runs = simulation_runs(conn, int(s.id))
        sims.append({"id": int(s.id), "scenario": s.scenario, "label": SCENARIOS.get(s.scenario, {}).get("label", s.scenario), "factors": g["factors"], "t0": s.t0, "t1": s.t1,
                     "n_runs": int(s.n_runs), "note": s.note or "", "metrics": json.loads(g["metrics"].to_json(orient="records")),
                     "runs": [run_payload(conn, area_id, int(r.run_id)) for r in runs.itertuples()]})
    cmp_ = compare_simulations(conn, area_id)
    research = []
    f = ROOT / "results/metrics/horizon_1_to_8_validation.csv"
    if f.exists():
        hv = pd.read_csv(f); hv = hv[hv.model.isin(["naive", "negbin", "rf_F_p3", "ens_nb_rfF"])]
        research = json.loads(hv[["model", "h", "window", "n", "MAE", "RMSE", "bias", "impr_vs_naive_%", "ci90_lo", "ci90_hi", "cov80", "cov95"]].round(3).to_json(orient="records"))
    payload = {
        "generated": date.today().isoformat(), "app_version": APP_VERSION, "model_version": load_v1_config()["model_version"], "area": area["name"],
        "demo_mode": bool(get_setting(conn, "demo_mode", False)), "threshold": thr, "threshold_source": rules.get("threshold_source", ""),
        "weekly": [[d(r.week_start), int(r.cases), int(r.is_complete)] for r in weekly.itertuples()],
        "latest_run": run_payload(conn, area_id, int(latest["id"]), n_hist=52) if latest else None,
        "simulations": sims, "compare": json.loads(cmp_.to_json(orient="records")) if len(cmp_) else [], "research": research, "scenarios": {k: v["label"] for k, v in SCENARIOS.items()},
    }
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text("window.DEMO = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    print("Đã xuất", out, "-", len(payload["weekly"]), "tuần,", len(sims), "mô phỏng,", sum(len(s["runs"]) for s in sims), "lượt phát,", len(research), "dòng backtest")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--db", default=str(ROOT / "data/demo/cdc_sxh_demo.sqlite")); ap.add_argument("--out", default=str(ROOT / "docs/data.js"))
    a = ap.parse_args(); main(a.db, a.out)

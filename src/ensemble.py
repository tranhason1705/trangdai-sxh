"""Ensemble đơn giản NB + RF F từ các file dự báo rolling-origin đã lưu (trung bình điểm; KDB = hợp hai khoảng).
Chạy sau run_experiments/make_results: python src/ensemble.py -> results/forecasts/ensemble__ens_nb_rfF__h*.csv, results/metrics/ensemble_nb_rfF.csv"""
from __future__ import annotations
import json
import numpy as np, pandas as pd
from common import RES, HORIZONS
from evaluate import metrics, eval_window

WIN = {"dev": ("2023-01-01", "2024-12-31"), "test": ("2025-01-01", "2025-12-31"), "extra": ("2026-01-01", "2026-06-07")}


def main(member_rf: str | None = None, horizons=tuple(range(1, 9))):
    tuned = json.loads((RES / "metrics" / "tuned_selection_dev.json").read_text())
    member_rf = member_rf or f"rf_F_p{tuned['rf_F']['pidx']}"
    rows = []
    for h in horizons:
        nb = pd.read_csv(RES / "forecasts" / f"main__negbin__h{h}.csv", parse_dates=["issue_week", "target_week"]).set_index("target_week")
        rf = pd.read_csv(RES / "forecasts" / f"tune__{member_rf}__h{h}.csv", parse_dates=["issue_week", "target_week"]).set_index("target_week")
        idx = nb.index.intersection(rf.index); e = nb.loc[idx].copy()
        e["y_pred"] = (nb.loc[idx].y_pred + rf.loc[idx].y_pred) / 2
        for q in ("lo80", "lo95"): e[q] = np.fmin(nb.loc[idx][q], rf.loc[idx][q])
        for q in ("hi80", "hi95"): e[q] = np.fmax(nb.loc[idx][q], rf.loc[idx][q])
        e["interval_method"] = "union(nb_dist, conformal_rf)"; e["model"] = "ens_nb_rfF"; e["exp"] = "ensemble"; e["config"] = "NB+RF_F"
        e = e.reset_index().drop(columns=[c for c in e.columns if c.startswith("fit_") or c.startswith("conf_")], errors="ignore")
        e.to_csv(RES / "forecasts" / f"ensemble__ens_nb_rfF__h{h}.csv", index=False)
        for w, (a, b) in WIN.items():
            for name, d in (("ens_nb_rfF", e), ("negbin", nb.reset_index()), (member_rf, rf.reset_index())):
                mm = metrics(eval_window(d, a, b)); rows.append({"model": name, "h": h, "window": w, **{k: mm.get(k) for k in ("n", "MAE", "RMSE", "bias", "cov80", "cov95", "width80", "width95")}})
    r = pd.DataFrame(rows); r.to_csv(RES / "metrics" / "ensemble_nb_rfF.csv", index=False)
    pd.set_option("display.width", 220); print(r.pivot_table(index=["window", "model"], columns="h", values=["MAE", "cov80", "cov95"]).round(2))


if __name__ == "__main__":
    main()

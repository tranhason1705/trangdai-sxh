"""Tổng hợp kết quả kiểm định: bảng so sánh mô hình, chọn siêu tham số trên dev, ablation + DM test,
coverage khoảng dự báo, cảnh báo, độ nhạy, hình vẽ. Chạy sau run_experiments: python src/make_results.py"""
from __future__ import annotations
import json
import numpy as np, pandas as pd
from common import RES, CFG, HORIZONS, load_master, get_logger
from evaluate import load_forecasts, summary_table, eval_window, metrics, metrics_by_year, alert_metrics, diebold_mariano
import plots

log = get_logger("results")
TARGET = CFG["cases"]["target_default"]
WINDOWS = {"dev_2023_2024": ("2023-01-01", "2024-12-31"), "test_2025": ("2025-01-01", "2025-12-31"), "extra_2026": ("2026-01-01", "2026-06-07"),
           "test_2025_plus_2026": ("2025-01-01", "2026-06-07")}
TRAIN_END = CFG["backtest"]["initial_train_end"]
M = RES / "metrics"


def save(df: pd.DataFrame, name: str):
    df.to_csv(M / f"{name}.csv", index=False)
    try:
        (M / f"{name}.md").write_text(df.to_markdown(index=False, floatfmt=".3f"), encoding="utf-8")
    except Exception:
        pass


def pick_tuned(summary: pd.DataFrame) -> dict:
    """Chọn tham số (p-index) cho mỗi (mô hình cây, cấu hình) theo MAE trung bình 4 horizon trên DEV."""
    s = summary[(summary.exp == "tune") & (summary.window == "dev_2023_2024")].copy()
    s["kind"] = s.model.str.split("_").str[0]; s["pidx"] = s.model.str.extract(r"_p(\d+)$")[0].astype(int)
    best = {}
    for (kind, cfg), g in s.groupby(["kind", "config"]):
        mean_mae = g.groupby("pidx").MAE.mean(); per_h = g.pivot_table(index="pidx", columns="h", values="MAE")
        best[f"{kind}_{cfg}"] = {"pidx": int(mean_mae.idxmin()), "dev_mae_mean": float(mean_mae.min()), "all": mean_mae.round(3).to_dict(),
                                 "per_h_best_pidx": {int(h): int(per_h[h].idxmin()) for h in per_h.columns}}
    return best


def main():
    m = load_master()
    fc = load_forecasts(pattern="*.csv"); fc = fc[fc.exp != "smoke"]
    fc.to_csv(RES / "forecasts" / "ALL_forecasts_long.csv.gz", index=False, compression="gzip")
    summ = []
    for exp, g in fc.groupby("exp"):
        s = summary_table(g, m, g.target.iloc[0] if g.target.nunique() == 1 else TARGET, WINDOWS, TRAIN_END); s["exp"] = exp; summ.append(s)
    summary = pd.concat(summ, ignore_index=True)
    save(summary, "summary_all_windows")

    # ----- 1. Bảng chính: baseline + GLM + SARIMA + mô hình cây (tham số đã chọn trên dev) trên TEST 2025
    tuned = pick_tuned(summary); (M / "tuned_selection_dev.json").write_text(json.dumps(tuned, indent=1), encoding="utf-8")
    main_models = [("main", x) for x in ("naive", "ma2", "ma4", "ma8", "seasonal_naive", "seasonal_mean", "poisson", "negbin", "negbin_wx", "sarima_fourier", "sarimax_wx")]
    tuned_models = [("tune", f"{k}_p{v['pidx']}") for k, v in tuned.items()]
    sel = summary[[(e, mo) in main_models + tuned_models for e, mo in zip(summary.exp, summary.model)]].copy()
    sel["model_label"] = sel.apply(lambda r: r.model if r.exp == "main" else r.model.rsplit("_p", 1)[0] + "(tuned)", axis=1)
    for w in WINDOWS:
        t = sel[sel.window == w].pivot_table(index="model_label", columns="h", values=["MAE", "RMSE", "MASE", "bias", "cov80", "cov95", "width80", "width95", "WAPE", "trend_acc"])
        t.columns = [f"{a}_h{b}" for a, b in t.columns]; t = t.reset_index()
        save(t, f"table_models_{w}")
        mae = t[["model_label"] + [f"MAE_h{h}" for h in HORIZONS]].sort_values("MAE_h1"); save(mae, f"table_MAE_{w}")
    # theo năm
    by_year = metrics_by_year(fc[[(e, mo) in main_models + tuned_models for e, mo in zip(fc.exp, fc.model)]]); save(by_year, "metrics_by_year_selected")

    # ----- 2. Ablation khí tượng (tham số mặc định) – dev và test, kèm DM test so với B trên cùng tuần
    abl = summary[summary.exp == "ablation"].copy(); abl["kind"] = abl.model.str.split("_").str[0]
    save(abl.pivot_table(index=["kind", "config"], columns=["window", "h"], values="MAE").round(3).reset_index(), "ablation_MAE_pivot")
    dm_rows = []
    for kind in ("lgbm", "xgb", "rf"):
        for h in HORIZONS:
            base = fc[(fc.exp == "ablation") & (fc.model == f"{kind}_B") & (fc.h == h)].set_index("target_week")
            for cfg in ("A", "C", "D", "E", "F", "F_all"):
                oth = fc[(fc.exp == "ablation") & (fc.model == f"{kind}_{cfg}") & (fc.h == h)].set_index("target_week")
                for w, (s0, e0) in WINDOWS.items():
                    if w == "test_2025_plus_2026": continue
                    idx = base.index.intersection(oth.index); idx = idx[(idx >= pd.Timestamp(s0)) & (idx <= pd.Timestamp(e0))]
                    b = base.loc[idx]; o = oth.loc[idx]; ok = b.y_true.notna()
                    r = diebold_mariano((b.y_true - b.y_pred)[ok].values, (o.y_true - o.y_pred)[ok].values, h)
                    dm_rows.append({"kind": kind, "h": h, "window": w, "compare": f"{cfg} vs B", "MAE_B": float((b.y_true - b.y_pred)[ok].abs().mean()),
                                    f"MAE_{'cfg'}": float((o.y_true - o.y_pred)[ok].abs().mean()), "rel_change_%": 100 * (float((o.y_true - o.y_pred)[ok].abs().mean()) / float((b.y_true - b.y_pred)[ok].abs().mean()) - 1),
                                    "DM_stat(+ = B tốt hơn)": -r["dm"], "p_value": r["p"], "n": r["n"]})
    save(pd.DataFrame(dm_rows), "ablation_DM_vs_B")
    # oracle
    orc = summary[summary.exp == "oracle"]; save(orc[["model", "window", "h", "n", "MAE", "RMSE", "bias"]], "oracle_weather_experiment")

    # ----- 3. Chiến lược direct / recursive / multi-output (config B, lgbm/rf mặc định)
    strat = summary[(summary.exp == "strategy") | ((summary.exp == "ablation") & summary.model.isin(["lgbm_B", "rf_B"]))]
    save(strat.pivot_table(index=["exp", "model"], columns=["window", "h"], values="MAE").round(3).reset_index(), "strategies_direct_vs_recursive")

    # ----- 4. Cảnh báo (ngưỡng P90 trên tập huấn luyện 2020–2022) – mô hình chọn + naive + negbin
    al_rows = []
    for (exp, model) in main_models + tuned_models:
        for h in HORIZONS:
            for w in ("dev_2023_2024", "test_2025", "test_2025_plus_2026"):
                d = eval_window(fc[(fc.exp == exp) & (fc.model == model) & (fc.h == h)], *WINDOWS[w])
                if d.empty: continue
                a = alert_metrics(d, m, TARGET, TRAIN_END, 0.9); a.update({"exp": exp, "model": model, "h": h, "window": w}); al_rows.append(a)
    save(pd.DataFrame(al_rows), "alert_metrics_P90")

    # ----- 5. Độ nhạy
    sens = summary[summary.exp == "sensitivity"]
    save(sens[["model", "window", "h", "n", "MAE", "RMSE", "bias", "cov80", "cov95"]].sort_values(["model", "window", "h"]), "sensitivity_all")

    # ----- 6. Chọn mô hình cho từng horizon THEO DEV (không nhìn test), rồi báo cáo test
    cand = sel[sel.window == "dev_2023_2024"]
    choice = {}
    for h in HORIZONS:
        c = cand[cand.h == h].sort_values("MAE").iloc[0]
        choice[h] = {"exp": c.exp, "model": c.model, "label": c.model_label, "dev_MAE": float(c.MAE)}
        tst = sel[(sel.window == "test_2025") & (sel.h == h) & (sel.model == c.model)]
        choice[h]["test_MAE"] = float(tst.MAE.iloc[0]) if len(tst) else None
        nv = sel[(sel.window == "test_2025") & (sel.h == h) & (sel.model == "naive")]
        choice[h]["naive_test_MAE"] = float(nv.MAE.iloc[0]) if len(nv) else None
        choice[h]["dev_ranking_top5"] = cand[cand.h == h].sort_values("MAE")[["model_label", "MAE"]].head(5).round(3).to_dict("records")
    (M / "model_choice_by_horizon.json").write_text(json.dumps(choice, indent=1, ensure_ascii=False, default=str), encoding="utf-8")

    # ----- 7. Hình
    names = {h: (choice[h]["exp"], choice[h]["model"]) for h in HORIZONS}
    plots.fig_forecast_vs_actual(fc, names)
    sel2 = sel.drop(columns=["model", "exp"]).rename(columns={"model_label": "model"})
    plots.fig_metrics_by_horizon(sel2, "test_2025"); plots.fig_metrics_by_horizon(sel2, "dev_2023_2024")
    thr = float(m.loc[m.week_start <= pd.Timestamp(TRAIN_END), TARGET].quantile(0.9))
    plots.fig_intervals_and_alerts(fc, names, thr)
    plots.fig_ablation(abl, "dev_2023_2024"); plots.fig_ablation(abl, "test_2025")
    log.info("xong. Lựa chọn theo dev: %s", {h: v["label"] for h, v in choice.items()})
    print(json.dumps(choice, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()

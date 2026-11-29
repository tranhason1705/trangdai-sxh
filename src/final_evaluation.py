"""Đánh giá cuối cùng theo horizon với khoảng bất định của mức cải thiện.

Với mỗi h và mô hình: MAE/RMSE/WAPE/bias trên test 2025; mức cải thiện tương đối so với naive và MA2 kèm KTC 90%
bằng moving-block bootstrap (block 8 tuần, 2000 lần) trên các sai số cùng tuần đích; DM test vs naive;
sai số giai đoạn tăng ca (các tuần đích mà Y_{t+h} > Y_t và Y_{t+h} ≥ 10); coverage 80/95.
Lựa chọn mô hình: theo dev (giao thức). Ứng viên hậu nghiệm được gắn nhãn riêng.
Chạy sau make_results: python src/final_evaluation.py -> results/metrics/final_*.csv, final_selection.json
"""
from __future__ import annotations
import json
import numpy as np, pandas as pd
from common import RES, CFG, HORIZONS, load_master, get_logger
from evaluate import load_forecasts, eval_window, metrics, diebold_mariano

log = get_logger("final_eval")
M = RES / "metrics"; TARGET = CFG["cases"]["target_default"]
WIN = {"dev": ("2023-01-01", "2024-12-31"), "test": ("2025-01-01", "2025-12-31"), "extra": ("2026-01-01", "2026-06-07")}


def block_bootstrap_ratio(e_model: np.ndarray, e_base: np.ndarray, h: int, B: int = 2000, block: int = 8, seed: int = 0):
    """KTC của (MAE_model / MAE_base − 1) bằng moving-block bootstrap trên cặp sai số theo thời gian."""
    rng = np.random.default_rng(seed); n = len(e_model); nb = int(np.ceil(n / block)); ratios = []
    for _ in range(B):
        starts = rng.integers(0, n - block + 1, nb); idx = np.concatenate([np.arange(s, s + block) for s in starts])[:n]
        ratios.append(np.mean(np.abs(e_model[idx])) / np.mean(np.abs(e_base[idx])) - 1)
    r = np.array(ratios); return float(np.quantile(r, 0.05)), float(np.quantile(r, 0.95)), float((r >= 0).mean())


def main():
    m = load_master(); fc = load_forecasts(pattern="*.csv"); fc = fc[~fc.exp.isin(["smoke", "audit", "seeds", "repro"])]
    tuned = json.loads((M / "tuned_selection_dev.json").read_text())
    cand = [("main", x) for x in ("naive", "ma2", "ma4", "seasonal_mean", "poisson", "negbin", "negbin_wx", "sarima_fourier", "sarimax_wx")] + \
           [("tune", f"{k}_p{v['pidx']}") for k, v in tuned.items()] + [("ensemble", "ens_nb_rfF")]
    rows = []
    for exp, model in cand:
        for h in HORIZONS:
            d = fc[(fc.exp == exp) & (fc.model == model) & (fc.h == h)].set_index("target_week")
            if d.empty: continue
            nv = fc[(fc.exp == "main") & (fc.model == "naive") & (fc.h == h)].set_index("target_week")
            ma = fc[(fc.exp == "main") & (fc.model == "ma2") & (fc.h == h)].set_index("target_week")
            for w, (a, b) in WIN.items():
                dd = eval_window(d.reset_index(), a, b).set_index("target_week"); idx = dd.index.intersection(nv.index).intersection(ma.index)
                if len(idx) < 10: continue
                mm = metrics(dd.loc[idx].reset_index())
                e = (dd.loc[idx].y_true - dd.loc[idx].y_pred).values; en = (nv.loc[idx].y_true - nv.loc[idx].y_pred).values; em = (ma.loc[idx].y_true - ma.loc[idx].y_pred).values
                lo, hi, p_worse = block_bootstrap_ratio(e, en, h); lo2, hi2, _ = block_bootstrap_ratio(e, em, h)
                dm = diebold_mariano(e, en, h)
                # giai đoạn tăng ca: Y_{t+h} > Y_t và Y_{t+h} >= 10
                rise = dd.loc[idx]; rise = rise[(rise.y_true > rise.y_last) & (rise.y_true >= 10)]
                rows.append({"model": model, "exp": exp, "h": h, "window": w, "n": len(idx), "MAE": mm["MAE"], "RMSE": mm["RMSE"], "WAPE": mm["WAPE"], "bias": mm["bias"],
                             "impr_vs_naive_%": 100 * (mm["MAE"] / np.mean(np.abs(en)) - 1), "ci90_lo_%": 100 * lo, "ci90_hi_%": 100 * hi, "P(no better than naive)": p_worse,
                             "impr_vs_ma2_%": 100 * (mm["MAE"] / np.mean(np.abs(em)) - 1), "ci90_ma2_lo_%": 100 * lo2, "ci90_ma2_hi_%": 100 * hi2,
                             "DM_vs_naive_p": dm["p"], "MAE_rising_weeks": float((rise.y_true - rise.y_pred).abs().mean()) if len(rise) else np.nan,
                             "bias_rising_weeks": float((rise.y_pred - rise.y_true).mean()) if len(rise) else np.nan, "n_rising": len(rise),
                             "MAE_high_weeks": mm["MAE_high_weeks"], "cov80": mm.get("cov80"), "cov95": mm.get("cov95"), "width80": mm.get("width80"), "trend_acc": mm["trend_acc"]})
    out = pd.DataFrame(rows); out.to_csv(M / "final_evaluation_by_horizon.csv", index=False)
    # chọn theo dev; ghi test riêng
    sel = {}
    dev = out[(out.window == "dev") & (out.exp != "ensemble")]
    for h in HORIZONS:
        c = dev[dev.h == h].sort_values("MAE").iloc[0]
        t = out[(out.window == "test") & (out.h == h) & (out.model == c.model)].iloc[0]
        best_test = out[(out.window == "test") & (out.h == h)].sort_values("MAE").iloc[0]
        sel[h] = {"selected_by_dev": c.model, "dev_MAE": round(float(c.MAE), 3), "test_MAE": round(float(t.MAE), 3), "test_RMSE": round(float(t.RMSE), 3), "test_WAPE": round(float(t.WAPE), 3),
                  "test_bias": round(float(t.bias), 3), "test_impr_vs_naive_%": round(float(t["impr_vs_naive_%"]), 1), "test_ci90_%": [round(float(t["ci90_lo_%"]), 1), round(float(t["ci90_hi_%"]), 1)],
                  "test_DM_p_vs_naive": round(float(t.DM_vs_naive_p), 3), "test_cov80": t.cov80, "test_cov95": t.cov95,
                  "post_hoc_best_on_test (ứng viên cần kiểm định độc lập)": best_test.model, "post_hoc_test_MAE": round(float(best_test.MAE), 3)}
    (M / "final_selection.json").write_text(json.dumps(sel, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    pd.set_option("display.width", 250)
    print(out[out.window == "test"][["model", "h", "MAE", "RMSE", "WAPE", "bias", "impr_vs_naive_%", "ci90_lo_%", "ci90_hi_%", "DM_vs_naive_p", "MAE_rising_weeks", "cov80", "cov95"]].round(2).sort_values(["h", "MAE"]).to_string())
    print(json.dumps(sel, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()

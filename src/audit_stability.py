"""Kiểm tra ổn định mô hình.
 (a) GLM: tỷ lệ hội tụ, phương pháp đã dùng, quỹ đạo alpha và hệ số theo mốc phát (từ file dự báo có cột fit_*).
 (b) SARIMA-Fourier: cờ hội tụ, tham số theo mốc.
 (c) Mô hình cây: chạy lại với 5 seed khác nhau tại cấu hình đã chọn (h = 1, 4, 8) -> độ lệch chuẩn MAE giữa seed.
 (d) Tái lập: chạy lại y hệt (cùng seed) và so khớp từng dự báo.
 (e) Overfitting: sai số trong mẫu vs ngoài mẫu tại một số mốc.
Chạy: python src/audit_stability.py [--part glm|sarima|seeds|repro|overfit|all] -> results/metrics/stability_*.csv/json
"""
from __future__ import annotations
import argparse, json, glob
import numpy as np, pandas as pd, statsmodels.api as sm
from common import CFG, RES, load_master, get_logger, set_seed, HORIZONS
from features import build_supervised, feature_columns, select_weather_lags, fourier
from models import SarimaxFourier, TreeModel, CountGLM
from backtesting import run_direct, factory_tree, origins_for
from evaluate import eval_window, metrics

log = get_logger("audit_stability")
TARGET = CFG["cases"]["target_default"]; M = RES / "metrics"
WIN = {"dev": ("2023-01-01", "2024-12-31"), "test": ("2025-01-01", "2025-12-31")}


def part_glm():
    rows = []
    for f in sorted(glob.glob(str(RES / "forecasts" / "*negbin*__h*.csv")) + glob.glob(str(RES / "forecasts" / "*poisson*__h*.csv"))):
        d = pd.read_csv(f)
        if "fit_method" not in d: continue
        rows.append({"file": f.split("\\")[-1].split("/")[-1], "n": len(d), "converged_rate": float(d.fit_converged.mean()),
                     "methods": d.fit_method.value_counts().to_dict(), "alpha_min": float(d.fit_alpha.min()), "alpha_median": float(d.fit_alpha.median()),
                     "alpha_max": float(d.fit_alpha.max()), "n_pred_exactly_1": int((np.abs(d.y_pred - 1) < 1e-9).sum())})
    out = pd.DataFrame(rows); out.to_csv(M / "stability_glm_convergence.csv", index=False); print(out.to_string())
    # hệ số theo thời gian (NB h=4, GLM)
    m = load_master(); sup = build_supervised(m, TARGET, 4, include_weather=False); cols = feature_columns(sup, "GLM")
    traj = []
    for t in origins_for(m, "2023-01-02", "2026-06-01")[::8]:
        tr = sup[(sup.target_week <= t) & sup.y.notna()].dropna(subset=cols)
        g = CountGLM("nb", cols).fit(tr[cols], tr.y, {})
        traj.append({"issue_week": str(t.date()), "alpha": g.alpha, "method": g.fit_info["method"], **{c: float(b) for c, b in zip(["const"] + cols, g.beta)}})
    pd.DataFrame(traj).to_csv(M / "stability_nb_coef_trajectory_h4.csv", index=False)


def part_sarima():
    m = load_master(); rows = []
    for t in origins_for(m, "2023-01-02", "2026-06-01")[::4]:
        y = m.loc[m.week_start <= t, TARGET].astype(float).reset_index(drop=True)
        try:
            s = SarimaxFourier(order=(1, 0, 1), K=2).fit_series(y, None)
            rows.append({"issue_week": str(t.date()), "converged": bool(s.res.mle_retvals.get("converged", True)), "llf": float(s.res.llf),
                         **{n: float(v) for n, v in zip(s.res.model.param_names, s.res.params)}})
        except Exception as e:  # noqa: BLE001
            rows.append({"issue_week": str(t.date()), "converged": False, "error": str(e)})
    d = pd.DataFrame(rows); d.to_csv(M / "stability_sarima_params.csv", index=False)
    print("SARIMA converged rate:", d.converged.mean(), "| ar.L1 range", d.get("ar.L1", pd.Series()).min(), d.get("ar.L1", pd.Series()).max())


def part_seeds():
    m = load_master(); org = origins_for(m, "2023-01-02", "2026-06-01")
    tuned = json.loads((M / "tuned_selection_dev.json").read_text()); grid = json.loads((M / "tune_grid.json").read_text())
    rows = []
    for kind, cfg in (("rf", "F"), ("rf", "B"), ("lgbm", "B"), ("xgb", "F")):
        params = grid[kind][tuned[f"{kind}_{cfg}"]["pidx"]]
        for seed in (1, 2, 3, 4, 5):
            fac = lambda cols, p=params, s=seed, k=kind: TreeModel(k, p, cols, seed=s)
            res = run_direct(m, fac, f"{kind}_{cfg}_seed{seed}", "seeds", cfg, TARGET, org, horizons=[1, 4, 8], save=False)
            for h, d in res.items():
                for w, (a, b) in WIN.items():
                    mm = metrics(eval_window(d, a, b)); rows.append({"model": f"{kind}_{cfg}", "seed": seed, "h": h, "window": w, "MAE": mm["MAE"], "bias": mm["bias"]})
            log.info("seeds %s_%s seed=%d xong", kind, cfg, seed)
    d = pd.DataFrame(rows); d.to_csv(M / "stability_seeds_raw.csv", index=False)
    s = d.groupby(["model", "window", "h"]).MAE.agg(["mean", "std", "min", "max"]).reset_index(); s.to_csv(M / "stability_seeds_summary.csv", index=False); print(s.round(3).to_string())


def part_repro():
    """Chạy lại y hệt một số cấu hình (cùng seed) và so với file đã lưu."""
    m = load_master(); org = origins_for(m, "2023-01-02", "2026-06-01"); rows = []
    tuned = json.loads((M / "tuned_selection_dev.json").read_text()); grid = json.loads((M / "tune_grid.json").read_text())
    checks = {("tune", "rf_F_p3", "F", "rf"), ("tune", "lgbm_B_p0", "B", "lgbm"), ("tune", "xgb_F_p4", "F", "xgb")}
    for exp, name, cfg, kind in checks:
        params = grid[kind][int(name.rsplit("_p", 1)[1])]
        for h in (1, 8):
            new = run_direct(m, factory_tree(kind, params), name, "repro", cfg, TARGET, org, horizons=[h], save=False)[h]
            old = pd.read_csv(RES / "forecasts" / f"{exp}__{name}__h{h}.csv", parse_dates=["issue_week"])
            j = old.merge(new, on="issue_week", suffixes=("_old", "_new"))
            jt = j[j.target_week_old.between("2025-01-01", "2025-12-31")]
            rows.append({"model": name, "h": h, "n": len(j), "max_abs_diff_pred": float((j.y_pred_old - j.y_pred_new).abs().max()),
                         "MAE_old_test": float((jt.y_true_old - jt.y_pred_old).abs().mean()), "MAE_new_test": float((jt.y_true_old - jt.y_pred_new).abs().mean())})
            log.info("repro %s h=%d max diff %.2e", name, h, rows[-1]["max_abs_diff_pred"])
    d = pd.DataFrame(rows); d.to_csv(M / "stability_reproducibility.csv", index=False); print(d.to_string())


def part_overfit():
    m = load_master(); rows = []
    tuned = json.loads((M / "tuned_selection_dev.json").read_text()); grid = json.loads((M / "tune_grid.json").read_text())
    for t in pd.DatetimeIndex(["2023-12-25", "2024-12-30", "2025-06-30"]):
        for h in (1, 4, 8):
            for kind, cfg in (("rf", "F"), ("lgbm", "B"), ("xgb", "F")):
                sup = build_supervised(m, TARGET, h, include_weather=cfg != "B")
                sel = select_weather_lags(sup, pd.Timestamp("2022-12-31")) if cfg != "B" else None
                cols = [c for c in feature_columns(sup, cfg, selected_lags=sel) if c in sup.columns]
                tr = sup[(sup.target_week <= t) & sup.y.notna()].dropna(subset=cols)
                te = sup[(sup.issue_week > t) & (sup.issue_week <= t + pd.Timedelta(weeks=26)) & sup.y.notna()].dropna(subset=cols)
                mdl = TreeModel(kind, grid[kind][tuned[f"{kind}_{cfg}"]["pidx"]], cols).fit(tr[cols], tr.y, {})
                rows.append({"origin": str(t.date()), "h": h, "model": f"{kind}_{cfg}", "MAE_in_sample": float(np.abs(tr.y - mdl.predict(tr[cols], {})).mean()),
                             "MAE_next26w": float(np.abs(te.y - mdl.predict(te[cols], {})).mean()) if len(te) else np.nan, "n_train": len(tr)})
            sup = build_supervised(m, TARGET, h, include_weather=False); cols = feature_columns(sup, "GLM")
            tr = sup[(sup.target_week <= t) & sup.y.notna()].dropna(subset=cols); te = sup[(sup.issue_week > t) & (sup.issue_week <= t + pd.Timedelta(weeks=26)) & sup.y.notna()]
            g = CountGLM("nb", cols).fit(tr[cols], tr.y, {})
            rows.append({"origin": str(t.date()), "h": h, "model": "negbin", "MAE_in_sample": float(np.abs(tr.y - g.predict(tr[cols], {})).mean()),
                         "MAE_next26w": float(np.abs(te.y - g.predict(te[cols], {})).mean()) if len(te) else np.nan, "n_train": len(tr)})
    d = pd.DataFrame(rows); d["ratio_out_in"] = d.MAE_next26w / d.MAE_in_sample; d.to_csv(M / "stability_overfit.csv", index=False); print(d.round(2).to_string())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--part", default="all"); a = ap.parse_args(); set_seed()
    for p in (["glm", "sarima", "seeds", "repro", "overfit"] if a.part == "all" else [a.part]):
        globals()[f"part_{p}"]()

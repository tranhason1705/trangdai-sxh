"""Phát dự báo vận hành: forecast_dengue(issue_date, horizons) -> dự báo điểm + KDB 80/95% cho từng tuần đích.

Cách dùng:
  python src/forecast.py --issue-date 2026-06-13 --horizons 1 2 4 8 [--all-8]
Mô hình cho từng horizon lấy từ results/metrics/model_choice_by_horizon.json (chọn trên dev), có thể ghi đè bằng
configs/deployment.yaml. Mô hình huấn luyện lại trên toàn bộ dữ liệu có nhãn đến tuần phát, lưu vào models/ kèm metadata.
Khoảng dự báo: phân phối NB nếu mô hình là negbin; ngược lại conformal trên sai số ngoài mẫu rolling-origin đã lưu
(results/forecasts) với tuần đích ≤ tuần phát.
"""
from __future__ import annotations
import argparse, json, pickle
from datetime import datetime, timezone
import numpy as np, pandas as pd, yaml
from common import CFG, RES, MODELS, ROOT, HORIZONS, load_master, week_start_of, get_logger, set_seed
from features import build_supervised, feature_columns, select_weather_lags
from models import CountGLM, TreeModel, Naive, MovingAverage, SeasonalMean, SeasonalNaive, ConformalLog, SarimaxFourier
from backtesting import QS

log = get_logger("forecast")
VERSION = "0.1.0"


def _factory(label: str, cols):
    """label ví dụ: 'negbin', 'lgbm_B(tuned)', 'xgb_F(tuned)', 'naive', 'ma4'."""
    base = label.replace("(tuned)", "")
    if base in ("naive",): return Naive()
    if base.startswith("ma"): return MovingAverage(int(base[2:]))
    if base == "seasonal_mean": return SeasonalMean()
    if base == "seasonal_naive": return SeasonalNaive()
    if base in ("negbin", "negbin_wx"): return CountGLM("nb", cols)
    if base == "poisson": return CountGLM("poisson", cols)
    kind, cfg = base.split("_", 1)
    params = None
    if "(tuned)" in label:
        tuned = json.loads((RES / "metrics" / "tuned_selection_dev.json").read_text(encoding="utf-8"))
        grid = json.loads((RES / "metrics" / "tune_grid.json").read_text(encoding="utf-8"))
        params = grid[kind][tuned[f"{kind}_{cfg}"]["pidx"]]
    return TreeModel(kind, params, cols)


def _config_of(label: str) -> str:
    base = label.replace("(tuned)", "")
    if base in ("naive", "seasonal_mean", "seasonal_naive") or base.startswith("ma"): return "A"
    if base == "negbin_wx": return "GLM_WX"
    if base in ("negbin", "poisson"): return "GLM"
    return base.split("_", 1)[1]


def forecast_dengue(issue_date: str, horizons=(1, 2, 4, 8), target: str | None = None, model_override: dict | None = None,
                    save_models: bool = True) -> pd.DataFrame:
    set_seed()
    target = target or CFG["cases"]["target_default"]
    m = load_master()
    issue = pd.Timestamp(issue_date)
    t = week_start_of(issue) - pd.Timedelta(weeks=1) if issue.weekday() != 6 else week_start_of(issue)  # tuần hoàn chỉnh cuối cùng
    t = min(t, m.loc[m.week_complete, "week_start"].max())
    data_last = m.week_start.max() + pd.Timedelta(days=6)
    choice = json.loads((RES / "metrics" / "model_choice_by_horizon.json").read_text(encoding="utf-8"))
    dep = ROOT / "configs/deployment.yaml"
    override = (yaml.safe_load(dep.read_text(encoding="utf-8")) or {}).get("models_by_horizon", {}) if dep.exists() else {}
    override.update(model_override or {})
    rows = []
    sarima_cache: dict = {}
    for h in horizons:
        h_near = min(HORIZONS, key=lambda x: (abs(x - h), -x))  # horizon chuẩn gần nhất (3->2/4 -> chọn 4, 5->4, 6->4/8 -> 8, 7->8)
        label = (override.get(h) or override.get(str(h)) or override.get(h_near) or override.get(str(h_near))
                 or choice.get(str(h), choice.get(str(h_near)))["label"])
        if label.startswith("ens_nb_rf"):
            parts = forecast_dengue(issue_date, [h], target, {h: "negbin"}, save_models=save_models), forecast_dengue(issue_date, [h], target, {h: "rf_F(tuned)"}, save_models=save_models)
            a, b = parts[0].iloc[0], parts[1].iloc[0]
            row = a.to_dict(); row.update(model="ens_nb_rfF", config="NB+RF_F", point=round((a.point + b.point) / 2, 2),
                                          lo80=float(np.nanmin([a.lo80, b.lo80])), lo95=float(np.nanmin([a.lo95, b.lo95])), hi80=float(np.nanmax([a.hi80, b.hi80])), hi95=float(np.nanmax([a.hi95, b.hi95])),
                                          interval_method="union(nb_dist, conformal_rf)", n_train=int(min(a.n_train, b.n_train)))
            row = {k: v for k, v in row.items() if k not in ("data_last_updated", "forecast_issued_utc", "pipeline_version", "warnings")}
            rows.append(row); continue
        if label.startswith("sarima"):
            # SARIMA(1,0,1)+Fourier K=2 trên log1p, fit một lần trên toàn bộ lịch sử ≤ t, dự báo nhiều bước
            if "m" not in sarima_cache:
                y_hist = m.loc[m.week_start <= t, target].astype(float).reset_index(drop=True)
                sm_ = SarimaxFourier(order=(1, 0, 1), K=2).fit_series(y_hist, None)
                point, Q = sm_.forecast(8, None); sarima_cache.update(m=sm_, point=point, Q=Q, n=len(y_hist))
            point, Q = sarima_cache["point"], sarima_cache["Q"]
            rows.append({"issue_date": str(issue.date()), "issue_week_start": str(t.date()), "last_observed_week_start": str(t.date()), "h": h,
                         "target_week_start": str((t + pd.Timedelta(weeks=h)).date()), "target_week_end": str((t + pd.Timedelta(weeks=h, days=6)).date()),
                         "model": label, "config": "SARIMA", "point": round(float(point[h - 1]), 2), "n_train": sarima_cache["n"],
                         "y_last_observed": float(m.loc[m.week_start == t, target].iloc[0]), "lo95": float(Q.loc[h - 1, 0.025]), "lo80": float(Q.loc[h - 1, 0.1]),
                         "hi80": float(Q.loc[h - 1, 0.9]), "hi95": float(Q.loc[h - 1, 0.975]), "interval_method": "sarima_predictive_lognormal"})
            if save_models:
                stem = MODELS / f"{label}_h{h}_{t.date()}"
                stem.with_suffix(".json").write_text(json.dumps({"model": label, "h": h, "order": [1, 0, 1], "K": 2, "trained_utc": datetime.now(timezone.utc).isoformat(),
                    "issue_week": str(t.date()), "train_rows": sarima_cache["n"], "params": dict(zip(sarima_cache["m"].res.model.param_names, map(float, sarima_cache["m"].res.params))),
                    "version": VERSION, "data_cutoff": CFG["cases"]["data_cutoff"]}, indent=1, ensure_ascii=False), encoding="utf-8")
            continue
        cfg = _config_of(label)
        sup = build_supervised(m, target, h, include_weather=cfg not in ("A", "B", "GLM"))
        sel = select_weather_lags(sup, pd.Timestamp(CFG["backtest"]["initial_train_end"])) if cfg not in ("A", "B", "GLM") else None
        cols = [c for c in feature_columns(sup, cfg, selected_lags=sel) if c in sup.columns]
        tr = sup[(sup.target_week <= t) & sup.y.notna()].dropna(subset=cols + ["y"])
        Xi = sup[sup.issue_week == t]
        if Xi.empty or Xi[cols].isna().any(axis=1).iloc[0]:
            raise ValueError(f"Thiếu đặc trưng tại tuần phát {t.date()} (khí tượng chưa cập nhật?)")
        hist = {d: v for d, v in zip(m.week_start, m[target].astype(float)) if d <= t}
        meta_tr = {"history": hist, "y_last": tr.y_last, "issue_week": tr.issue_week, "target_week": tr.target_week}
        meta_te = {"history": hist, "y_last": Xi.y_last, "issue_week": Xi.issue_week, "target_week": Xi.target_week}
        model = _factory(label, cols).fit(tr[cols], tr.y, meta_tr)
        yhat = float(model.predict(Xi[cols], meta_te)[0])
        row = {"issue_date": str(issue.date()), "issue_week_start": str(t.date()), "last_observed_week_start": str(t.date()), "h": h,
               "target_week_start": str((t + pd.Timedelta(weeks=h)).date()), "target_week_end": str((t + pd.Timedelta(weeks=h, days=6)).date()),
               "model": label, "config": cfg, "point": round(yhat, 2), "n_train": len(tr), "y_last_observed": float(Xi.y_last.iloc[0])}
        if getattr(model, "has_dist", False):
            Q = model.predict_quantiles(Xi[cols], meta_te, QS).iloc[0]
            row.update(lo95=float(Q[0.025]), lo80=float(Q[0.1]), hi80=float(Q[0.9]), hi95=float(Q[0.975]), interval_method="negative_binomial_predictive")
        else:
            # conformal: sai số log ngoài mẫu từ backtest của đúng mô hình/h với tuần đích ≤ t
            # h ngoài {1,2,4,8} không có backtest riêng -> dùng sai số của horizon gần nhất lớn hơn (xấp xỉ, ghi rõ)
            h_ref = h if h in HORIZONS else min([x for x in HORIZONS if x >= h] or [max(HORIZONS)])
            exp = choice.get(str(h_ref), {}).get("exp", "main"); mname = choice.get(str(h_ref), {}).get("model", label)
            f = RES / "forecasts" / f"{exp}__{mname}__h{h_ref}.csv"
            resid = np.array([])
            if f.exists():
                bt = pd.read_csv(f, parse_dates=["target_week"]); bt = bt[(bt.target_week <= t) & bt.y_true.notna()]
                resid = (np.log1p(bt.y_true) - np.log1p(bt.y_pred)).values
            ci = ConformalLog().intervals(yhat, resid)
            row.update(lo95=max(ci["lo95"], 0.0), lo80=max(ci["lo80"], 0.0), hi80=ci["hi80"], hi95=ci["hi95"],
                       interval_method=f"conformal_log(n={ci['n_resid']}" + (f", resid h={h_ref})" if h_ref != h else ")"))
        rows.append(row)
        if save_models:
            meta = {"model": label, "h": h, "config": cfg, "target": target, "trained_utc": datetime.now(timezone.utc).isoformat(), "issue_week": str(t.date()),
                    "train_rows": len(tr), "train_target_min": str(tr.target_week.min().date()), "train_target_max": str(tr.target_week.max().date()),
                    "features": cols, "selected_weather_lags": {k: v for k, v in (sel or {}).items() if not k.endswith("_rho")}, "version": VERSION,
                    "data_cutoff": CFG["cases"]["data_cutoff"]}
            stem = MODELS / f"{label.replace('(', '_').replace(')', '')}_h{h}_{t.date()}"
            with open(stem.with_suffix(".pkl"), "wb") as fh: pickle.dump(model, fh)
            stem.with_suffix(".json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    out = pd.DataFrame(rows)
    out["data_last_updated"] = str(data_last.date()); out["forecast_issued_utc"] = datetime.now(timezone.utc).isoformat(); out["pipeline_version"] = VERSION
    warn = []
    if issue > pd.Timestamp(CFG["cases"]["data_cutoff"]) + pd.Timedelta(days=7):
        warn.append(f"Dữ liệu ca bệnh chỉ đến {CFG['cases']['data_cutoff']}; dự báo phát tại {issue.date()} dùng mốc quan sát cuối {t.date()}.")
    if t >= pd.Timestamp("2025-12-29"): warn.append("Tuần gần nhất thuộc hệ thống báo cáo TT54 (2026), có thể còn thiếu ca do báo cáo trễ.")
    out["warnings"] = " | ".join(warn)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--issue-date", default=CFG["cases"]["data_cutoff"]); ap.add_argument("--horizons", nargs="+", type=int, default=[1, 2, 4, 8])
    ap.add_argument("--all-8", action="store_true", help="dự báo đường 1..8 tuần"); ap.add_argument("--target", default=None)
    a = ap.parse_args()
    hs = list(range(1, 9)) if a.all_8 else a.horizons
    df = forecast_dengue(a.issue_date, hs, a.target)
    outf = RES / "forecasts" / f"operational_forecast_{a.issue_date}.csv"; df.to_csv(outf, index=False)
    pd.set_option("display.width", 200)
    print(df[["issue_week_start", "h", "target_week_start", "model", "point", "lo80", "hi80", "lo95", "hi95", "interval_method"]].to_string(index=False))
    print(df.warnings.iloc[0]); print("->", outf)

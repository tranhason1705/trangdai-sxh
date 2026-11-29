"""Kiểm định rolling-origin (expanding window), huấn luyện lại mỗi tuần.

Với mốc phát dự báo t (tuần hoàn chỉnh cuối cùng đã quan sát) và thời hạn h:
  * tập huấn luyện = các cặp (X_s, Y_{s+h}) với s + h ≤ t  (nhãn đã quan sát tại t)  -> không rò rỉ nhãn tương lai;
  * đặc trưng X_t chỉ dùng dữ liệu ≤ t (đã bảo đảm trong features.py);
  * khoảng dự báo conformal dùng sai số ngoài mẫu của các mốc s với s + h ≤ t.
Kết quả lưu results/forecasts/<exp>__<model>__h<h>.csv (một dòng = một mốc phát).
"""
from __future__ import annotations
import json, time
import numpy as np, pandas as pd
from common import CFG, RES, HORIZONS, get_logger, set_seed
from features import build_supervised, feature_columns, select_weather_lags
from models import (Naive, MovingAverage, SeasonalNaive, SeasonalMean, CountGLM, SarimaxFourier, TreeModel, MultiOutputRF, ConformalLog)

log = get_logger("backtest")
QS = (0.025, 0.1, 0.5, 0.9, 0.975)


def _history(master: pd.DataFrame, target: str) -> dict:
    return dict(zip(master.week_start, master[target].astype(float)))


def _train_mask(sup: pd.DataFrame, t: pd.Timestamp, exclude_covid: bool, train_start: pd.Timestamp | None, window_years: int | None,
                exclude_years: tuple = ()):
    m = (sup.target_week <= t) & sup.y.notna()
    if exclude_covid:  # giai đoạn giãn cách COVID-19 Đồng Nai (Chỉ thị 16 từ 9/7/2021) + các tháng báo cáo rất thấp đến hết 2021
        m &= ~sup.target_week.between(pd.Timestamp("2021-07-01"), pd.Timestamp("2021-12-31"))
    for yr in exclude_years:
        m &= sup.target_week.dt.year != yr
    if train_start is not None:
        m &= sup.issue_week >= train_start
    if window_years is not None:
        m &= sup.target_week > t - pd.Timedelta(weeks=52 * window_years)
    return m


def run_direct(master: pd.DataFrame, model_factory, model_name: str, exp: str, config: str, target: str,
               origins: pd.DatetimeIndex, horizons=HORIZONS, src: str = "pw", oracle: bool = False,
               exclude_covid: bool = False, window_years: int | None = None, lag_select_end: str | None = None,
               save: bool = True, conformal_window: int = 104, retrain_every: int = 1, exclude_years: tuple = ()) -> dict[int, pd.DataFrame]:
    """model_factory(cols) -> model. Chạy direct forecasting cho từng h. Trả về {h: DataFrame}."""
    set_seed()
    hist = _history(master, target)
    out = {}
    lag_sel_end = pd.Timestamp(lag_select_end or CFG["backtest"]["initial_train_end"])
    for h in horizons:
        sup = build_supervised(master, target, h, src=src, include_weather=config not in ("A", "B", "GLM"), oracle=oracle)
        sel = select_weather_lags(sup, lag_sel_end) if config not in ("A", "B", "GLM") else None
        cols = feature_columns(sup, config, K=int(CFG["forecast"]["fourier_K"]), selected_lags=sel)
        need = [c for c in cols if c in sup.columns]
        rows = []; resid_log: list[tuple[pd.Timestamp, float]] = []  # (target_week, log-resid) để conformal
        conf = ConformalLog(window=conformal_window)
        model = None; t0 = time.time()
        for k, t in enumerate(origins):
            Xi = sup[sup.issue_week == t]
            if Xi.empty or Xi[need].isna().any(axis=1).iloc[0]:
                continue
            tr = sup[_train_mask(sup, t, exclude_covid, None, window_years, exclude_years)].dropna(subset=need + ["y"])
            if len(tr) < 30:
                continue
            meta_tr = {"history": {d: v for d, v in hist.items() if d <= t}, "y_last": tr.y_last, "issue_week": tr.issue_week, "target_week": tr.target_week}
            if model is None or k % retrain_every == 0:
                model = model_factory(need).fit(tr[need], tr.y, meta_tr)
            meta_te = {"history": meta_tr["history"], "y_last": Xi.y_last, "issue_week": Xi.issue_week, "target_week": Xi.target_week}
            yhat = float(model.predict(Xi[need], meta_te)[0])
            tw = Xi.target_week.iloc[0]; ytrue = Xi.y.iloc[0]
            row = {"issue_week": t, "target_week": tw, "h": h, "y_true": ytrue, "y_pred": yhat, "y_last": float(Xi.y_last.iloc[0]), "n_train": len(tr)}
            fi = getattr(model, "fit_info", None)
            if fi: row.update({f"fit_{k}": v for k, v in fi.items()})
            # khoảng dự báo: phân phối mô hình nếu có, ngoài ra conformal từ sai số ngoài mẫu đã biết tại t
            if getattr(model, "has_dist", False):
                Q = model.predict_quantiles(Xi[need], meta_te, QS).iloc[0]
                row.update({"lo95": Q[0.025], "lo80": Q[0.1], "hi80": Q[0.9], "hi95": Q[0.975], "interval_method": "model_dist"})
            avail = [r for d, r in resid_log if d <= t]
            ci = conf.intervals(yhat, np.array(avail))
            row.update({f"conf_{k2}": v for k2, v in ci.items()})
            if not getattr(model, "has_dist", False):
                row.update({"lo95": ci["lo95"], "lo80": ci["lo80"], "hi80": ci["hi80"], "hi95": ci["hi95"], "interval_method": "conformal_log"})
            rows.append(row)
            if not np.isnan(ytrue) and not np.isnan(yhat):
                resid_log.append((tw, np.log1p(ytrue) - np.log1p(yhat)))
        df = pd.DataFrame(rows)
        df["model"] = model_name; df["exp"] = exp; df["config"] = config; df["target"] = target; df["weather_src"] = src
        log.info("%s | %s | %s | h=%d | n=%d | %.1fs", exp, model_name, config, h, len(df), time.time() - t0)
        if save:
            df.to_csv(RES / "forecasts" / f"{exp}__{model_name}__h{h}.csv", index=False)
            if sel is not None:
                (RES / "metrics" / f"lagsel__{exp}__{model_name}__h{h}.json").write_text(json.dumps(sel, ensure_ascii=False, indent=1), encoding="utf-8")
        out[h] = df
    return out


def run_recursive(master: pd.DataFrame, model_factory, model_name: str, exp: str, config: str, target: str,
                  origins: pd.DatetimeIndex, horizons=HORIZONS, save: bool = True) -> dict[int, pd.DataFrame]:
    """Recursive: mô hình 1 bước (config A/B – chỉ số ca + mùa vụ) được dùng lặp lại, dự báo thế chỗ số ca thật."""
    set_seed()
    sup1 = build_supervised(master, target, 1, include_weather=False)
    cols = feature_columns(sup1, config); H = max(horizons)
    rows = []
    for t in origins:
        tr = sup1[(sup1.target_week <= t) & sup1.y.notna()].dropna(subset=cols)
        if len(tr) < 30:
            continue
        model = model_factory(cols).fit(tr[cols], tr.y, {})
        # chuỗi lịch sử đến t rồi nối dự báo
        hist = master.loc[master.week_start <= t, ["week_start", target]].copy()
        series = hist[target].astype(float).tolist(); weeks = hist.week_start.tolist()
        preds = {}
        for step in range(1, H + 1):
            tmp = pd.DataFrame({"week_start": weeks, target: series})
            s = build_supervised(tmp, target, 1, include_weather=False).iloc[[-1]]
            yhat = float(model.predict(s[cols], {})[0])
            preds[step] = yhat; series.append(yhat); weeks.append(weeks[-1] + pd.Timedelta(weeks=1))
        for h in horizons:
            tw = t + pd.Timedelta(weeks=h)
            yt = master.loc[master.week_start == tw, target]
            rows.append({"issue_week": t, "target_week": tw, "h": h, "y_true": float(yt.iloc[0]) if len(yt) else np.nan, "y_pred": preds[h],
                         "y_last": series[len(hist) - 1], "n_train": len(tr), "model": model_name, "exp": exp, "config": config, "target": target})
    df = pd.DataFrame(rows); out = {}
    for h in horizons:
        d = df[df.h == h].reset_index(drop=True); out[h] = d
        if save: d.to_csv(RES / "forecasts" / f"{exp}__{model_name}__h{h}.csv", index=False)
        log.info("%s | %s recursive | h=%d | n=%d", exp, model_name, h, len(d))
    return out


def run_multioutput_rf(master, exp, config, target, origins, horizons=HORIZONS, params=None, save=True):
    set_seed()
    sups = {h: build_supervised(master, target, h, include_weather=False) for h in range(1, 9)}
    cols = feature_columns(sups[1], config)
    rows = []
    for t in origins:
        Y = pd.concat([sups[h].set_index("issue_week").y.rename(f"y{h}") for h in range(1, 9)], axis=1)
        X = sups[1].set_index("issue_week")[cols]
        trm = (Y.index + pd.Timedelta(weeks=8) <= t)  # mọi nhãn 1..8 đã quan sát
        tr_idx = Y.index[trm]
        trX = X.loc[tr_idx].dropna(); trY = Y.loc[trX.index]
        if len(trX) < 30 or t not in X.index or X.loc[[t]].isna().any(axis=1).iloc[0]:
            continue
        m = MultiOutputRF(cols, params).fit(trX, trY, {})
        p = m.predict(X.loc[[t]], {})[0]
        for h in horizons:
            tw = t + pd.Timedelta(weeks=h); yt = master.loc[master.week_start == tw, target]
            rows.append({"issue_week": t, "target_week": tw, "h": h, "y_true": float(yt.iloc[0]) if len(yt) else np.nan, "y_pred": float(p[h - 1]),
                         "y_last": float(X.loc[t, "cases_lag_1"]), "n_train": len(trX), "model": "rf_multioutput", "exp": exp, "config": config, "target": target})
    df = pd.DataFrame(rows); out = {}
    for h in horizons:
        d = df[df.h == h].reset_index(drop=True); out[h] = d
        if save: d.to_csv(RES / "forecasts" / f"{exp}__rf_multioutput__h{h}.csv", index=False)
    log.info("%s | rf_multioutput | n=%d", exp, len(df))
    return out


def run_sarimax(master, exp, target, origins, horizons=HORIZONS, order=(1, 0, 1), K=2, exog_spec=None, src="pw", save=True):
    """SARIMA-Fourier (exog_spec=None) hoặc SARIMAX với khí tượng trễ ≥ 8 tuần (hợp lệ cho mọi h ≤ 8).
    exog_spec: list các (cột nguồn, lag) ví dụ [("pw_rain_sum", 8), ("pw_tmean", 8)]."""
    set_seed()
    name = "sarimax_wx" if exog_spec else "sarima_fourier"
    rows = []
    for t in origins:
        hist = master[master.week_start <= t]
        y = hist[target].astype(float).reset_index(drop=True)
        ex_h = ex_f = None
        if exog_spec:
            full = master.set_index("week_start")
            cols = {}
            for c, L in exog_spec:
                cols[f"{c}_L{L}"] = full[c].shift(L)
            E = pd.DataFrame(cols)
            ex_h = E.loc[hist.week_start].reset_index(drop=True)
            fut_weeks = [t + pd.Timedelta(weeks=k) for k in range(1, max(horizons) + 1)]
            ex_f = E.reindex(fut_weeks).reset_index(drop=True)
            if ex_h.isna().any().any():
                first_ok = ex_h.dropna().index.min(); ex_h = ex_h.loc[first_ok:].reset_index(drop=True); y = y.loc[first_ok:].reset_index(drop=True)
            if ex_f.isna().any().any():
                continue  # lag < h không hợp lệ -> bỏ (không xảy ra nếu L ≥ max(h))
        try:
            m = SarimaxFourier(order=order, K=K, exog_cols=[c for c, _ in (exog_spec or [])]).fit_series(y, ex_h)
            point, Q = m.forecast(max(horizons), ex_f)
        except Exception as e:  # noqa: BLE001
            log.warning("SARIMAX lỗi tại %s: %s", t.date(), e); continue
        for h in horizons:
            tw = t + pd.Timedelta(weeks=h); yt = master.loc[master.week_start == tw, target]
            rows.append({"issue_week": t, "target_week": tw, "h": h, "y_true": float(yt.iloc[0]) if len(yt) else np.nan, "y_pred": float(point[h - 1]),
                         "lo95": Q.loc[h - 1, 0.025], "lo80": Q.loc[h - 1, 0.1], "hi80": Q.loc[h - 1, 0.9], "hi95": Q.loc[h - 1, 0.975],
                         "interval_method": "model_dist", "y_last": float(y.iloc[-1]), "n_train": len(y), "model": name, "exp": exp, "config": "SARIMA", "target": target})
    df = pd.DataFrame(rows); out = {}
    for h in horizons:
        d = df[df.h == h].reset_index(drop=True); out[h] = d
        if save: d.to_csv(RES / "forecasts" / f"{exp}__{name}__h{h}.csv", index=False)
    log.info("%s | %s | n=%d", exp, name, len(df))
    return out


# ------------------------------------------------------------------ factories
def factory_baseline(kind):
    return {"naive": lambda cols: Naive(), "ma2": lambda cols: MovingAverage(2), "ma4": lambda cols: MovingAverage(4), "ma8": lambda cols: MovingAverage(8),
            "seasonal_naive": lambda cols: SeasonalNaive(), "seasonal_mean": lambda cols: SeasonalMean()}[kind]


def factory_glm(family="nb", l2=1e-4):
    return lambda cols: CountGLM(family=family, cols=cols, l2=l2)


def factory_tree(kind, params=None):
    return lambda cols: TreeModel(kind=kind, params=params, cols=cols)


def origins_for(master: pd.DataFrame, start: str, end: str) -> pd.DatetimeIndex:
    """Mốc phát = tuần hoàn chỉnh t với t trong [start, end]."""
    w = master.loc[master.week_complete & master.week_start.between(pd.Timestamp(start), pd.Timestamp(end)), "week_start"]
    return pd.DatetimeIndex(w)

"""Đánh giá dự báo: MAE, RMSE, WAPE, MASE, bias, deviance NB/Poisson, coverage khoảng dự báo,
cảnh báo (ngưỡng từ tập huấn luyện), Diebold–Mariano với HAC cho so sánh hai mô hình.
Chỉ đánh giá các tuần đích đã quan sát (y_true không NaN) và nằm trong khoảng đánh giá."""
from __future__ import annotations
import glob
import numpy as np, pandas as pd
from scipy import stats
from common import RES, CFG


def load_forecasts(exp: str | None = None, pattern: str | None = None) -> pd.DataFrame:
    pat = pattern or (f"{exp}__*.csv" if exp else "*.csv")
    fs = [f for f in sorted(glob.glob(str(RES / "forecasts" / pat))) if "__h" in f.replace("\\", "/").split("/")[-1]]  # chỉ file backtest
    df = pd.concat([pd.read_csv(f, parse_dates=["issue_week", "target_week"]) for f in fs], ignore_index=True)
    return df


def _mase_scale(master: pd.DataFrame, target: str, h: int, train_end: pd.Timestamp) -> float:
    y = master.loc[master.week_start <= train_end, target].astype(float).values
    return float(np.mean(np.abs(y[h:] - y[:-h])))  # MAE của naive h-bước trong mẫu huấn luyện


def nb_deviance(y, mu, alpha):
    np.seterr(divide="ignore", invalid="ignore")
    y = np.asarray(y, float); mu = np.clip(np.asarray(mu, float), 1e-9, None)
    if alpha <= 1e-9:
        return 2 * np.sum(np.where(y > 0, y * np.log(y / mu), 0) - (y - mu))
    a = alpha
    t1 = np.where(y > 0, y * np.log(y / mu), 0.0)
    t2 = (y + 1 / a) * np.log((1 + a * y) / (1 + a * mu))
    return 2 * np.sum(t1 - t2)


def metrics(df: pd.DataFrame, master: pd.DataFrame | None = None, target: str = "weekly_cases_raw", train_end: str | None = None) -> dict:
    d = df.dropna(subset=["y_true", "y_pred"])
    if d.empty:
        return {"n": 0}
    e = d.y_true - d.y_pred
    out = {"n": int(len(d)), "MAE": float(e.abs().mean()), "RMSE": float(np.sqrt((e ** 2).mean())), "bias": float((d.y_pred - d.y_true).mean()),
           "WAPE": float(e.abs().sum() / d.y_true.sum()) if d.y_true.sum() > 0 else np.nan,
           "MedAE": float(e.abs().median()), "MAE_log": float((np.log1p(d.y_true) - np.log1p(d.y_pred)).abs().mean()),
           "poisson_dev": float(nb_deviance(d.y_true, d.y_pred, 0.0))}
    if master is not None and train_end is not None:
        h = int(d.h.iloc[0]); sc = _mase_scale(master, target, h, pd.Timestamp(train_end)); out["MASE"] = out["MAE"] / sc if sc > 0 else np.nan
    for lv in (80, 95):
        lo, hi = f"lo{lv}", f"hi{lv}"
        if lo in d and d[lo].notna().any():
            ok = d[lo].notna() & d[hi].notna()
            out[f"cov{lv}"] = float(((d.y_true >= d[lo]) & (d.y_true <= d[hi]))[ok].mean()); out[f"width{lv}"] = float((d[hi] - d[lo])[ok].mean()); out[f"n_int{lv}"] = int(ok.sum())
    # sai số tại các tuần cao (≥ phân vị 90 của y_true trong tập đánh giá) và tuần đỉnh
    q90 = d.y_true.quantile(0.9); hi = d[d.y_true >= q90]
    out["MAE_high_weeks"] = float((hi.y_true - hi.y_pred).abs().mean()) if len(hi) else np.nan
    out["bias_high_weeks"] = float((hi.y_pred - hi.y_true).mean()) if len(hi) else np.nan
    pk = d.loc[d.y_true.idxmax()]; out["peak_true"] = float(pk.y_true); out["peak_pred_at_peak"] = float(pk.y_pred)
    # xu hướng: dấu của (y_{t+h} - y_t)
    tr_true = np.sign(d.y_true - d.y_last); tr_pred = np.sign(d.y_pred - d.y_last)
    nz = tr_true != 0
    out["trend_acc"] = float((tr_true == tr_pred)[nz].mean()) if nz.any() else np.nan
    return out


def metrics_by_year(df: pd.DataFrame) -> pd.DataFrame:
    d = df.dropna(subset=["y_true", "y_pred"]).copy(); d["year"] = d.target_week.dt.year
    return d.groupby(["model", "h", "year"]).apply(lambda g: pd.Series({"n": len(g), "MAE": (g.y_true - g.y_pred).abs().mean(), "bias": (g.y_pred - g.y_true).mean()})).reset_index()


def alert_metrics(df: pd.DataFrame, master: pd.DataFrame, target: str, train_end: str, quantile: float = 0.9) -> dict:
    """Ngưỡng cảnh báo = phân vị `quantile` của số ca tuần trong tập huấn luyện (≤ train_end), KHÔNG dùng tập test.
    Cảnh báo dự báo nếu y_pred ≥ ngưỡng; sự kiện thật nếu y_true ≥ ngưỡng."""
    thr = float(master.loc[master.week_start <= pd.Timestamp(train_end), target].quantile(quantile))
    d = df.dropna(subset=["y_true", "y_pred"])
    a = d.y_pred >= thr; t = d.y_true >= thr
    tp = int((a & t).sum()); fp = int((a & ~t).sum()); fn = int((~a & t).sum()); tn = int((~a & ~t).sum())
    sens = tp / (tp + fn) if tp + fn else np.nan; prec = tp / (tp + fp) if tp + fp else np.nan
    f1 = 2 * sens * prec / (sens + prec) if (sens and prec and not np.isnan(sens) and not np.isnan(prec) and sens + prec > 0) else np.nan
    # độ sớm: tuần đầu tiên cảnh báo đúng so với tuần đầu tiên sự kiện thật trong mỗi "đợt" (chuỗi liên tục y_true ≥ thr)
    d = d.sort_values("target_week"); ev = t.values; al = a.values; tw = d.target_week.values
    leads = []; i = 0
    while i < len(ev):
        if ev[i] and (i == 0 or not ev[i - 1]):
            j = i
            while j < len(ev) and ev[j]: j += 1
            first_alert = next((k for k in range(max(0, i - 8), j) if al[k]), None)
            leads.append(int((tw[i] - tw[first_alert]) / np.timedelta64(7, "D")) if first_alert is not None else None)
            i = j
        else:
            i += 1
    return {"threshold": thr, "quantile": quantile, "tp": tp, "fp": fp, "fn": fn, "tn": tn, "sensitivity": sens, "precision": prec, "f1": f1,
            "n_episodes": len(leads), "episodes_detected": sum(1 for l in leads if l is not None), "lead_weeks_per_episode": leads}


def diebold_mariano(e1: np.ndarray, e2: np.ndarray, h: int, loss: str = "abs") -> dict:
    """DM test (Diebold & Mariano 1995) với phương sai HAC Newey–West, bandwidth h-1 (chồng lấn h bước).
    H0: hai mô hình có kỳ vọng tổn thất bằng nhau. Trả về thống kê và p-value hai phía (Harvey et al. 1997 hiệu chỉnh mẫu nhỏ)."""
    e1 = np.asarray(e1, float); e2 = np.asarray(e2, float)
    d = (np.abs(e1) - np.abs(e2)) if loss == "abs" else (e1 ** 2 - e2 ** 2)
    d = d[~np.isnan(d)]; n = len(d)
    if n < 10:
        return {"dm": np.nan, "p": np.nan, "n": n, "mean_d": float(np.mean(d)) if n else np.nan}
    dbar = d.mean(); dc = d - dbar
    L = max(h - 1, 0); s = np.sum(dc ** 2) / n
    for k in range(1, L + 1):
        w = 1 - k / (L + 1); s += 2 * w * np.sum(dc[k:] * dc[:-k]) / n
    var = max(s, 1e-12) / n
    dm = dbar / np.sqrt(var)
    corr = np.sqrt((n + 1 - 2 * (L + 1) + (L + 1) * L / n) / n)  # Harvey–Leybourne–Newbold
    dm_c = dm * corr
    p = 2 * (1 - stats.t.cdf(abs(dm_c), df=n - 1))
    return {"dm": float(dm_c), "p": float(p), "n": n, "mean_d": float(dbar)}


def eval_window(df: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    return df[df.target_week.between(pd.Timestamp(start), pd.Timestamp(end)) & df.y_true.notna()]


def summary_table(fc: pd.DataFrame, master: pd.DataFrame, target: str, windows: dict[str, tuple[str, str]], train_end: str) -> pd.DataFrame:
    rows = []
    for wname, (s, e) in windows.items():
        for (model, config, h), g in fc.groupby(["model", "config", "h"]):
            d = eval_window(g, s, e)
            if d.empty: continue
            mm = metrics(d, master, target, train_end); mm.update({"window": wname, "model": model, "config": config, "h": h}); rows.append(mm)
    return pd.DataFrame(rows)

"""Xây dựng đặc trưng tại tuần phát dự báo t (chỉ dùng thông tin ≤ t) và nhãn Y_{t+h}.

Quy ước: `cases_lag_1` = số ca tuần t (tuần hoàn chỉnh gần nhất trước tuần đích đầu tiên),
`cases_lag_k` = số ca tuần t-k+1. Khí tượng `wx_<grp>_<var>_L<k>` = giá trị tuần t-k.
Mùa vụ dùng tuần đích t+h (biết trước, xác định).
"""
from __future__ import annotations
import warnings
import numpy as np, pandas as pd
from common import CFG
warnings.simplefilter("ignore", pd.errors.PerformanceWarning)

P = 52.18  # số tuần trung bình một năm (365.25/7)
WX_VARS = {  # tên chuẩn -> (nhóm ablation, hậu tố cột nguồn)
    "tmean": ("temp", "tmean"), "tmax": ("temp", "tmax_mean"), "tmin": ("temp", "tmin_mean"), "dtr": ("temp", "dtr"),
    "rh": ("rh", "rh"), "rain": ("rain", "rain_sum"), "rain_days": ("rain", "rain_days"), "heavy_rain_days": ("rain", "heavy_rain_days"),
}
LAGS = list(CFG["forecast"]["weather_lags_candidates"])


def fourier(week_pos: pd.Series, K: int, tag: str) -> pd.DataFrame:
    out = {}
    for k in range(1, K + 1):
        out[f"season_sin{k}_{tag}"] = np.sin(2 * np.pi * k * week_pos / P)
        out[f"season_cos{k}_{tag}"] = np.cos(2 * np.pi * k * week_pos / P)
    return pd.DataFrame(out, index=week_pos.index)


def case_features(y: pd.Series, n_lags: int = 12) -> pd.DataFrame:
    f = pd.DataFrame(index=y.index)
    for k in range(1, n_lags + 1):
        f[f"cases_lag_{k}"] = y.shift(k - 1)
    for w in (2, 4, 8):
        f[f"cases_ma{w}"] = y.rolling(w).mean(); f[f"cases_sum{w}"] = y.rolling(w).sum()
    for w in (4, 8):
        f[f"cases_sd{w}"] = y.rolling(w).std()
    f["cases_diff1"] = y - y.shift(1)
    f["cases_ma4_diff4"] = f.cases_ma4 - f.cases_ma4.shift(4)
    f["cases_logratio1"] = np.log1p(y) - np.log1p(y.shift(1))          # an toàn khi y = 0
    f["cases_logratio_ma4"] = np.log1p(f.cases_ma4) - np.log1p(f.cases_ma4.shift(4))
    f["cases_log_lag_1"] = np.log1p(y); f["cases_log_lag_2"] = np.log1p(y.shift(1))
    f["cases_log_ma4"] = np.log1p(f.cases_ma4); f["cases_log_ma8"] = np.log1p(f.cases_ma8)
    return f


def weather_features(df: pd.DataFrame, src: str, lags=LAGS, include_anom: bool = False) -> pd.DataFrame:
    """include_anom=False mặc định: biến bất thường cần ≥1 năm lịch sử nên làm mất mẫu huấn luyện đầu kỳ,
    khiến so sánh ablation A/B với C–F không cùng tập mẫu. Bật lại khi làm phân tích độ nhạy."""
    f = pd.DataFrame(index=df.index)
    iw = df.week_start.dt.isocalendar().week.values
    idx = np.arange(len(df))
    for var, (grp, suf) in WX_VARS.items():
        col = f"{src}_{suf}"
        if col not in df:
            continue
        s = df[col]
        for L in lags:
            f[f"wx_{grp}_{var}_L{L}"] = s.shift(L)
        if var in ("tmean", "rh"):
            for w in (4, 8):
                f[f"wx_{grp}_{var}_m{w}w"] = s.rolling(w).mean()
                f[f"wx_{grp}_{var}_m{w}w_L4"] = s.rolling(w).mean().shift(4)
        if var == "rain":
            for w in (2, 4, 8):
                f[f"wx_rain_rain_s{w}w"] = s.rolling(w).sum()
                f[f"wx_rain_rain_s{w}w_L4"] = s.rolling(w).sum().shift(4)
                f[f"wx_rain_rain_s{w}w_L8"] = s.rolling(w).sum().shift(8)
        # bất thường so với khí hậu cùng tuần ISO của các năm TRƯỚC (expanding, không rò rỉ tương lai)
        if include_anom and var in ("tmean", "rain", "rh"):
            clim = np.full(len(df), np.nan)
            vals = s.values
            for i in range(len(df)):
                mask = (iw == iw[i]) & (idx < i - 26)
                if mask.any():
                    clim[i] = np.nanmean(vals[mask])
            f[f"wx_{grp}_{var}_anom"] = s.values - clim
    return f


def oracle_weather_features(df: pd.DataFrame, src: str, h: int) -> pd.DataFrame:
    """CHỈ cho thí nghiệm oracle-weather: khí tượng thực đo của tuần đích và 2–4 tuần trước tuần đích."""
    f = pd.DataFrame(index=df.index)
    for var, (grp, suf) in WX_VARS.items():
        col = f"{src}_{suf}"
        if col not in df or var in ("tmax", "tmin"):
            continue
        for L in (0, 2, 4):
            f[f"orc_{grp}_{var}_T{L}"] = df[col].shift(L - h)  # shift âm = tương lai so với t
    return f


def build_supervised(master: pd.DataFrame, target: str, h: int, src: str = "pw", include_weather: bool = True,
                     oracle: bool = False) -> pd.DataFrame:
    """Một dòng = một tuần phát dự báo t. Cột: features, y (= Y_{t+h}), target_week, issue_week."""
    df = master.reset_index(drop=True)
    y = df[target].astype(float)
    pos = pd.Series(np.arange(len(df), dtype=float), index=df.index)
    tgt_pos = pos + h
    feats = [case_features(y, CFG["forecast"]["case_lags"]), fourier(tgt_pos, 3, "tgt")]
    tgt_week = df.week_start + pd.Timedelta(weeks=h)
    feats.append(pd.DataFrame({"season_woy_tgt": tgt_week.dt.isocalendar().week.astype(int).values,
                               "season_month_tgt": tgt_week.dt.month.values}, index=df.index))
    if include_weather:
        feats.append(weather_features(df, src))
    if oracle:
        feats.append(oracle_weather_features(df, src, h))
    out = pd.concat(feats, axis=1)
    out["issue_week"] = df.week_start; out["target_week"] = tgt_week
    out["y"] = y.shift(-h); out["y_last"] = y; out["h"] = h
    return out


def _wx_cols(df: pd.DataFrame, groups: set[str], selected_lags: dict | None, all_lags: bool) -> list[str]:
    cols = []
    for c in df.columns:
        if not c.startswith("wx_"):
            continue
        _, grp, rest = c.split("_", 2)
        if grp not in groups:
            continue
        if "_L" in rest and rest.rsplit("_L", 1)[-1].isdigit():
            var = rest.rsplit("_L", 1)[0]
            L = int(rest.rsplit("_L", 1)[-1])
            if "_s" in var or "_m" in var:      # rolling đã dịch (s4w_L4...) -> luôn giữ
                cols.append(c)
            elif all_lags or selected_lags is None or L in selected_lags.get(var, []):
                cols.append(c)
        else:
            cols.append(c)
    return cols


def feature_columns(df: pd.DataFrame, config: str, K: int = 2, selected_lags: dict | None = None) -> list[str]:
    """Chọn cột theo cấu hình ablation.
    A: chỉ lag số ca; B: A + Fourier; C: B + nhiệt độ; D: B + mưa; E: B + độ ẩm; F: B + toàn bộ khí tượng đã chọn lag;
    F_all: B + toàn bộ lag ứng viên; O: F + oracle (khí tượng tương lai thực đo). GLM/GLM_WX: tập gọn cho hồi quy đếm."""
    cases = [c for c in df.columns if c.startswith("cases_")]
    season = [f"season_{t}{k}_tgt" for k in range(1, K + 1) for t in ("sin", "cos")]
    wx = lambda g, a=False: _wx_cols(df, g, selected_lags, a)  # noqa: E731
    if config == "A": return cases
    if config == "B": return cases + season
    if config == "C": return cases + season + wx({"temp"})
    if config == "D": return cases + season + wx({"rain"})
    if config == "E": return cases + season + wx({"rh"})
    if config == "F": return cases + season + wx({"temp", "rain", "rh"})
    if config == "F_all": return cases + season + wx({"temp", "rain", "rh"}, True)
    if config == "O": return cases + season + wx({"temp", "rain", "rh"}) + [c for c in df.columns if c.startswith("orc_")]
    if config == "GLM": return ["cases_log_lag_1", "cases_log_lag_2", "cases_log_ma4", "cases_log_ma8", "cases_logratio_ma4"] + season
    if config == "GLM_WX":
        # GLM gọn: mỗi biến khí tượng chính (tmean, rain, rh) chỉ lấy lag tốt nhất đã chọn trên tập huấn luyện
        base = feature_columns(df, "GLM", K)
        extra = []
        for v in ("tmean", "rain", "rh"):
            Ls = (selected_lags or {}).get(v, [])
            if Ls:
                c = f"wx_{WX_VARS[v][0]}_{v}_L{Ls[0]}"
                if c in df.columns:
                    extra.append(c)
        return base + extra
    raise ValueError(config)


def select_weather_lags(sup: pd.DataFrame, train_end: pd.Timestamp, top: int = 2) -> dict:
    """Chọn lag khí tượng trên TẬP HUẤN LUYỆN: với mỗi biến, `top` lag có |Spearman| lớn nhất với log1p(Y_{t+h})."""
    tr = sup[sup.target_week <= train_end].dropna(subset=["y"])
    ly = np.log1p(tr.y)
    res: dict = {}
    for var in WX_VARS:
        cands = []
        for c in tr.columns:
            if c.startswith("wx_") and f"_{var}_L" in c and c.rsplit("_L", 1)[-1].isdigit() and "_s" not in c.split(f"_{var}")[1][:3] and "_m" not in c.split(f"_{var}")[1][:3]:
                r = tr[c].corr(ly, method="spearman")
                if not np.isnan(r):
                    cands.append((int(c.rsplit("_L", 1)[-1]), float(r)))
        cands.sort(key=lambda x: -abs(x[1]))
        res[var] = sorted(L for L, _ in cands[:top])
        res[f"{var}_rho"] = {str(L): round(r, 3) for L, r in sorted(cands)}
    return res

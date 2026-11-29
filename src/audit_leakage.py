"""Kiểm toán rò rỉ và as-of bằng thực nghiệm (không chỉ đọc mã).

Kiểm tra 1 – Cắt tương lai (truncation test): với mốc t, dự báo từ master đầy đủ phải TRÙNG KHỚP dự báo từ master đã cắt
            mọi dòng sau t (và khí tượng sau t bị xóa). Nếu khác -> có thông tin tương lai lọt vào đặc trưng/huấn luyện.
Kiểm tra 2 – Nhiễu tương lai: thay số ca và khí tượng sau t bằng giá trị ngẫu nhiên; đặc trưng tại t phải không đổi.
Kiểm tra 3 – File dự báo: target_week == issue_week + h; n_train không vượt số mẫu có nhãn ≤ t; không có y_true cho tuần chưa quan sát.
Kiểm tra 4 – Chọn lag khí tượng chỉ dùng nhãn ≤ 2022-12-31.
Chạy: python src/audit_leakage.py  -> results/metrics/leakage_audit.json
"""
from __future__ import annotations
import glob, json
import numpy as np, pandas as pd
from common import CFG, RES, load_master, get_logger, set_seed
from features import build_supervised, feature_columns, select_weather_lags
from backtesting import run_direct, factory_baseline, factory_glm, factory_tree

log = get_logger("audit_leakage")
TARGET = CFG["cases"]["target_default"]
WX_COLS_PREFIX = ("pw_", "e5_", "e5l_", "ch_", "chp_")


def truncate(master: pd.DataFrame, t: pd.Timestamp) -> pd.DataFrame:
    m = master[master.week_start <= t].copy()
    return m.reset_index(drop=True)


def perturb_future(master: pd.DataFrame, t: pd.Timestamp, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed); m = master.copy(); fut = m.week_start > t
    m.loc[fut, TARGET] = rng.integers(0, 200, fut.sum())
    for c in m.columns:
        if c.startswith(WX_COLS_PREFIX) and m[c].dtype.kind == "f":
            m.loc[fut, c] = rng.normal(size=fut.sum()) * 100
    return m


def main():
    set_seed(); master = load_master(); out: dict = {}
    origins = pd.DatetimeIndex(["2023-06-05", "2024-10-07", "2025-07-14", "2025-08-18"])
    # --- Kiểm tra 2: đặc trưng tại t bất biến với tương lai
    diffs = {}
    for h in (1, 4, 8):
        full = build_supervised(master, TARGET, h, src="pw")
        pert = build_supervised(perturb_future(master, origins[2]), TARGET, h, src="pw")
        cols = [c for c in feature_columns(full, "F_all") if c in full.columns]
        a = full[full.issue_week <= origins[2]][cols].to_numpy(float); b = pert[pert.issue_week <= origins[2]][cols].to_numpy(float)
        diffs[h] = float(np.nanmax(np.abs(a - b)))
    out["test2_feature_invariance_max_abs_diff"] = diffs
    # --- Kiểm tra 1: truncation test cho naive, NB, LightGBM B, LightGBM F, RF F (tham số mặc định)
    trunc = {}
    models = {"naive": (factory_baseline("naive"), "A"), "negbin": (factory_glm("nb"), "GLM"), "lgbm_B": (factory_tree("lgbm"), "B"),
              "lgbm_F": (factory_tree("lgbm"), "F"), "rf_F": (factory_tree("rf"), "F")}
    for name, (fac, cfg) in models.items():
        for h in (1, 4, 8):
            full = run_direct(master, fac, name, "audit", cfg, TARGET, origins, horizons=[h], save=False)[h].set_index("issue_week")
            rows = []
            for t in origins:
                tr = run_direct(truncate(master, t), fac, name, "audit", cfg, TARGET, pd.DatetimeIndex([t]), horizons=[h], save=False)[h]
                if tr.empty or t not in full.index:
                    rows.append({"t": str(t.date()), "status": "no_forecast"}); continue
                d = abs(float(tr.y_pred.iloc[0]) - float(full.loc[t, "y_pred"]))
                rows.append({"t": str(t.date()), "pred_full": round(float(full.loc[t, "y_pred"]), 4), "pred_truncated": round(float(tr.y_pred.iloc[0]), 4), "abs_diff": round(d, 6)})
            trunc[f"{name}_h{h}"] = rows
            log.info("truncation %s h=%d max diff = %.2e", name, h, max(r.get("abs_diff", 0) for r in rows))
    out["test1_truncation"] = trunc
    out["test1_max_abs_diff_overall"] = max(r.get("abs_diff", 0) for v in trunc.values() for r in v)
    # --- Kiểm tra 3: tính nhất quán file dự báo
    bad = []
    for f in sorted(glob.glob(str(RES / "forecasts" / "*__h*.csv"))):
        d = pd.read_csv(f, parse_dates=["issue_week", "target_week"])
        if d.empty: continue
        h = int(d.h.iloc[0])
        if not ((d.target_week - d.issue_week) == pd.Timedelta(weeks=h)).all(): bad.append((f, "target_week != issue_week + h"))
        if "n_train" in d:
            sup = build_supervised(master, TARGET, h, include_weather=False)
            maxn = d.issue_week.map(lambda t: int(((sup.target_week <= t) & sup.y.notna()).sum()))
            if (d.n_train > maxn).any(): bad.append((f, "n_train vượt số nhãn đã quan sát"))
        obs_max = master.loc[master.week_complete, "week_start"].max()
        if d.loc[d.target_week > obs_max, "y_true"].notna().any(): bad.append((f, "y_true cho tuần chưa quan sát"))
    out["test3_forecast_files_checked"] = len(glob.glob(str(RES / "forecasts" / "*__h*.csv"))); out["test3_violations"] = bad
    # --- Kiểm tra 4: chọn lag
    sup = build_supervised(master, TARGET, 4, src="pw")
    s_full = select_weather_lags(sup, pd.Timestamp("2022-12-31"))
    s_pert = select_weather_lags(build_supervised(perturb_future(master, pd.Timestamp("2022-12-31")), TARGET, 4, src="pw"), pd.Timestamp("2022-12-31"))
    out["test4_lag_selection_invariant_to_post2022"] = all(s_full[k] == s_pert[k] for k in s_full if not k.endswith("_rho"))
    (RES / "metrics" / "leakage_audit.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "test1_truncation"}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Mô phỏng độ trễ báo cáo theo KỊCH BẢN (không phải kiểm định vận hành thực – không có ngày báo cáo thật).

Tại mốc phát t, số ca "biết được" của tuần t−k được giả định bằng Y_{t−k} × c_k, với hồ sơ hoàn thiện c = (c_0, c_1, c_2, ...)
(c_0 cho tuần t vừa kết thúc). Đặc trưng được tính từ chuỗi đã khấu trừ; nhãn huấn luyện Y_{s+h} được giữ nguyên
(giả định các tuần cũ đã hoàn thiện khi huấn luyện). Khí tượng lag 0 cũng được bỏ trong kịch bản "wx_lag1" (POWER trễ 3 ngày
-> nếu phát dự báo sáng thứ Hai thì tuần t chưa có đủ 7 ngày).

Kịch bản (giả định, cần thay bằng phân phối trễ thực khi có ngày báo cáo):
  S0 none          : c = (1, 1, 1)            – như backtest hiện tại (giới hạn trên)
  S1 mild          : c = (0.85, 0.97, 1.0)    – trung vị khởi bệnh→nhập viện 2–3 ngày, P90 4–6 ngày (DATA_AUDIT) + nhập liệu ≤ 1 tuần
  S2 moderate      : c = (0.6, 0.9, 1.0)
  S3 severe        : c = (0.3, 0.7, 0.9)
Chạy: python src/asof_delay_simulation.py -> results/metrics/asof_delay_simulation.csv
"""
from __future__ import annotations
import numpy as np, pandas as pd
from common import CFG, RES, load_master, get_logger, set_seed
from features import build_supervised, feature_columns, select_weather_lags
from models import CountGLM, TreeModel, Naive
from backtesting import origins_for, QS
from evaluate import eval_window, metrics

log = get_logger("asof")
TARGET = CFG["cases"]["target_default"]
SCEN = {"S0_none": (1.0, 1.0, 1.0), "S1_mild": (0.85, 0.97, 1.0), "S2_moderate": (0.6, 0.9, 1.0), "S3_severe": (0.3, 0.7, 0.9)}
WIN = {"dev": ("2023-01-01", "2024-12-31"), "test": ("2025-01-01", "2025-12-31")}


def run(master, model_name, cfg, horizons, origins, scen, wx_lag1=False):
    sup_full = {h: build_supervised(master, TARGET, h, include_weather=cfg not in ("A", "B", "GLM")) for h in horizons}
    sel = {h: (select_weather_lags(sup_full[h], pd.Timestamp("2022-12-31")) if cfg not in ("A", "B", "GLM") else None) for h in horizons}
    rows = []
    for t in origins:
        # chuỗi "as-of": khấu trừ các tuần gần t
        m2 = master.copy(); idx = m2.index[m2.week_start <= t]
        for k, c in enumerate(scen):
            i = idx[-1 - k]; m2.loc[i, TARGET] = np.floor(master.loc[i, TARGET] * c)
        for h in horizons:
            sup = sup_full[h]; cols = [c for c in feature_columns(sup, cfg, selected_lags=sel[h]) if c in sup.columns]
            if wx_lag1: cols = [c for c in cols if not c.endswith("_L0")]
            tr = sup[(sup.target_week <= t) & sup.y.notna()].dropna(subset=cols)   # nhãn & đặc trưng huấn luyện: lịch sử đã hoàn thiện
            sup_asof = build_supervised(m2, TARGET, h, include_weather=cfg not in ("A", "B", "GLM"))
            Xi = sup_asof[sup_asof.issue_week == t]
            if Xi[cols].isna().any(axis=1).iloc[0]: continue
            if model_name == "naive": yhat = float(Xi.y_last.iloc[0])
            elif model_name == "negbin": yhat = float(CountGLM("nb", cols).fit(tr[cols], tr.y, {}).predict(Xi[cols], {})[0])
            else:
                kind, pidx = model_name.split("_p"); import json
                grid = json.loads((RES / "metrics" / "tune_grid.json").read_text()); params = grid[kind.split("_")[0]][int(pidx)]
                yhat = float(TreeModel(kind.split("_")[0], params, cols).fit(tr[cols], tr.y, {}).predict(Xi[cols], {})[0])
            yt = master.loc[master.week_start == t + pd.Timedelta(weeks=h), TARGET]
            rows.append({"issue_week": t, "target_week": t + pd.Timedelta(weeks=h), "h": h, "y_true": float(yt.iloc[0]) if len(yt) else np.nan,
                         "y_pred": yhat, "y_last": float(master.loc[master.week_start == t, TARGET].iloc[0])})
    return pd.DataFrame(rows)


def main():
    set_seed(); m = load_master(); org = origins_for(m, "2023-01-02", "2026-06-01")
    out = []
    for model_name, cfg in (("naive", "A"), ("negbin", "GLM"), ("rf_F_p3", "F"), ("lgbm_B_p0", "B")):
        for sname, scen in SCEN.items():
            for wx1 in ((False, True) if cfg == "F" else (False,)):
                d = run(m, model_name, cfg, [1, 2, 4, 8], org, scen, wx1)
                for h in (1, 2, 4, 8):
                    for w, (a, b) in WIN.items():
                        mm = metrics(eval_window(d[d.h == h], a, b))
                        out.append({"model": model_name, "scenario": sname + ("_wxlag1" if wx1 else ""), "h": h, "window": w, "MAE": mm["MAE"], "bias": mm["bias"], "n": mm["n"]})
                log.info("%s %s wx1=%s xong", model_name, sname, wx1)
    d = pd.DataFrame(out); d.to_csv(RES / "metrics" / "asof_delay_simulation.csv", index=False)
    print(d.pivot_table(index=["model", "scenario"], columns=["window", "h"], values="MAE").round(2).to_string())


if __name__ == "__main__":
    main()

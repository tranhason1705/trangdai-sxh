"""Điều phối toàn bộ thí nghiệm rolling-origin. Mỗi stage có thể chạy riêng (song song nhiều tiến trình).

python src/run_experiments.py --stage baselines|glm|sarima|ablation|tune|strategies|oracle|sensitivity|all

Mốc phát dự báo: mọi tuần hoàn chỉnh từ 2023-01-02 đến 2026-06-01 (tuần đích trải 2023 → 06/2026).
  dev  : tuần đích 2023–2024 (chọn mô hình / siêu tham số)
  test : tuần đích 2025 (giữ riêng, không dùng để chọn)
  extra: tuần đích 2026 đến 07/06/2026 (hệ thống TT54, đánh giá bổ sung)
"""
from __future__ import annotations
import argparse, itertools, json
import pandas as pd
from common import CFG, RES, HORIZONS, get_logger, load_master
from backtesting import (run_direct, run_recursive, run_multioutput_rf, run_sarimax, factory_baseline, factory_glm, factory_tree, origins_for)

log = get_logger("experiments")
TARGET = CFG["cases"]["target_default"]
ORIGIN_START, ORIGIN_END = "2023-01-02", "2026-06-01"

GRID = {
    "lgbm": [dict(n_estimators=n, learning_rate=lr, num_leaves=nl, max_depth=md, min_child_samples=mc, reg_lambda=rl)
             for n, lr, nl, md, mc, rl in [(300, 0.03, 7, 3, 10, 5.0), (200, 0.05, 4, 2, 15, 10.0), (500, 0.02, 7, 3, 20, 5.0),
                                           (300, 0.03, 15, 4, 10, 1.0), (150, 0.05, 4, 2, 30, 20.0), (400, 0.03, 7, 3, 5, 0.0)]],
    "xgb": [dict(n_estimators=n, learning_rate=lr, max_depth=md, min_child_weight=mc, reg_lambda=rl, subsample=ss)
            for n, lr, md, mc, rl, ss in [(300, 0.03, 3, 5, 5.0, 0.8), (200, 0.05, 2, 10, 10.0, 0.8), (500, 0.02, 3, 10, 5.0, 0.7),
                                         (300, 0.03, 4, 5, 1.0, 0.8), (150, 0.05, 2, 20, 20.0, 0.9), (400, 0.03, 3, 3, 0.0, 0.8)]],
    "rf": [dict(n_estimators=200, max_depth=md, min_samples_leaf=ml, max_features=mf)
           for md, ml, mf in [(6, 5, 0.5), (4, 10, 0.33), (10, 3, 0.5), (None, 5, 0.33)]],
}


def main(stage: str) -> None:
    m = load_master(); org = origins_for(m, ORIGIN_START, ORIGIN_END)
    log.info("stage=%s | origins=%d (%s → %s)", stage, len(org), org[0].date(), org[-1].date())
    if stage in ("baselines", "all"):
        for b in ("naive", "ma2", "ma4", "ma8", "seasonal_naive", "seasonal_mean"):
            run_direct(m, factory_baseline(b), b, "main", "A", TARGET, org)
    if stage in ("glm", "all"):
        run_direct(m, factory_glm("poisson"), "poisson", "main", "GLM", TARGET, org)
        run_direct(m, factory_glm("nb"), "negbin", "main", "GLM", TARGET, org)
        run_direct(m, factory_glm("nb"), "negbin_wx", "main", "GLM_WX", TARGET, org)
    if stage in ("sarima", "all"):
        run_sarimax(m, "main", TARGET, org, order=(1, 0, 1), K=2)
        run_sarimax(m, "main", TARGET, org, order=(1, 0, 1), K=2, exog_spec=[("pw_rain_sum", 8), ("pw_tmean", 8), ("pw_rh", 8)])
    if stage in ("ablation", "all"):  # tham số mặc định, 7 cấu hình × 3 mô hình cây
        for kind in ("lgbm", "xgb", "rf"):
            for cfg in ("A", "B", "C", "D", "E", "F", "F_all"):
                run_direct(m, factory_tree(kind), f"{kind}_{cfg}", "ablation", cfg, TARGET, org)
    if stage in ("tune", "all"):  # lưới nhỏ cho cấu hình B và F; chọn trên dev (2023–2024) ở bước evaluate
        for kind, grid in GRID.items():
            for i, params in enumerate(grid):
                for cfg in ("B", "F"):
                    run_direct(m, factory_tree(kind, params), f"{kind}_{cfg}_p{i}", "tune", cfg, TARGET, org)
        (RES / "metrics" / "tune_grid.json").write_text(json.dumps(GRID, indent=1), encoding="utf-8")
    if stage in ("strategies", "all"):
        run_recursive(m, factory_tree("lgbm"), "lgbm_B_recursive", "strategy", "B", TARGET, org)
        run_multioutput_rf(m, "strategy", "B", TARGET, org)
    if stage in ("oracle", "all"):
        run_direct(m, factory_tree("lgbm"), "lgbm_O_oracle", "oracle", "O", TARGET, org, oracle=True)
        run_direct(m, factory_tree("xgb"), "xgb_O_oracle", "oracle", "O", TARGET, org, oracle=True)
    if stage in ("sensitivity", "all"):
        T2 = "weekly_cases_deduplicated"
        for name, kw in {
            "dedup_lgbm_B": dict(f=factory_tree("lgbm"), cfg="B", target=T2), "dedup_lgbm_F": dict(f=factory_tree("lgbm"), cfg="F", target=T2),
            "dedup_negbin": dict(f=factory_glm("nb"), cfg="GLM", target=T2), "dedup_naive": dict(f=factory_baseline("naive"), cfg="A", target=T2),
            "nocovid_lgbm_B": dict(f=factory_tree("lgbm"), cfg="B", exclude_covid=True), "nocovid_lgbm_F": dict(f=factory_tree("lgbm"), cfg="F", exclude_covid=True),
            "nocovid_negbin": dict(f=factory_glm("nb"), cfg="GLM", exclude_covid=True),
            "no2022_lgbm_B": dict(f=factory_tree("lgbm"), cfg="B", exclude_years=(2022,)), "no2022_lgbm_F": dict(f=factory_tree("lgbm"), cfg="F", exclude_years=(2022,)),
            "win3y_lgbm_B": dict(f=factory_tree("lgbm"), cfg="B", window_years=3), "win3y_lgbm_F": dict(f=factory_tree("lgbm"), cfg="F", window_years=3),
            "src_era5_lgbm_F": dict(f=factory_tree("lgbm"), cfg="F", src="e5"), "src_chirps_lgbm_D": dict(f=factory_tree("lgbm"), cfg="D", src="chp"),
            "src_era5_negbin_wx": dict(f=factory_glm("nb"), cfg="GLM_WX", src="e5"),
            "lagsel_top1_lgbm_F": dict(f=factory_tree("lgbm"), cfg="F", lag_top=1),
        }.items():
            f = kw.pop("f"); cfg = kw.pop("cfg"); tgt = kw.pop("target", TARGET); lag_top = kw.pop("lag_top", None)
            if lag_top is not None:
                import features as F; orig = F.select_weather_lags
                F.select_weather_lags = lambda sup, end, top=lag_top: orig(sup, end, top)
                import backtesting as B; B.select_weather_lags = F.select_weather_lags
            run_direct(m, f, name, "sensitivity", cfg, tgt, org, **kw)
            if lag_top is not None:
                F.select_weather_lags = orig; B.select_weather_lags = orig
    log.info("stage %s xong", stage)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--stage", default="all"); a = ap.parse_args(); main(a.stage)

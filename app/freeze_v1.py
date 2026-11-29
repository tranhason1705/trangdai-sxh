"""Đóng băng cấu hình mô hình V1 vào models/v1/ (config.json + sai số conformal RF F theo horizon).
Mọi thay đổi mô hình sau này phải tạo thư mục phiên bản mới (models/v2/...) và ghi lý do vào CHANGELOG trong config.
Chạy: python -m app.freeze_v1"""
from __future__ import annotations
import hashlib, json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]; RES = ROOT / "results"; V1 = ROOT / "models" / "v1"


def main():
    V1.mkdir(parents=True, exist_ok=True)
    tuned = json.loads((RES / "metrics" / "tuned_selection_dev.json").read_text()); grid = json.loads((RES / "metrics" / "tune_grid.json").read_text())
    rf_name = f"rf_F_p{tuned['rf_F']['pidx']}"; rf_params = grid["rf"][tuned["rf_F"]["pidx"]]
    status = json.loads((RES / "metrics" / "horizon_validation_status.json").read_text())
    resid_files = {}
    for h in range(1, 9):
        bt = pd.read_csv(RES / "forecasts" / f"tune__{rf_name}__h{h}.csv", parse_dates=["issue_week", "target_week"])
        bt = bt[bt.y_true.notna()].copy(); bt["resid_log"] = np.log1p(bt.y_true) - np.log1p(bt.y_pred)
        out = V1 / f"residuals_rf_F_h{h}.csv"; bt[["issue_week", "target_week", "y_true", "y_pred", "resid_log"]].to_csv(out, index=False)
        resid_files[str(h)] = {"file": out.name, "n": int(len(bt)), "sha256": hashlib.sha256(out.read_bytes()).hexdigest()[:16]}
    cfg = {"model_version": "v1.0.0-2026-11-23", "frozen_at": datetime.now(timezone.utc).isoformat(), "name": "Ensemble Negative Binomial + Random Forest F (trung bình điểm; KDB = hợp hai khoảng)",
           "status": "thử nghiệm – ứng viên hậu nghiệm, cần kiểm định tiến cứu (FINAL_MODEL_SELECTION.md)",
           "target": "weekly_cases_raw", "seed": 20260613, "min_train_rows": 60, "lag_select_end": "2022-12-31",
           "nb": {"features_config": "GLM", "family": "nb2", "estimator": "Poisson-IRLS init -> Newton MLE với kiểm tra hội tụ (models.CountGLM)"},
           "rf_params": rf_params, "rf_backtest_name": rf_name, "rf_features_config": "F (B + khí tượng POWER, 2 lag/biến chọn trên ≤ 2022)",
           "fallback": "negbin (khi khí tượng POWER thiếu bất kỳ tuần nào trong 21 tuần đến t)",
           "conformal_window": 104, "conformal_min_n": 20, "rf_residual_files": resid_files,
           "horizon_validation": status,
           "validation_rule": "validated = MAE ensemble < naive trên dev 2023–24 VÀ test 2025, và coverage 80% test trong [0,70; 0,95]; đây là kiểm định HỒI CỨU trên dữ liệu đã hoàn thiện",
           "medium_term_note": "h ≥ 5: chỉ theo dõi xu hướng mùa; không dự báo được biên độ đỉnh dịch",
           "weather_source": "NASA POWER daily (MERRA-2), tọa độ trọng tâm phường", "changelog": [{"version": "v1.0.0-2026-11-23", "reason": "Đóng băng sau kiểm toán (INDEPENDENT_MODEL_AUDIT) và kiểm định 8 horizon (HORIZON_1_TO_8_VALIDATION)"}]}
    (V1 / "config.json").write_text(json.dumps(cfg, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in cfg.items() if k not in ("rf_residual_files",)}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

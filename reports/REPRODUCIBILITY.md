# REPRODUCIBILITY.md — Tái lập thí nghiệm

## Môi trường đã dùng (logs/environment.txt)

Python 3.14.2, Windows 11 (10.0.26300), 20 nhân CPU. Thư viện (requirements.txt): pandas 3.0.5, numpy 2.5.2, scikit-learn 1.9.0, statsmodels 0.15.0, xgboost 3.4.1, lightgbm 4.7.0, scipy 1.18.1, matplotlib 3.11.1, plotly 7.1.0, PyYAML 6.0.3, requests 2.34.2, openpyxl 3.1.5, pytest 9.1.1. Seed = 20260613 (`configs/config.yaml`), đặt cho numpy/random và truyền vào RF/XGBoost/LightGBM. LightGBM/XGBoost dùng n_jobs = 4; kết quả có thể lệch ở chữ số thập phân thứ 3 giữa các máy do thứ tự tính song song.

## Dữ liệu và ngày truy xuất

| Dữ liệu | File | Nguồn | Truy xuất |
|---|---|---|---|
| Ca bệnh | data/raw/TrangDai_SXH_2020-2026.xlsx | CDC/trạm y tế (workbook tổng hợp 22/11/2026, ẩn danh) | cung cấp bởi người dùng |
| Giám sát côn trùng | data/external/GiamSatConTrung_TrangDai_2026.xlsx | cung cấp bởi người dùng | – |
| Ranh giới | data/external/osm_boundaries_trangdai.geojson | OSM relation 8392665 qua Nominatim | 2026-11-22 |
| NASA POWER | data/weather/nasa_power_daily.csv (+meta) | POWER Daily API v2.10.5 | 2026-11-22 16:33 UTC |
| ERA5 / ERA5-Land | data/weather/openmeteo_era5_daily.csv, openmeteo_era5_land_daily.csv (+meta) | Open-Meteo archive API | 2026-11-22 |
| CHIRPS v2.0 | data/weather/chirps_climateserv_point_daily.csv, chirps_climateserv_polygon_daily.csv (+meta) | ClimateSERV API | 2026-11-22 |
| Bản tải tại trọng tâm phường cũ | data/weather/old_centroid_wikipedia/ | như trên | 2026-11-22 16:18 UTC |

Các API trên có thể cập nhật/hiệu chỉnh lại dữ liệu quá khứ (POWER thay đổi phiên bản MERRA-2, CHIRPS prelim → final). Để tái lập **chính xác**, dùng các file CSV đã lưu (không chạy `--force`).

## Trình tự lệnh

```bash
cd trangdai_dengue_forecasting
set PYTHONIOENCODING=utf-8            # Windows
python src/audit_cases.py              # -> data/processed/weekly_cases.csv, audit_summary.json
python src/download_weather.py         # dùng cache nếu có file
python src/download_chirps.py --geometry point
python src/download_chirps.py --geometry polygon
python src/aggregate_weekly.py         # -> weekly_weather.csv, weekly_master.csv, weather_quality.json
python -m pytest tests -q              # 10 tests (gồm hồi quy hội tụ NB)
python src/plots.py                    # hình 01–04
python src/run_experiments.py --stage baselines
python src/run_experiments.py --stage glm
python src/run_experiments.py --stage sarima
python src/run_experiments.py --stage ablation      # 84 lượt rolling-origin
python src/run_experiments.py --stage tune          # 128 lượt
python src/run_experiments.py --stage strategies
python src/run_experiments.py --stage oracle
python src/run_experiments.py --stage sensitivity
python src/make_results.py             # bảng results/metrics/*.csv|.md, model_choice_by_horizon.json, hình 05–11
python src/ensemble.py                 # ensemble NB + RF F từ file dự báo đã lưu
python src/final_evaluation.py         # KTC bootstrap, DM vs naive, chọn theo dev -> final_*.csv/json
python src/audit_leakage.py            # kiểm tra rò rỉ thực nghiệm -> leakage_audit.json
python src/audit_stability.py --part all   # hội tụ GLM/SARIMA, seed, tái lập, overfit -> stability_*.csv
python src/asof_delay_simulation.py    # kịch bản trễ báo cáo -> asof_delay_simulation.csv
python src/forecast.py --issue-date 2026-06-13 --all-8
python src/build_dashboard.py --issue-date 2026-06-13
```

Thời gian: tải dữ liệu ~3 phút; mỗi lượt rolling-origin (179 mốc × 1 horizon) 0,1 s (baseline) – 10 s (LightGBM) – 25 s (XGBoost) – 40 s (RF); toàn bộ `--stage all` ≈ 60–90 phút tuần tự, ≈ 35 phút khi chạy 5 stage song song.

## Nhật ký chạy
`logs/stage_*.out` (các stage gốc), `logs/stage_glm_rerun.out`, `logs/stage_glm_sens_rerun.out` (chạy lại sau sửa NB), `logs/audit_leakage.out`, `logs/stability_*.out`, `logs/asof_delay.out`, `logs/make_results_v2.out`.

## Những gì không tái lập được tự động

- Số ca sau 13/06/2026 (không có nguồn).
- ERA5-Land tải trực tiếp từ CDS (không có tài khoản; mã mẫu trong WEATHER_DATA_REPORT.md Phụ lục A).
- Dự báo thời tiết phát hành lịch sử (không có kho lưu trữ).

## Cấu trúc kết quả

- `results/forecasts/<exp>__<model>__h<h>.csv`: mọi dự báo tại mọi mốc, kể cả tuần đích chưa quan sát (y_true = NaN).
- `results/forecasts/ALL_forecasts_long.csv.gz`: gộp.
- `results/metrics/summary_all_windows.csv`: mọi chỉ tiêu × mô hình × horizon × cửa sổ.
- `results/metrics/table_MAE_<window>.csv|.md`, `ablation_MAE_pivot`, `ablation_DM_vs_B`, `oracle_weather_experiment`, `strategies_direct_vs_recursive`, `alert_metrics_P90`, `sensitivity_all`, `metrics_by_year_selected`, `tuned_selection_dev.json`, `model_choice_by_horizon.json`, `lagsel__*.json`.
- `models/<model>_h<h>_<issue_week>.pkl|.json`: mô hình vận hành cuối cùng + metadata (ngày huấn luyện, giới hạn dữ liệu, đặc trưng).

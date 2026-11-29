# trangdai_dengue_forecasting

Phần mềm thử nghiệm hỗ trợ giám sát, **dự báo và mô phỏng vận hành** cảnh báo sốt xuất huyết Dengue theo tuần (h = 1–8) cho phường Trảng Dài (mới), tỉnh Đồng Nai. Mô hình V1 = ensemble Negative Binomial + Random Forest (đóng băng trong `models/v1/`), dự phòng NB khi thiếu khí tượng.

> Kho mã này **không chứa dữ liệu ca bệnh thật**. Ứng dụng chạy ngay trên **CSDL demo với dữ liệu giả lập** (`data/demo/`, sinh ngẫu nhiên bằng `app/demo_data.py`). Mọi số liệu dự báo/mô phỏng trên bản demo KHÔNG phải kết quả nghiên cứu; kết quả nghiên cứu (dữ liệu thật, tổng hợp tuần) nằm trong `reports/` và gói bàn giao riêng.

## Chạy nhanh (Windows, 3 bước)

```
install_windows.bat      # cài Python packages (một lần, cần Internet)
run_app.bat              # khởi động; tự dùng CSDL demo nếu không có workbook thật
→ mở http://localhost:8601   đăng nhập admin / DemoAdmin#2026 (tài khoản demo, xem data/demo/DEMO_CREDENTIALS.md)
```

Linux/macOS: `pip install -r requirements.txt && CDC_SXH_DB=data/demo/cdc_sxh_demo.sqlite streamlit run app/ui.py --server.port 8601`.

Kiểm thử: `python -m pytest tests -q` (33 test; test cần dữ liệu thật tự bỏ qua).

## Các màn hình

| Màn hình | Nội dung |
|---|---|
| 📊 Tổng quan & dự báo | KPI tuần, biểu đồ 8 tuần với KDB 80/95 %, mức nguy cơ, phát dự báo, xuất Excel/PDF |
| 📥 Nhập liệu & dữ liệu | tải file ca bệnh/tuần, kiểm tra lỗi, phiên bản dữ liệu bất biến, cập nhật khí tượng NASA POWER |
| 📈 Đánh giá mô hình | tự đối chiếu dự báo đã phát với thực tế (MAE, bias, bao phủ), lịch sử lượt phát, backtest nghiên cứu |
| 🧪 **Mô phỏng vận hành** | *mới* – quay về mốc t0, phát dự báo tuần-qua-tuần đến t1 với kịch bản trễ báo cáo S0–S3, **phát lại từng tuần** (◀ ▶), so sánh kịch bản. CSDL demo đã có sẵn 2 mô phỏng (S0 và S2, 29/06–28/09/2025, 14 lượt). Dòng lệnh: `python -m app.cli simulate --t0 2025-06-29 --t1 2025-09-28 --scenario S2_moderate` |
| 🛠 Quản trị | người dùng/vai trò, ngưỡng cảnh báo, sao lưu, nhật ký |

Hướng dẫn: `reports/CDC_V1_DEPLOYMENT_GUIDE.md` (cài đặt), `reports/CDC_V1_USER_GUIDE.md` (sử dụng, mục 4b = mô phỏng). Kết luận GO/NO-GO theo mức sử dụng: `reports/GO_NO_GO_DECISION.md` – phần mềm ở mức **thử nghiệm, chưa dùng ra quyết định**.

## Trang demo tĩnh (GitHub Pages)

Thư mục `docs/` là một trang web tĩnh tự chứa (HTML + Plotly, không cần máy chủ) hiển thị kết quả đã tính sẵn từ CSDL demo: tổng quan dự báo, **mô phỏng vận hành phát lại từng tuần** (◀ ▶, tự chạy), so sánh kịch bản, kết quả nghiên cứu thật và GO/NO-GO. Mở trực tiếp `docs/index.html` cũng chạy được (không cần Internet).

Bật link công khai: GitHub → *Settings* → *Pages* → *Build and deployment* → Source **Deploy from a branch**, Branch **main**, Folder **/docs** → Save. Sau 1–2 phút link có dạng `https://<tài-khoản>.github.io/<tên-repo>/`.

Sinh lại trang sau khi CSDL demo thay đổi: `python tools/export_static_demo.py` (ghi `docs/data.js`).

## Cấu trúc

```
configs/config.yaml          tọa độ, nguồn khí tượng, horizon, cửa sổ kiểm định, seed
data/raw/                    workbook ca bệnh gốc (không bị ghi đè)
data/external/               ranh giới OSM (GeoJSON), file giám sát côn trùng 2026
data/weather/                khí tượng ngày đã tải + *_meta.json (nguồn, URL, ngày truy xuất)
data/processed/              weekly_cases.csv, weekly_weather.csv, weekly_master.csv, audit_summary.json, weather_quality.json
src/audit_cases.py           Giai đoạn 1 – kiểm tra ca bệnh, chuỗi tuần ISO
src/download_weather.py      NASA POWER + Open-Meteo (ERA5, ERA5-Land), cache + retry
src/download_chirps.py       CHIRPS v2.0 qua ClimateSERV (điểm / đa giác)
src/aggregate_weekly.py      gộp tuần ISO, đối chiếu chéo nguồn, ghép master
src/features.py              đặc trưng (số ca, Fourier, khí tượng trễ), chọn lag trên tập huấn luyện
src/models.py                baseline, Poisson/NB GLM, SARIMA(X)-Fourier, RF/XGBoost/LightGBM, conformal
src/backtesting.py           rolling-origin expanding window, direct / recursive / multi-output
src/run_experiments.py       các stage thí nghiệm (baselines, glm, sarima, ablation, tune, strategies, oracle, sensitivity)
src/evaluate.py              MAE/RMSE/WAPE/MASE/bias/coverage, DM test (HAC), cảnh báo
src/make_results.py          bảng kết quả, chọn mô hình theo dev, hình 05–11
src/plots.py                 hình 01–04 và hàm vẽ
src/forecast.py              forecast_dengue(issue_date, horizons) – dự báo vận hành + lưu mô hình
src/build_dashboard.py       dashboard HTML tĩnh (Plotly)
src/ensemble.py              ensemble NB + RF F từ dự báo đã lưu
src/final_evaluation.py      KTC bootstrap mức cải thiện, DM test, chọn theo dev
src/audit_leakage.py         kiểm toán rò rỉ thực nghiệm (cắt/nhiễu tương lai)
src/audit_stability.py       hội tụ GLM/SARIMA, seed, tái lập, overfit
src/asof_delay_simulation.py mô phỏng kịch bản trễ báo cáo
configs/deployment.yaml      cấu hình mô hình V1 theo horizon
tests/test_pipeline.py       unit tests tuần ISO / lag / horizon / chống rò rỉ
tests/test_app.py            kiểm thử phần mềm (dữ liệu, mô hình, hệ thống)
tests/test_simulation.py     kiểm thử mô phỏng vận hành hồi cứu / kịch bản trễ
app/                         phần mềm V1: db, auth, data_import, weather_service, forecast_service, alerts, evaluation, simulation, reports_export, cli, ui
models/v1/                   cấu hình mô hình V1 đóng băng + sai số conformal
tools/screenshot_ui.py       chụp giao diện (Playwright)
tools/export_static_demo.py  xuất CSDL demo -> docs/data.js cho trang demo tĩnh
docs/                        trang demo tĩnh GitHub Pages (index.html, data.js, plotly.min.js)
results/screenshots/, results/samples/   minh chứng giao diện và file xuất
results/{metrics,forecasts,figures}/, results/dashboard.html
reports/                     DATA_AUDIT, WEATHER_DATA_REPORT, EXPERIMENT_PROTOCOL, FORECASTING_RESULTS (có đính chính), MODEL_RECOMMENDATION (có đính chính), SCIENTIFIC_REPORT (có đính chính), REPRODUCIBILITY, RESEARCH_REPORT, DATA_DICTIONARY,
                             INDEPENDENT_MODEL_AUDIT, LEAKAGE_AND_ASOF_AUDIT, MODEL_STABILITY_REPORT, FINAL_BACKTEST_RESULTS, FINAL_MODEL_SELECTION, CDC_SOFTWARE_V1_SPEC, GO_NO_GO_DECISION
```

## Chạy lại từ đầu

```bash
pip install -r requirements.txt
python src/audit_cases.py
python src/download_weather.py --source all        # cần Internet; có cache
python src/download_chirps.py --geometry point && python src/download_chirps.py --geometry polygon
python src/aggregate_weekly.py
python -m pytest tests -q
python src/plots.py
python src/run_experiments.py --stage all          # ~1 giờ trên 20 nhân; có thể chạy từng stage song song
python src/make_results.py
python src/forecast.py --issue-date 2026-06-13 --all-8
python src/build_dashboard.py --issue-date 2026-06-13
```

Đặt `PYTHONIOENCODING=utf-8` trên Windows để in tiếng Việt. Chi tiết: `reports/REPRODUCIBILITY.md`.

## Những gì KHÔNG có trong kho git

`data/raw/` (workbook ca bệnh), `data/processed/` (chuỗi tuần thật), `data/app/` (CSDL vận hành), `handover/`, `results/forecasts|screenshots|samples` – xem `.gitignore`. Khi có workbook thật đặt vào `data/raw/`, `run_app.bat` tự chuyển sang CSDL vận hành `data/app/`.

## Dữ liệu nhạy cảm

Workbook đã ẩn danh (không họ tên/ngày sinh/SĐT). Không có trường nào của ca bệnh được gửi ra API bên ngoài; các API khí tượng chỉ nhận tọa độ và khoảng ngày.

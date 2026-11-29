# SOFTWARE_IMPLEMENTATION_REPORT.md — Báo cáo triển khai phần mềm V1 (2026-11-23)

## 1. Phạm vi và kiến trúc

Phần mềm hỗ trợ giám sát và dự báo SXHD cấp phường, thử nghiệm tại Trảng Dài. Kiến trúc: lõi nghiệp vụ Python thuần trong `app/` (không phụ thuộc giao diện) + giao diện Streamlit (`app/ui.py`) + SQLite. **Lý do chọn Streamlit:** ứng dụng nội bộ 1–3 người dùng, chạy trên một máy Windows, đội kỹ thuật Python; mọi logic (nhập liệu, dự báo, cảnh báo, đánh giá, xuất báo cáo) nằm ở module riêng và có CLI tương đương, nên có thể thay giao diện bằng web app/REST (FastAPI) hoặc chuyển PostgreSQL mà không viết lại lõi.

```
app/db.py              schema SQLite (SQL chuẩn), sao lưu/phục hồi/toàn vẹn, nhật ký
app/auth.py            PBKDF2, 3 vai trò, ma trận quyền
app/data_import.py     đọc CSV/XLSX, chuẩn hóa cột, loại PII, kiểm tra, gộp tuần ISO, phiên bản + snapshot as-of
app/weather_service.py POWER: nạp/cập nhật/trạng thái/gộp tuần (tái dùng src/aggregate_weekly.agg_source)
app/forecast_service.py ensemble NB + RF F (đóng băng models/v1), dự phòng NB, KDB, lưu bất biến
app/alerts.py          quy tắc tín hiệu cấu hình được, lịch sử, hiệu năng tín hiệu
app/evaluation.py      đối chiếu dự báo–thực tế, chỉ tiêu 13/26/52 tuần, độ chính xác theo thời gian
app/reports_export.py  Excel/PDF/PNG
app/cli.py             init / forecast / evaluate / weather-update / backup / simulate
app/ui.py              3 màn hình + Quản trị
app/freeze_v1.py       đóng băng cấu hình V1
models/v1/             config.json + residuals_rf_F_h1..8.csv
tests/test_app.py      16 kiểm thử phần mềm (+10 lõi)
tools/screenshot_ui.py chụp giao diện bằng Playwright
run_app.bat, install_windows.bat, .streamlit/config.toml
```

## 2. Kế thừa từ giai đoạn nghiên cứu (không viết lại)

`src/features.py` (đặc trưng, chọn lag), `src/models.py` (CountGLM đã sửa hội tụ, TreeModel, ConformalLog), `src/aggregate_weekly.py` (gộp tuần), `src/backtesting.py` (kiểm định h=3,5,6,7 bổ sung), kết quả `results/`. Tham số RF F và sai số conformal lấy từ `tuned_selection_dev.json` và backtest `tune__rf_F_p3__h{h}.csv` → đóng băng. Không thay đổi dữ liệu gốc, kết quả kiểm định đã báo cáo hay mô hình đã báo cáo; thay đổi mô hình chỉ qua thư mục phiên bản mới.

## 3. Mô hình V1 (đóng băng `v1.0.0-2026-11-23`)

- Thành phần: NB2 (GLM, 9 đặc trưng, Poisson-IRLS khởi tạo → Newton, kiểm tra hội tụ; dừng phát nếu không hội tụ) + RF F (200 cây, depth ∞, min_leaf 5, max_features 0,33; 68 đặc trưng gồm khí tượng POWER lag chọn trên ≤ 2022). Điểm = trung bình; KDB = hợp (NB phân vị, RF conformal sai số đóng băng ≤ t); clip ≥ 0.
- Dự phòng NB khi POWER thiếu bất kỳ tuần nào trong 21 tuần tới t; chế độ thực dùng được lưu (`mode`, `model_used`).
- Horizon 1…8 đều kiểm định rolling-origin (HORIZON_1_TO_8_VALIDATION.md): test 2025 MAE 4,42 → 8,28 (naive 5,33 → 13,94), cov80 0,87–0,92; trạng thái `validated` (hồi cứu); h ≥ 5 kèm thông báo "xu hướng mùa".
- **Không khẳng định ensemble là tốt nhất**: lựa chọn hậu nghiệm, cần kiểm định tiến cứu (FINAL_MODEL_SELECTION.md).

## 4. Đối chiếu tiêu chí hoàn thành (mục 15 của nhiệm vụ)

| # | Tiêu chí | Trạng thái | Bằng chứng |
|---|---|---|---|
| 1 | Chạy được với dữ liệu Trảng Dài | ✅ | `logs/app_init.out`, `results/screenshots/01_tong_quan.png` |
| 2 | Nhập dữ liệu và kiểm tra lỗi | ✅ | màn hình 2; 5 kiểm thử dữ liệu |
| 3 | Dự báo 1–8 tuần | ✅ | `forecast_service.run_forecast`, kiểm thử 8 horizon |
| 4 | Hiển thị dự báo và KDB đúng | ✅ | biểu đồ dải 80/95%, bảng, chi tiết tuần; kiểm thử thứ tự lo95 ≤ lo80 ≤ điểm ≤ hi80 ≤ hi95 |
| 5 | Lưu lịch sử dự báo | ✅ | `forecast_runs`/`forecasts` + cấu hình JSON, phiên bản dữ liệu, người dùng, cảnh báo, trạng thái dữ liệu |
| 6 | Cập nhật dữ liệu không ghi đè dự báo cũ | ✅ | kiểm thử `test_evaluation_when_actuals_arrive_and_old_forecasts_kept` |
| 7 | Mô hình dự phòng khi thiếu thời tiết | ✅ | `test_fallback_without_weather` |
| 8 | Cảnh báo nguy cơ mức thử nghiệm | ✅ | `app/alerts.py`, ngưỡng cấu hình, nhãn "nghiên cứu/chính thức", lịch sử |
| 9 | Xuất kết quả | ✅ | Excel/PDF/PNG/CSV, `results/samples/` |
| 10 | Kiểm thử tự động và tích hợp | ✅ | 26 pass; mô phỏng hồi cứu 14 lượt; INTEGRATION_TEST_RESULTS.md |

## 5. Chức năng chưa hoàn thành / ngoài phạm vi V1 (không có giao diện giả)

- Nowcasting hiệu chỉnh trễ báo cáo (cần dữ liệu ngày báo cáo thật); bảng đã sẵn sàng.
- Hết hạn phiên theo thời gian; HTTPS tích hợp (dùng reverse proxy). (Đã bổ sung ở vòng hoàn thiện: khóa tạm sau 5 lần sai, bắt buộc đổi mật khẩu lần đầu, vô hiệu phiên khi khóa/thu hồi, busy_timeout SQLite.)
- Nhiều địa bàn trong cùng giao diện (schema có `area_id`, giao diện V1 cố định một phường).
- Lịch chạy tự động (scheduler) — V1 vận hành thủ công hằng tuần.
- Báo cáo sáng kiến kinh nghiệm (chưa viết theo yêu cầu).

## 6. Bàn giao

Mã nguồn đầy đủ trong `trangdai_dengue_forecasting/` (có thể sao chép sang máy khác, CDC_V1_DEPLOYMENT_GUIDE.md), CSDL mẫu `data/app/cdc_sxh.sqlite` (lịch sử 2020–06/2026 + 14 lượt mô phỏng + 1 lượt hiện hành; mật khẩu admin khởi tạo do người cài đặt đặt lại), tài liệu người dùng và triển khai, báo cáo kiểm thử, ảnh giao diện thật, file xuất mẫu.

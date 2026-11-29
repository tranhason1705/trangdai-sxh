# CDC_SOFTWARE_V1_SPEC.md — Đặc tả phần mềm hỗ trợ giám sát SXHD, phiên bản V1 (phường Trảng Dài, mở rộng được)

Phiên bản đặc tả 0.1 — 2026-11-23. Đối tượng sử dụng: cán bộ dịch tễ/giám sát của CDC Đồng Nai và trạm y tế phường. Phạm vi V1: **một phường**, dự báo tổng số ca theo tuần ISO ở h = 1, 2, 4, 8 (và đường 1–8 tuần), hiển thị bất định, ghi lịch sử dự báo, tự chấm sai số. V1 là **phần mềm thử nghiệm** (xem GO_NO_GO_DECISION.md), chưa phải công cụ ra quyết định chính thức.

## 1. Chức năng chính

| # | Chức năng | Mô tả | Trạng thái mã hiện có |
|---|---|---|---|
| F1 | Nhập số ca tuần | Nhập/nhập khẩu danh sách ca (ẩn danh) hoặc số tổng theo tuần; tự tính tuần ISO từ ngày khởi bệnh | `audit_cases.py` (từ workbook) — cần bộ nhập liệu chuẩn hóa |
| F2 | Kiểm tra dữ liệu | Kiểm tra ngày hợp lệ, tuần liên tục, tuần chưa hoàn chỉnh, trùng mã ca, nghi trùng, số ca giảm so với lần nhập trước (dấu hiệu sửa dữ liệu) | một phần trong `audit_cases.py` |
| F3 | Cập nhật khí tượng | Tải NASA POWER đến ngày hiện tại (cache, retry); cờ "thiếu khí tượng" | `download_weather.py` |
| F4 | Huấn luyện/áp dụng mô hình | Huấn luyện lại hằng tuần (mặc định, < 1 phút) hoặc dùng mô hình đã lưu | `forecast.py` |
| F5 | Phát dự báo | Dự báo điểm + KDB 80/95% cho h = 1..8; nhãn mô hình, phiên bản, ngày phát, mốc dữ liệu | `forecast.py --all-8` |
| F6 | Cảnh báo | So sánh dự báo và KDB với ngưỡng cảnh báo cấu hình được; mức: Theo dõi / Cảnh báo / Khẩn | ngưỡng P90 trong dashboard; cần mức hóa |
| F7 | Lịch sử dự báo | Lưu mọi dự báo đã phát (bất biến), đối chiếu khi có số thật, tính MAE/coverage trượt 13/26/52 tuần | file CSV `operational_forecast_*.csv`; cần cơ sở dữ liệu |
| F8 | Dashboard | Chuỗi 26 tuần gần nhất, đường dự báo, dải KDB, ngưỡng, bảng 8 tuần, cảnh báo dữ liệu | `build_dashboard.py` (HTML tĩnh) |
| F9 | Xuất báo cáo | Xuất bảng dự báo tuần (CSV/Excel/PDF) kèm chú thích bất định | chưa có |
| F10 | Quản trị | Người dùng/phân quyền, nhật ký thao tác, cấu hình ngưỡng, địa bàn | chưa có |

## 2. Định dạng dữ liệu nhập

**Tệp ca bệnh (CSV/XLSX, UTF-8), mỗi dòng một ca, tối thiểu:**

| Cột | Kiểu | Bắt buộc | Ghi chú |
|---|---|---|---|
| ma_so | chuỗi | có | mã ca trong hệ thống báo cáo (duy nhất) |
| ngay_khoi_benh | YYYY-MM-DD | có | dùng để tính tuần ISO |
| ngay_bao_cao | YYYY-MM-DD | **có (mới)** | ngày ca được nhập vào hệ thống — bắt buộc để nowcast và kiểm định as-of |
| dia_ban | chuỗi | có | mã phường/xã theo danh mục hành chính hiện hành |
| phan_do | SXHD / cảnh báo / nặng | không | |
| ket_qua_xn | Dương/Âm/Không | không | |
| nghi_trung | Có/Không | không | nếu hệ thống nguồn đã đánh dấu |

Không nhập: họ tên, ngày sinh đầy đủ, địa chỉ chi tiết, số điện thoại, CCCD. Nếu nguồn có, bộ nhập phải loại bỏ trước khi lưu (chỉ giữ nhóm tuổi, giới, khu phố).

**Tệp tổng hợp tuần (tùy chọn)**: `week_start, cases, cases_dedup, source_system, is_complete` — dùng khi CDC chỉ cung cấp số tổng.

## 3. Quy trình cập nhật hằng tuần (thứ Hai)

1. 08:00 — cán bộ nhập ca mới/cập nhật ca cũ (F1). Phần mềm ghi `data_version` và số ca theo tuần "as-of" lần nhập này.
2. Kiểm tra (F2): nếu tuần vừa kết thúc có số ca giảm > 20% so với trung bình 4 tuần mà không có ghi chú → cảnh báo "có thể thiếu báo cáo".
3. Tải khí tượng (F3). Nếu lỗi mạng → chạy mô hình không khí tượng (NB, RF B) và gắn cờ.
4. Phát dự báo (F4–F5) với mốc t = tuần hoàn chỉnh gần nhất. Mỗi dự báo lưu kèm: `issue_date, data_version, model, version, t, h, target_week, point, lo80, hi80, lo95, hi95, interval_method, warnings`.
5. Hiển thị dashboard và cảnh báo (F6, F8); cán bộ có thể thêm ghi chú (ổ dịch, chiến dịch phun).
6. Khi tuần đích có số thật (sau 1–8 tuần), hệ thống tự ghép và tính sai số (F7); báo cáo chất lượng hằng tháng.
7. Mỗi quý: chạy lại toàn bộ rolling-origin (`run_experiments.py`) và so với bảng chuẩn; nếu MAE 26 tuần gần nhất xấu hơn naive → cảnh báo mô hình suy giảm.

## 4. API / hàm dự báo

```python
forecast_dengue(issue_date: str, horizons=[1,2,4,8], target="weekly_cases_raw", model_override=None, save_models=True) -> DataFrame
```
Cột trả về: issue_date, issue_week_start, h, target_week_start/end, model, config, point, lo80, hi80, lo95, hi95, interval_method, n_train, y_last_observed, data_last_updated, forecast_issued_utc, pipeline_version, warnings.

REST (đề xuất V1, FastAPI): `POST /cases/import`, `GET /cases/weekly?area=&from=&to=`, `POST /forecast/run {issue_date, area}`, `GET /forecast/latest?area=`, `GET /forecast/history?area=&from=`, `GET /evaluation/rolling?area=&weeks=26`, `GET /health`. Mọi endpoint yêu cầu xác thực; dữ liệu ca không ra khỏi máy chủ nội bộ.

## 5. Cấu trúc lưu dữ liệu (SQLite/PostgreSQL)

- `areas(area_id, name, parent, valid_from, valid_to, geojson)` — hỗ trợ sáp nhập/tách địa bàn.
- `cases(ma_so, area_id, onset_date, report_date, severity, lab, dedup_flag, data_version, imported_at)`.
- `weekly_cases_asof(area_id, week_start, data_version, cases, cases_dedup, is_complete)` — **không ghi đè**; mỗi lần nhập là một phiên bản.
- `weather_daily(area_id, date, source, var, value, retrieved_at)`.
- `forecasts(forecast_id, area_id, issue_date, data_version, t, h, target_week, model, version, point, lo80, hi80, lo95, hi95, interval_method, warnings, created_at)` — bất biến.
- `evaluations(forecast_id, y_true, abs_err, in80, in95, evaluated_at)`.
- `alerts(alert_id, area_id, issue_date, level, rule, value, threshold, acknowledged_by)`.
- `audit_log(user, action, object, at)`.

## 6. Giao diện (V1 tối giản, 3 màn hình)

1. **Tổng quan**: thẻ số ca tuần gần nhất, tổng 4 tuần, xu hướng; biểu đồ 26 tuần + 8 tuần dự báo với dải 80/95%; đường ngưỡng; nhãn ngày dữ liệu/ngày phát/mô hình/phiên bản; băng cảnh báo dữ liệu (tuần chưa hoàn chỉnh, thiếu khí tượng, hệ thống báo cáo đổi).
2. **Nhập liệu & kiểm tra**: tải tệp, bảng lỗi, so sánh với lần nhập trước, xác nhận.
3. **Chất lượng dự báo**: MAE/coverage 13/26/52 tuần theo h, biểu đồ dự báo vs thực tế, so với naive.

Nguyên tắc hiển thị bất định: luôn vẽ dải; bảng ghi "điểm (80%: a–b)"; không hiển thị số thập phân; với h = 8 ghi rõ "xu hướng mùa, không dự báo được biên độ đỉnh" (kết quả kiểm định).

## 7. Cảnh báo

- Mức Theo dõi: point h=1 hoặc h=2 ≥ ngưỡng hoặc hi80 h=4 ≥ ngưỡng.
- Mức Cảnh báo: point h=1–4 ≥ ngưỡng và xu hướng 4 tuần tăng.
- Mức Khẩn: số thực tế 2 tuần liên tiếp ≥ ngưỡng (không cần mô hình).
- Ngưỡng mặc định: quy trình của CDC (ví dụ trung bình + 2 SD của cùng kỳ 5 năm không dịch); dự phòng: P90 của tập huấn luyện. Ngưỡng cấu hình được theo địa bàn; **không** tự tối ưu trên dữ liệu kiểm định.
- Hiển thị kèm độ nhạy/precision lịch sử của mức cảnh báo đó (từ F7) để cán bộ hiểu tỷ lệ báo động giả.

## 8. Lưu lịch sử dự báo và tự đánh giá

Mỗi dự báo là bản ghi bất biến; khi dữ liệu ca được sửa (data_version mới), sai số được tính lại theo **cả** phiên bản dữ liệu tại thời điểm phát và phiên bản cuối, để tách "sai do mô hình" và "sai do báo cáo trễ". Báo cáo chất lượng tháng: MAE, bias, coverage 80/95, so với naive, theo h.

## 9. Vận hành khi thiếu khí tượng

Cấu hình mặc định V1 **không phụ thuộc khí tượng** (kết quả kiểm định: khí tượng không cải thiện có ý nghĩa). Mô hình có khí tượng (RF F, NB_wx) chỉ chạy khi dữ liệu POWER đủ đến hết tuần t; nếu thiếu, tự chuyển sang RF B/NB và ghi cờ `weather_missing=true` trong forecasts.warnings.

## 10. Bảo mật dữ liệu ca bệnh

- Lưu trữ trong mạng nội bộ CDC; mã hóa ổ đĩa; không gửi dữ liệu ca ra API ngoài (chỉ tọa độ/khoảng ngày cho API khí tượng).
- Ẩn danh ở bước nhập; mã băm người bệnh (nếu cần phát hiện trùng) sinh bằng khóa muối giữ riêng.
- Phân quyền: nhập liệu / xem dự báo / quản trị; nhật ký thao tác; sao lưu hằng ngày.
- Tuân thủ Luật Phòng, chống bệnh truyền nhiễm, Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân, TT54/2015/TT-BYT (và văn bản thay thế).

## 11. Mở rộng ra phường/xã khác

- Mọi bảng có `area_id`; pipeline chạy theo địa bàn, cấu hình tọa độ/ngưỡng theo địa bàn.
- Khi thêm địa bàn: cần ≥ 3 năm dữ liệu tuần; chạy `run_experiments.py` để có bảng chuẩn riêng trước khi bật dự báo.
- Hướng tiếp theo (không trong V1): mô hình gộp nhiều địa bàn (pooled NB/GBM) để tận dụng lan truyền không gian — kỳ vọng hữu ích hơn khí tượng.

## 12. Yêu cầu phi chức năng

Python 3.11+, chạy trên máy chủ Windows/Linux 4 nhân; thời gian phát dự báo < 2 phút; kiểm thử tự động (pytest) gồm test chống rò rỉ hiện có; phiên bản hóa mô hình và dữ liệu; tài liệu người dùng tiếng Việt.

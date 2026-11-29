# INTEGRATION_TEST_RESULTS.md — Kết quả kiểm thử phần mềm V1 (2026-11-23)

Môi trường: Windows 11, Python 3.14.2, Streamlit 1.67.0, SQLite (WAL). Tất cả kết quả dưới đây **đã chạy thật**; nhật ký: `logs/pytest_all.out`, `logs/app_init.out`, `logs/app_simulate.out`, `logs/streamlit.out`.

## 1. Kiểm thử tự động: 30/30 pass (`python -m pytest tests -q`, 30 giây)

| Nhóm | Kiểm thử (file::hàm) | Nội dung | Kết quả |
|---|---|---|---|
| Lõi mô hình (10) | `test_pipeline.py` | tuần ISO (thứ Hai, chuyển năm 2020/2021), lag, horizon, mask huấn luyện không dùng nhãn chưa quan sát, loại năm, cấm khí tượng tương lai ngoài oracle, Fourier, DM test, hồi quy hội tụ NB tại mốc lỗi cũ | ✅ 10/10 |
| Dữ liệu (5) | `test_app.py::test_validate_cases_errors_and_warnings` | file hợp lệ/không hợp lệ, thiếu mã, ngày sai (31/02), ngày sau mốc, mã trùng, ngày báo cáo trước khởi bệnh, loại cột họ tên | ✅ |
| | `::test_iso_week_year_boundary_in_aggregation` | 31/12/2020 và 01/01/2021 cùng tuần ISO 53/2020 | ✅ |
| | `::test_incomplete_week_flag_and_diff_vs_previous` | tuần chưa hoàn chỉnh; cảnh báo tuần giảm so với lần trước | ✅ |
| | `::test_validate_weekly_and_upload_formats` | tổng hợp tuần CSV/XLSX, tuần thiếu điền 0 có cảnh báo, số âm bị chặn | ✅ |
| | `::test_versions_are_immutable` | phiên bản mới không làm đổi snapshot cũ | ✅ |
| Mô hình (6) | `::test_forecast_eight_horizons_nonnegative_intervals` | đủ 8 tuần, không âm, lo95 ≤ lo80 ≤ điểm ≤ hi80 ≤ hi95, tuần đích đúng | ✅ |
| | `::test_no_future_data_used` | hai phiên bản dữ liệu cắt cùng mốc → dự báo giống hệt | ✅ |
| | `::test_reproducible_with_same_data_and_model` | hai lần phát cùng dữ liệu → điểm trùng 1e-9; hai bản ghi riêng | ✅ |
| | `::test_fallback_without_weather` | buộc dự phòng; xóa 1 ngày POWER trong 21 tuần → tự chuyển NB | ✅ |
| | `::test_unconfirmed_last_week_moves_origin_back` | không xác nhận tuần cuối → mốc lùi 1 tuần, có cảnh báo | ✅ |
| | `::test_nb_convergence_enforced` | cấu hình V1 đóng băng; mọi dự báo ghi α của NB đã hội tụ | ✅ |
| Bảo mật bổ sung (4) | `::test_first_login_requires_password_change` | bắt buộc đổi mật khẩu lần đầu; phiên cũ hết hiệu lực sau khi đổi | ✅ |
| | `::test_session_invalidated_when_account_disabled` | khóa tài khoản → phiên đang đăng nhập vô hiệu, không đăng nhập lại; thu hồi phiên | ✅ |
| | `::test_lockout_after_repeated_failures` | 5 lần sai → khóa tạm, đúng mật khẩu vẫn bị chặn; mở khóa | ✅ |
| | `::test_concurrent_sqlite_writes` | 8 luồng × 25 ghi đồng thời, WAL + busy_timeout, không lỗi/mất bản ghi | ✅ |
| Hệ thống (5) | `::test_auth_roles_and_password_hashing` | băm PBKDF2, salt, đăng nhập đúng/sai, phân quyền 3 vai trò, đổi mật khẩu, chặn mật khẩu ngắn | ✅ |
| | `::test_alerts_persist_and_threshold_config` | tín hiệu phát sinh trong mùa dịch 2025, lưu không nhân đôi, đổi ngưỡng | ✅ |
| | `::test_evaluation_when_actuals_arrive_and_old_forecasts_kept` | nạp số thực tế → tự tính sai số; số lượt/dự báo cũ không đổi | ✅ |
| | `::test_exports` | Excel (5+ sheet, 8 dòng dự báo), PDF, PNG hợp lệ | ✅ |
| | `::test_backup_restore_integrity` | sao lưu, phục hồi sang file mới, integrity_check ok, không dự báo mồ côi | ✅ |

## 2. Kiểm thử tích hợp bằng CLI (CSDL tạm)

`python -m app.cli init --admin-pw …` → tạo CSDL, địa bàn, admin, nạp 2.518 ngày POWER, nạp 3.475 ca → 337 tuần; `integrity_check = ok`.
`python -m app.cli forecast` → mốc lùi về 2026-05-25 (tuần 01/06 chưa xác nhận), chế độ `ensemble_nb_rfF`, 8 dự báo 2,05 → 7,67 ca, KDB 80% [0,46; 5,0] → [2; 21], không cảnh báo.

## 3. Mô phỏng vận hành HỒI CỨU (CSDL chính, `python -m app.cli simulate --t0 2025-06-29 --t1 2025-09-28`)

Kịch bản: mỗi tuần từ 29/06 đến 28/09/2025 (14 lượt) nạp phiên bản dữ liệu chỉ gồm ca có ngày khởi bệnh ≤ mốc, phát dự báo (tuần cuối coi như đã chốt), lưu; sau đó nạp dữ liệu đến 30/11/2025 và tự đối chiếu. **Đây là mô phỏng hồi cứu với dữ liệu đã hoàn thiện (không có trễ báo cáo thật); không phải thử nghiệm tiến cứu.** Mọi phiên bản/lượt phát gắn nhãn `[MÔ PHỎNG HỒI CỨU]`.

| h | Số dự báo đối chiếu | MAE | RMSE | Bias | MAE Naive | MAE MA2 | Cải thiện vs Naive | Bao phủ 80% / 95% |
|---|---|---|---|---|---|---|---|---|
| 1 | 15 | 4,48 | 5,43 | −0,1 | 6,00 | 6,53 | −25% | 1,00 / 1,00 |
| 2 | 14 | 5,94 | 7,25 | +1,0 | 8,57 | 10,14 | −31% | 1,00 / 1,00 |
| 3 | 14 | 5,95 | 7,28 | +1,7 | 11,14 | 12,50 | −47% | 1,00 / 1,00 |
| 4 | 14 | 5,95 | 7,47 | −0,6 | 12,50 | 14,93 | −52% | 1,00 / 1,00 |
| 5 | 14 | 5,40 | 7,06 | −1,7 | 15,14 | 16,71 | −64% | 1,00 / 1,00 |
| 6 | 14 | 7,18 | 9,41 | −3,9 | 16,43 | 18,00 | −56% | 1,00 / 1,00 |
| 7 | 14 | 6,78 | 9,36 | −4,6 | 17,64 | 19,07 | −62% | 1,00 / 1,00 |
| 8 | 14 | 6,87 | 9,78 | −4,7 | 19,36 | 20,50 | −65% | 1,00 / 1,00 |

(h=1 có 15 dự báo vì gồm cả lượt phát hiện hành 2026.) Giai đoạn mô phỏng là **đỉnh và pha giảm** của mùa dịch 2025 (29/06–28/09), nên naive/MA2 rất kém ở h ≥ 4 và mô hình hưởng lợi từ việc "biết mùa"; bao phủ 100% cho thấy KDB rộng. Kết quả này **thuận lợi hơn** backtest 2025 toàn năm (FINAL_BACKTEST_RESULTS: ensemble −17…−41%) vì không có pha khởi phát sớm và không có trễ báo cáo.

Tín hiệu cảnh báo phát sinh trong mô phỏng: 64 "theo dõi", 8 "cảnh báo nguy cơ", 8 "mức cao" (số ca thực tế 2 tuần ≥ 32) trên 14 lượt — tất cả ở chế độ thử nghiệm, chỉ ghi nhận. Độ nhạy/precision của tín hiệu h ≤ 4 so với thực tế ≥ ngưỡng: xem màn hình Đánh giá (`alert_performance`), file `results/samples/lich_su_canh_bao.csv`.

## 4. Chạy thử giao diện thật

Ứng dụng chạy tại `http://localhost:8601` (`run_app.bat`); đăng nhập admin; chụp màn hình bằng Chromium headless (`tools/screenshot_ui.py`): `results/screenshots/00_dang_nhap.png`, `01_tong_quan.png` (KPI, băng chế độ thử nghiệm, biểu đồ 26 tuần + 8 tuần dự báo với dải 80/95%, ngưỡng, bảng 8 tuần, chi tiết tuần, tín hiệu, nút xuất), `02_nhap_lieu.png`, `03_danh_gia.png`, `04_quan_tri.png`. Minh chứng xuất: `results/samples/*.xlsx|pdf|png|csv` (báo cáo tuần hiện hành 2026-06-13 và một lượt mô phỏng 2025-08-10).

## 5. Lỗi phát hiện và sửa trong quá trình kiểm thử

| Lỗi | Sửa |
|---|---|
| Bộ phân tích ngày `dayfirst=True` đọc "2026-01-05" thành 01/05/2026 | `parse_dates`: ISO/mixed trước, chỉ áp dụng dayfirst cho chuỗi có "/" (test ngày sai 31/02) |
| Dải KDB trên biểu đồ hiện chấm tròn thừa; KPI tuần ISO xuống dòng; menu "Deploy" của Streamlit | `mode="lines"`; rút gọn nhãn; `.streamlit/config.toml` toolbarMode=minimal |
| Mặc định cửa sổ đánh giá 13 tuần che các lượt mô phỏng | mặc định "Toàn bộ" |

## 6. Chưa kiểm thử / hạn chế

- Chưa kiểm thử tải đồng thời nhiều người dùng (SQLite WAL, Streamlit đơn tiến trình – đủ cho 1–3 người).
- Chưa kiểm thử cập nhật POWER thật trong môi trường CDC (đã kiểm thử trong phát triển: API phản hồi, độ trễ 3–4 ngày).
- Chưa có kiểm thử giao diện tự động (chỉ chụp màn hình); thao tác tải file qua giao diện được kiểm thử thủ công bằng cùng hàm `validate_cases` như CLI.

# SECURITY_CHECKLIST.md — Bảo mật và quản trị, phần mềm V1 (2026-11-23)

| # | Yêu cầu | Trạng thái | Cách thực hiện / bằng chứng |
|---|---|---|---|
| 1 | Đăng nhập và phân quyền | ✅ Đã làm | `app/auth.py`: 3 vai trò (nhập liệu / xem dự báo / quản trị), ma trận quyền `PERMISSIONS`; giao diện ẩn chức năng không có quyền; test `test_auth_roles_and_password_hashing` |
| 2 | Không lưu mật khẩu văn bản thuần | ✅ | PBKDF2-HMAC-SHA256, 200.000 vòng, salt 16 byte ngẫu nhiên; so sánh `hmac.compare_digest` |
| 3 | Không hard-code khóa bí mật | ✅ | Mật khẩu admin lần đầu: biến môi trường `CDC_SXH_ADMIN_PW` hoặc sinh ngẫu nhiên và ghi vào `data/app/ADMIN_FIRST_PASSWORD.txt` (yêu cầu xóa sau khi đổi); `must_change_pw=1` |
| 4 | Nhật ký thao tác | ✅ | Bảng `audit_log`: đăng nhập (thành công/thất bại), tạo user, nhập dữ liệu, phát dự báo, cảnh báo, đổi ngưỡng, sao lưu; xem ở tab Quản trị |
| 5 | Sao lưu / phục hồi | ✅ | `db.backup` (API backup SQLite, nhất quán), `db.restore` (giữ bản trước); nút trong Quản trị + CLI; test `test_backup_restore_integrity` |
| 6 | Kiểm tra toàn vẹn | ✅ | `PRAGMA integrity_check` + đếm bảng + dự báo mồ côi; checksum SHA-256 cho mỗi snapshot tuần (`data_versions.checksum`) |
| 7 | Cấu hình địa bàn và ngưỡng | ✅ | Bảng `areas`, `settings['alert_rules']` (ngưỡng, nguồn, cờ `official`); chỉ quản trị viên sửa; lịch sử cảnh báo không bị sửa khi đổi ngưỡng |
| 8 | Không hiển thị thông tin định danh | ✅ | Dashboard chỉ dùng số tổng theo tuần; bộ nhập liệu tự loại cột họ tên/ngày sinh/điện thoại/địa chỉ/CCCD (`PII_COLS`), test `test_validate_cases_errors_and_warnings` |
| 9 | Không gửi dữ liệu bệnh nhân ra ngoài | ✅ | Chỉ `weather_service.update_power` gọi Internet, tham số = tọa độ phường + khoảng ngày (`params` trong mã); không có cuộc gọi AI/API nào khác |
| 10 | Dữ liệu ca bệnh trong CSDL | ✅ Ẩn danh | Lưu mã ca, ngày khởi bệnh, ngày báo cáo, địa bàn, phân độ, XN, nghi trùng, khu vực, nhóm tuổi, giới (không tên/ngày sinh) |
| 11 | Dự báo bất biến | ✅ | `forecast_runs`/`forecasts` chỉ INSERT; UNIQUE(run_id, h); test `test_evaluation_when_actuals_arrive_and_old_forecasts_kept` |
| 12 | Snapshot as-of bất biến | ✅ | `weekly_asof` UNIQUE(data_version_id, week_start); mỗi lần nhập = phiên bản mới; test `test_versions_are_immutable` |
| 13 | Mã hóa khi lưu trữ | ⚠️ Khuyến nghị | SQLite không mã hóa; triển khai trên ổ đĩa BitLocker/mã hóa hệ điều hành; thư mục `data/app` chỉ tài khoản dịch vụ truy cập |
| 14 | Truyền tải | ⚠️ Khuyến nghị | Streamlit chạy HTTP nội bộ (localhost/LAN); nếu mở LAN, đặt sau reverse proxy HTTPS (IIS/nginx) và giới hạn IP |
| 15 | Khóa tạm sau nhiều lần sai; bắt buộc đổi mật khẩu lần đầu; vô hiệu phiên khi khóa/đổi mật khẩu/thu hồi | ✅ (vòng hoàn thiện) | `auth.verify`: 5 lần sai trong 15 phút → khóa 15 phút (`locked_until`, nhật ký `account_locked`); `must_change_password` chặn mọi màn hình đến khi đổi; `session_version` tăng khi `set_active`/`change_password`/`revoke_sessions`, giao diện kiểm tra `session_valid` mỗi tương tác; tests `test_first_login_requires_password_change`, `test_session_invalidated_when_account_disabled`, `test_lockout_after_repeated_failures` |
| 16 | Phân quyền theo địa bàn | ❌ Chưa | V1 một địa bàn; cấu trúc bảng đã có `area_id` |
| 17 | Phụ thuộc thư viện | ⚠️ | Pin phiên bản trong requirements.txt; cập nhật định kỳ |
| 19 | Truy cập đồng thời SQLite | ✅ | WAL + `busy_timeout` 10 s; mọi ghi là giao dịch ngắn; test `test_concurrent_sqlite_writes` (8 luồng × 25 ghi, không lỗi, không mất bản ghi). Giới hạn: một tiến trình Streamlit, 1–3 người dùng; nhiều hơn → PostgreSQL |
| 20 | Hết hạn phiên theo thời gian | ❌ Chưa | V1.1 (Streamlit không có idle-timeout tích hợp; cần cơ chế riêng) |
| 18 | Tuân thủ | ⚠️ Cần CDC xác nhận | Nghị định 13/2023/NĐ-CP (dữ liệu cá nhân – dữ liệu đã ẩn danh), Luật PCBTN, TT54/2015/TT-BYT; cần quy chế vận hành nội bộ và người chịu trách nhiệm dữ liệu |

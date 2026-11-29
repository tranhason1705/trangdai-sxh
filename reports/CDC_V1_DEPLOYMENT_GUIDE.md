# CDC_V1_DEPLOYMENT_GUIDE.md — Hướng dẫn cài đặt và vận hành trên Windows

## 1. Yêu cầu

- Windows 10/11, 8 GB RAM, 2 GB đĩa trống; Python 3.11–3.14 (đã kiểm thử trên 3.14.2).
- Internet chỉ cần cho (a) cài thư viện lần đầu, (b) cập nhật khí tượng NASA POWER hằng tuần. Có thể vận hành không Internet (mô hình dự phòng).

## 2. Cài đặt (một lần)

1. Cài Python từ python.org, tích "Add python.exe to PATH".
2. Giải nén gói `trangdai_dengue_forecasting` vào ổ đĩa nội bộ (ví dụ `D:\CDC_SXH\`).
3. Chạy `install_windows.bat` (cài thư viện từ `requirements.txt` và Streamlit).
4. (Tùy chọn) Đặt mật khẩu quản trị khởi tạo: `setx CDC_SXH_ADMIN_PW "MatKhauManh"` trước lần chạy đầu. Nếu không đặt, phần mềm sinh mật khẩu ngẫu nhiên vào `data\app\ADMIN_FIRST_PASSWORD.txt` — đăng nhập, đổi mật khẩu rồi **xóa file này**.

## 3. Khởi chạy

`run_app.bat` → lần đầu tự tạo CSDL `data\app\cdc_sxh.sqlite`, nạp khí tượng POWER đã có và lịch sử ca bệnh 2020–06/2026 (từ workbook nghiên cứu, ẩn danh), rồi mở ứng dụng tại `http://localhost:8601`. Mở trình duyệt (Edge/Chrome) tới địa chỉ đó.

Cho phép máy khác trong mạng nội bộ truy cập: chạy `python -m streamlit run app\ui.py --server.address 0.0.0.0 --server.port 8601` và đặt sau reverse proxy HTTPS (khuyến nghị, xem SECURITY_CHECKLIST.md).

## 4. Dòng lệnh quản trị (`python -m app.cli ...`)

| Lệnh | Tác dụng |
|---|---|
| `init [--admin-pw X] [--no-history]` | tạo CSDL, địa bàn, admin, nạp khí tượng, nạp lịch sử |
| `weather-update` | tải khí tượng mới |
| `forecast [--confirm-last-week] [--fallback] [--issue-date YYYY-MM-DD]` | phát dự báo từ dòng lệnh (cùng lõi với giao diện) |
| `evaluate` | đối chiếu dự báo với số thực tế |
| `backup` | sao lưu vào `data\app\backups\` |
| `simulate --t0 --t1 [--scenario S0_none\|S1_mild\|S2_moderate\|S3_severe] [--unconfirmed-last-week] [--note]` | mô phỏng vận hành hồi cứu tuần-qua-tuần (cùng lõi với màn hình "Mô phỏng vận hành"); kết quả lưu bảng `simulations`, mọi lượt gắn nhãn [MÔ PHỎNG HỒI CỨU] |

Phục hồi: dừng ứng dụng → `python -c "from app.db import restore; restore(r'data\app\backups\<file>.sqlite')"` → chạy lại.

Biến môi trường `CDC_SXH_DB` đổi vị trí CSDL (ví dụ ổ đĩa mã hóa).

## 5. Lịch vận hành đề xuất

- Thứ Hai hằng tuần: nhập liệu → kiểm tra → lưu phiên bản → cập nhật khí tượng → phát dự báo → xuất báo cáo tuần → sao lưu.
- Hằng tháng: Quản trị → Kiểm tra toàn vẹn; xem Đánh giá mô hình; sao lưu ra thiết bị ngoài.
- Hằng quý (cán bộ nghiên cứu): chạy lại `src/run_experiments.py` + `src/make_results.py`; nếu đổi mô hình → tạo `models/v2/` với lý do, không sửa `models/v1/`.

## 6. Đóng gói chuyển máy khác

Sao chép toàn bộ thư mục (bỏ `data/app/` nếu không muốn mang theo CSDL; bỏ `results/forecasts/` và `logs/` nếu cần nhẹ — chúng không cần cho vận hành, trừ `models/v1/` và `data/weather/nasa_power_daily.csv` (nạp khí tượng ban đầu) và `data/raw/*.xlsx` (nạp lịch sử)). Trên máy mới chạy `install_windows.bat` rồi `run_app.bat`.

## 7. Kiểm thử sau cài đặt

`python -m pytest tests -q` (30 kiểm thử: 10 lõi mô hình + 20 phần mềm) phải pass.

## 8. Sự cố thường gặp

| Hiện tượng | Xử lý |
|---|---|
| "Python was not found" | Cài Python, tích Add to PATH, mở lại cửa sổ lệnh |
| Trang trắng/không mở được | kiểm tra cổng 8601 trống; xem `logs/streamlit.out` |
| Cập nhật khí tượng lỗi | không có Internet/API tạm ngưng; phát dự báo vẫn được với mô hình dự phòng |
| "NB không hội tụ" | dữ liệu quá ít/ bất thường; kiểm tra phiên bản dữ liệu; báo cán bộ nghiên cứu |
| Dự báo chậm (> 2 phút) | máy yếu; giảm `n_estimators` không được phép trong V1 (đóng băng) → chấp nhận hoặc nâng cấp máy |

# DEMO_CREDENTIALS.md — Tài khoản DEMO (chỉ dùng cho bản review, CSDL giả lập)

CSDL demo `data/demo/cdc_sxh_demo.sqlite` đi kèm gói này chứa **dữ liệu giả lập** và các tài khoản sau. Không tài khoản/mật khẩu nào trùng với hệ thống thật.

| Tài khoản | Mật khẩu | Vai trò |
|---|---|---|
| `admin` | `DemoAdmin#2026` | Quản trị viên |
| `nhaplieu_demo` | `NhapLieu#Demo2026` | Cán bộ nhập liệu |
| `xem_demo` | `XemDuBao#Demo2026` | Cán bộ xem dự báo |

Tài khoản `admin` demo đã được tắt cờ "bắt buộc đổi mật khẩu lần đầu" để review nhanh; tài khoản do bạn tạo mới trong phần mềm sẽ bị bắt buộc đổi mật khẩu ở lần đăng nhập đầu (kiểm thử T21). Sau 5 lần sai mật khẩu, tài khoản bị khóa tạm 15 phút (T23).

Nếu tạo CSDL mới bằng `python -m app.cli init --demo`, mật khẩu admin lấy từ biến môi trường `CDC_SXH_ADMIN_PW` hoặc được sinh ngẫu nhiên vào `data/demo/ADMIN_FIRST_PASSWORD.txt`. Không dùng các mật khẩu demo này cho triển khai thật.

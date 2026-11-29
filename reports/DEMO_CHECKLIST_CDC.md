# DEMO_CHECKLIST_CDC.md — Kịch bản trình diễn phần mềm (10 phút) trước Hội đồng CDC Đồng Nai

Chuẩn bị (tối hôm trước): `run_app.bat` → mở http://localhost:8601 → đăng nhập `admin / DemoAdmin#2026` (CSDL demo, dữ liệu giả lập). Nếu máy trình chiếu khác máy phát triển: `git clone <repo>` → `install_windows.bat` (cần Internet, ~5 phút) → `run_app.bat`. Không cần Internet khi trình diễn (khí tượng đã nạp sẵn đến 11/2026).

Câu mở đầu bắt buộc: *"Mọi số liệu trên màn hình là dữ liệu giả lập để trình diễn chức năng; kết quả nghiên cứu thật nằm trong báo cáo."*

| Phút | Màn hình | Thao tác | Thông điệp |
|---|---|---|---|
| 0–1 | Đăng nhập | nhập tài khoản; chỉ dòng cảnh báo "BẢN DEMO" | phân quyền 3 vai trò, dữ liệu ẩn danh, chạy nội bộ |
| 1–3 | 📊 Tổng quan & dự báo | chỉ KPI tuần, biểu đồ 8 tuần + KDB 80/95 %, mức nguy cơ; bấm *Phát dự báo* (≈ 6 giây) | dự báo luôn kèm bất định; h ≥ 5 chỉ là xu hướng mùa |
| 3–4 | 📥 Nhập liệu & dữ liệu | mở tab tải file; chỉ bảng kiểm tra lỗi và phiên bản dữ liệu bất biến | quy trình thứ Hai hằng tuần, kiểm soát chất lượng nhập liệu |
| 4–8 | 🧪 **Mô phỏng vận hành** → tab *Phát lại từng tuần* | chọn mô phỏng #1 (S0); bấm ▶ qua các tuần 1 → 14; dừng ở tuần đỉnh dịch để chỉ hình thoi đỏ (thực tế ngoài KDB 80 %) | phần mềm "sống" qua một mùa dịch: thấy cả lúc đúng và lúc bỏ lỡ đỉnh → lý do đề xuất **chạy thử có giám sát**, không ra quyết định |
| 8–9 | 🧪 tab *So sánh kịch bản* | chỉ dòng S2 so với S0 | tuần cuối nhập thiếu 40 % ca làm sai số tăng → cần cột **ngày báo cáo** |
| 9–10 | 📈 Đánh giá mô hình | tab "Dự báo đã phát": bảng MAE/bao phủ tự tính; tab "Kiểm định lịch sử": kết quả nghiên cứu thật | phần mềm tự chấm điểm chính nó; kết quả thật: giảm MAE 17–41 % so với Naive (2025) |

Câu hỏi thường gặp và trả lời ngắn:
- *"Dùng được để điều phối phun hóa chất chưa?"* → Chưa (GO_NO_GO mức 4 = NO-GO); đề xuất shadow mode ≥ 26 tuần từ mùa 2027.
- *"Sao mô phỏng demo lại kém Naive ở h = 1?"* → Dữ liệu demo là giả lập có đỉnh dịch nhân tạo rất dốc; số liệu thật xem FINAL_BACKTEST_RESULTS.md. Mô phỏng cho thấy phần mềm **trung thực** với sai số của chính nó.
- *"Mở rộng sang phường khác?"* → Kiến trúc đa địa bàn (bảng `areas`), cần ≥ 3 năm dữ liệu tuần và tọa độ khí tượng.
- *"Dữ liệu có gửi ra ngoài không?"* → Không; chỉ tọa độ + khoảng ngày gửi tới NASA POWER để lấy khí tượng.

Nếu muốn chạy mô phỏng trực tiếp trước Hội đồng: tab *Chạy mô phỏng mới*, giữ mặc định (29/06 → 28/09/2025, S0), bấm *Bắt đầu* – ≈ 1–2 phút có thanh tiến trình; nên chạy một lần trước giờ báo cáo để làm nóng máy.

# CDC_V1_RELEASE_READINESS.md — Mức sẵn sàng phát hành V1 (2026-11-23)

## Kết luận

**V1 đủ điều kiện kỹ thuật để tổ chức chạy thử (shadow mode) tại CDC Đồng Nai** theo Mức 3 của GO_NO_GO_DECISION.md, với các điều kiện ở mục 3. **Chưa đủ điều kiện** làm công cụ hỗ trợ quyết định chính thức (Mức 4) — lý do không đổi: một mùa dịch trong kiểm định, ensemble hậu nghiệm, chưa đo được trễ báo cáo thật, h = 8 không dự báo biên độ đỉnh.

## 1. Những gì đã có

| Hạng mục | Trạng thái |
|---|---|
| Phần mềm chạy được, 3 màn hình tiếng Việt + quản trị | ✅ (ảnh thật `results/screenshots/`) |
| Mô hình V1 đóng băng, 8 horizon kiểm định hồi cứu, KDB 80/95%, không âm | ✅ |
| Dự phòng không khí tượng, tự chuyển và ghi nhận | ✅ |
| Phiên bản dữ liệu + snapshot as-of + dự báo bất biến + tự đối chiếu sai số | ✅ |
| Cảnh báo thử nghiệm, ngưỡng cấu hình, lịch sử, hiệu năng tín hiệu | ✅ |
| Đăng nhập/phân quyền/nhật ký/sao lưu/toàn vẹn; đổi mật khẩu bắt buộc; khóa tạm; vô hiệu phiên khi khóa; truy cập đồng thời (WAL + busy_timeout) | ✅ |
| Xuất Excel/PDF/PNG/CSV | ✅ |
| 30 kiểm thử tự động pass; mô phỏng hồi cứu 14 lượt | ✅ |
| Tài liệu cài đặt, sử dụng, bảo mật, as-of | ✅ |

## 2. Rủi ro còn lại

| Rủi ro | Mức | Giảm thiểu |
|---|---|---|
| Trễ báo cáo làm sai số thực cao hơn backtest 5–50% (LEAKAGE_AND_ASOF_AUDIT §3) | Cao | mặc định lùi mốc 1 tuần; ghi snapshot để đo; bổ sung nowcast ở V1.1 |
| Ensemble chưa kiểm định tiến cứu | Cao | shadow mode ≥ 26 tuần, không đổi mô hình giữa chừng |
| Ngưỡng cảnh báo là ngưỡng nghiên cứu | Trung bình | CDC xác nhận ngưỡng và bật cờ "chính thức" |
| Người dùng hiểu sai dự báo 8 tuần | Trung bình | nhãn cố định trên giao diện/báo cáo; tập huấn |
| Đứt gãy chuỗi do TT54/2026 | Trung bình | theo dõi MAE 13 tuần; cảnh báo trên dashboard |
| SQLite đơn máy, không mã hóa | Thấp (nội bộ) | ổ đĩa mã hóa, sao lưu, 1–3 người dùng |

## 3. Điều kiện trước khi chạy thử tại CDC

1. CDC chỉ định cán bộ nhập liệu và quản trị; cài đặt theo CDC_V1_DEPLOYMENT_GUIDE.md trên máy nội bộ; đổi mật khẩu admin, xóa file mật khẩu khởi tạo.
2. Thống nhất định dạng file ca bệnh có **ngày báo cáo** và quy ước "dữ liệu đầy đủ đến ngày".
3. CDC xác nhận hoặc thay ngưỡng theo dõi; quyết định có bật cờ "chính thức".
4. Quy chế: dự báo và tín hiệu chỉ để ghi nhận, không kích hoạt can thiệp; lưu lịch sử liên tục ≥ 26 tuần (mục tiêu 52 tuần qua một mùa dịch).
5. Tiêu chí thoát chạy thử (GO_NO_GO §Mức 3): MAE as-of h=1–4 ≤ 1,3 × MAE backtest cùng kỳ; coverage 80% ∈ [0,70; 0,92]; không sự cố mất dữ liệu.
6. Cán bộ nghiên cứu phụ trách: đánh giá hằng tháng; chạy lại kiểm định hằng quý; mọi thay đổi mô hình qua `models/v2/` có lý do.

## 4. Lộ trình V1.1 (đề xuất)

Nowcasting từ ngày báo cáo; khóa tài khoản/hết hạn phiên; lịch chạy tự động sáng thứ Hai; mở rộng nhiều phường (schema sẵn); REST API cho tích hợp hệ thống giám sát tỉnh.

# DATA_ASOF_IMPLEMENTATION.md — Triển khai phiên bản dữ liệu, snapshot as-of và xử lý trễ báo cáo (V1)

## 1. Mô hình dữ liệu

- **`data_versions`**: mỗi lần nhập liệu (file ca bệnh hoặc tổng hợp tuần) tạo một phiên bản mới: thời điểm, người nhập, loại, nguồn, số dòng, **`data_through_date`** (mốc "dữ liệu đầy đủ đến ngày" do cán bộ khai báo), checksum SHA-256 của snapshot tuần, ghi chú, kết quả kiểm tra (JSON).
- **`weekly_asof`**: snapshot số ca theo tuần ISO của phiên bản đó (`cases`, `cases_dedup`, `is_complete`). UNIQUE(data_version_id, week_start) → bất biến. Đây là dữ liệu "thực sự có tại lúc phát dự báo" nếu cán bộ nhập đúng những gì hệ thống nguồn đang có.
- **`cases`**: bản ghi ca ẩn danh của phiên bản (lưu `report_date` nếu nguồn có → phục vụ nowcasting sau này). V1 **không** dùng `report_date` trong mô hình.
- **`forecast_runs.data_version_id`**: mỗi lần phát dự báo gắn với đúng một phiên bản dữ liệu; `last_complete_week` và `last_week_confirmed` ghi mốc t và việc xác nhận.
- **`evaluations`**: UNIQUE(forecast_id, data_version_id) → cùng một dự báo có thể được đối chiếu với nhiều phiên bản số thực tế (phiên bản cuối vs phiên bản tại thời điểm gần), cho phép tách "sai số do mô hình" và "sai số do báo cáo trễ".

## 2. Quy tắc tuần hoàn chỉnh và mốc phát

1. Tuần được coi là **hoàn chỉnh** khi ngày Chủ nhật của tuần ≤ `data_through_date`.
2. Tuần hoàn chỉnh gần nhất **chưa được coi là đầy đủ** trừ khi cán bộ tích "xác nhận" khi phát dự báo. Mặc định mốc phát t = tuần hoàn chỉnh gần nhất **− 1** (tuần đã chốt), kèm cảnh báo hiển thị trên dashboard và lưu trong `forecast_runs.warnings`.
3. Nếu không có tuần hoàn chỉnh nào trước ngày phát → không phát dự báo (trạng thái lỗi, thông báo rõ).
4. Khi nhập phiên bản mới, phần mềm so sánh từng tuần với phiên bản trước và cảnh báo tuần có số ca **giảm** (dấu hiệu sửa/xóa) và liệt kê tuần chưa hoàn chỉnh.

## 3. Khí tượng as-of

- Thành phần RF F chỉ chạy khi NASA POWER đủ 7 ngày cho **mọi tuần từ t−20 đến t** (lag tối đa 12 + cửa sổ trượt 8); nếu thiếu → tự chuyển dự phòng NB, ghi `mode='fallback_nb'`, không điền giá trị giả.
- Mỗi lần cập nhật ghi `weather_updates` (thời điểm, khoảng ngày, trạng thái, thông điệp API); dashboard hiển thị ngày dữ liệu cuối và độ trễ công bố.
- Không bao giờ dùng khí tượng sau t (đặc trưng chỉ `shift(L)`, L ≥ 0; đã kiểm toán).

## 4. Những gì V1 làm được và chưa làm được về trễ báo cáo

| Yêu cầu | V1 |
|---|---|
| Lưu ngày nhập liệu và phiên bản dữ liệu | ✅ |
| Lưu ngày báo cáo từng ca nếu có | ✅ (cột `report_date`; thống kê trung vị trễ hiển thị khi kiểm tra file) |
| Không coi tuần vừa kết thúc là đầy đủ nếu chưa xác nhận | ✅ (mặc định lùi mốc 1 tuần) |
| Cảnh báo dữ liệu chưa hoàn chỉnh | ✅ |
| Tạm dừng phát khi dữ liệu không đủ | ✅ (lỗi rõ ràng: không có tuần hoàn chỉnh / NB không hội tụ / thiếu đặc trưng) |
| Mô hình nowcasting hiệu chỉnh trễ | ❌ Chưa (chưa có dữ liệu ngày báo cáo thật để ước lượng phân phối trễ); thiết kế bảng đã sẵn sàng |
| Đo chi phí trễ báo cáo thực | ❌ Cần ≥ 26 tuần vận hành với snapshot |

## 5. Mô phỏng hồi cứu trong bàn giao

`python -m app.cli simulate --t0 2025-06-29 --t1 2025-09-28` tạo 14 phiên bản dữ liệu "cắt theo ngày khởi bệnh" và 14 lượt phát. Vì workbook không có ngày báo cáo, số ca tại mỗi mốc là số **đã hoàn thiện** → đây là **mô phỏng hồi cứu**, không phản ánh trễ báo cáo thực; mọi phiên bản/lượt phát của mô phỏng được gắn nhãn `[MÔ PHỎNG HỒI CỨU]` trong `note` và hiển thị cảnh báo trên màn hình Đánh giá.

# GO_NO_GO_DECISION.md — Kết luận đủ/không đủ điều kiện theo từng mức sử dụng (2026-11-23)

Căn cứ: INDEPENDENT_MODEL_AUDIT, LEAKAGE_AND_ASOF_AUDIT, MODEL_STABILITY_REPORT, FINAL_BACKTEST_RESULTS, FINAL_MODEL_SELECTION, CDC_SOFTWARE_V1_SPEC. Mọi số liệu đã chạy và tái lập được (REPRODUCIBILITY.md).

## Tóm tắt bằng chứng định lượng (test 2025, năm dịch; dữ liệu đã hoàn thiện)

| h | V1 (ensemble NB + RF F) MAE | Naive | Δ [KTC 90%] | cov80 / cov95 | Nhận diện tuần ≥ ngưỡng (độ nhạy / precision) |
|---|---|---|---|---|---|
| 1 | 4,42 | 5,33 | −17% [−25, −9] | 0,90 / 0,98 | 0,73 / 0,80 |
| 2 | 4,71 | 6,23 | −24% [−31, −14] | 0,90 / 0,98 | 0,73 / 0,80 |
| 4 | 5,52 | 8,04 | −31% [−49, −13] | 0,88 / 0,96 | 0,73 / 0,80 |
| 8 | 8,28 | 13,94 | −41% [−63, −16] | 0,92 / 1,00 | 0,00 / 0,00 |

Với trễ báo cáo nhẹ (85% ca tuần cuối đã nhập) MAE tăng thêm 5–12%; với trễ vừa (60%) tăng 40–50% và dự báo thấp hệ thống 6–9 ca. Ở h=8 mô hình dự báo được mùa (xu hướng đúng 88%) nhưng **không dự báo được biên độ đỉnh** (31 so với 57 ca).

## Quyết định theo từng mức

### Mức 1 — Tiếp tục nghiên cứu: **GO**
Pipeline tái lập được, không rò rỉ (kiểm tra thực nghiệm Δ = 0), lỗi hội tụ NB đã sửa, có 332 file dự báo và bảng chỉ tiêu làm chuẩn so sánh. Câu hỏi nghiên cứu còn mở: nowcasting với ngày báo cáo; mô hình gộp nhiều phường; kiểm định prospective ensemble; giá trị véc-tơ/can thiệp. Điều kiện: không thay đổi định nghĩa tuần ISO/địa giới; mọi mô hình mới phải qua cùng rolling-origin và DM/bootstrap.

### Mức 2 — Xây dựng phần mềm thử nghiệm (V1 theo CDC_SOFTWARE_V1_SPEC): **GO, có điều kiện**
Đủ: hàm `forecast_dengue`, cấu hình theo horizon, KDB, dashboard nguyên mẫu, kiểm thử tự động, đặc tả dữ liệu/lưu trữ/bảo mật. Điều kiện bắt buộc trước khi mã hóa: (a) bộ nhập liệu có **ngày báo cáo** và snapshot as-of; (b) lưu lịch sử dự báo bất biến; (c) hiển thị bất định và nhãn "xu hướng mùa" cho h=8; (d) dự phòng không khí tượng (NB).

### Mức 3 — Chạy thử trong môi trường CDC (shadow mode, song song quy trình hiện hành): **GO, có điều kiện**
Mục tiêu chạy thử: thu thập ≥ 26 tuần dự báo prospective, ít nhất qua một mùa dịch (mục tiêu 52 tuần), để (i) đo chi phí trễ báo cáo thực, (ii) kiểm định độc lập ensemble (hậu nghiệm), (iii) hiệu chuẩn lại conformal với sai số as-of. Tiêu chí thoát chạy thử: MAE as-of h=1–4 ≤ 1,3 × MAE backtest cùng kỳ và coverage 80% ∈ [0,70; 0,92]; nếu không đạt → quay lại Mức 1 với nowcasting. Điều kiện: cán bộ được hướng dẫn rằng kết quả chưa được dùng để ra quyết định; mọi cảnh báo của phần mềm chỉ ghi nhận, không kích hoạt hành động.

### Mức 4 — Sử dụng làm hỗ trợ quyết định thực tế: **NO-GO (hiện tại)**
Lý do: (1) bằng chứng ngoài mẫu chỉ có **một** mùa dịch và thứ hạng mô hình không chuyển giao giữa năm lặng và năm dịch (tương quan hạng dev–test 0,1–0,3); (2) cấu hình V1 (ensemble) là lựa chọn hậu nghiệm, chưa có kiểm định prospective; (3) không có ngày báo cáo nên hiệu năng vận hành thực chưa đo được — mô phỏng cho thấy trễ vừa làm sai số tăng 40–50%; (4) h=8 không cảnh báo được đỉnh dịch; (5) ngưỡng cảnh báo chưa được CDC chuẩn hóa. Có thể xem xét lại mức này sau khi Mức 3 đạt tiêu chí thoát trong ≥ 1 mùa dịch, riêng cho h = 1–4; **h = 8 chỉ nên dùng như thông tin xu hướng**, không làm căn cứ huy động nguồn lực theo con số điểm.

## Bước triển khai tiếp theo (đề xuất, theo thứ tự)

1. (2 tuần) CDC bổ sung cột ngày báo cáo cho dữ liệu 2024–2026 nếu hệ thống nguồn còn lưu; chạy lại as-of thật thay kịch bản.
2. (4 tuần) Mã hóa V1 theo đặc tả: nhập liệu + kiểm tra + lưu snapshot + `forecast_dengue` + dashboard 3 màn hình; triển khai nội bộ.
3. (26–52 tuần) Shadow mode từ đầu mùa 2027; báo cáo chất lượng hằng tháng; không đổi mô hình giữa chừng (đóng băng `deployment.yaml` và phiên bản).
4. Song song (nghiên cứu): nowcast; mô hình gộp các phường của Biên Hòa; thử ngưỡng cảnh báo theo quy trình CDC; đánh giá lại khí tượng khi có ≥ 3 mùa dịch.
5. Quyết định lại Mức 4 sau khi có kết quả shadow mode.

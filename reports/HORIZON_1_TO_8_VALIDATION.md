# HORIZON_1_TO_8_VALIDATION.md — Kiểm định rolling-origin cho đủ 8 horizon (2026-11-23)

Mục đích: phần mềm V1 phát dự báo từng tuần h = 1…8. Các horizon 3, 5, 6, 7 trước đây chưa được kiểm định riêng; nay đã chạy **cùng phương pháp** với h = 1, 2, 4, 8 (rolling-origin, 179 mốc 02/01/2023–01/06/2026, huấn luyện lại hằng tuần, chuỗi đã hoàn thiện). Mã: `logs/horizons_3567.out`, `src/ensemble.py`, kết quả `results/metrics/horizon_1_to_8_validation.csv`, trạng thái `results/metrics/horizon_validation_status.json` (đưa vào `models/v1/config.json`).

## 1. MAE theo horizon (ensemble NB + RF F = cấu hình V1)

| Cửa sổ | h=1 | h=2 | h=3 | h=4 | h=5 | h=6 | h=7 | h=8 |
|---|---|---|---|---|---|---|---|---|
| dev 2023–24 – ensemble | 2,03 | 2,12 | 2,19 | 2,43 | 2,55 | 2,71 | 2,94 | 3,24 |
| dev – naive | 2,37 | 2,30 | 2,39 | 2,66 | 2,92 | 3,10 | 3,18 | 3,47 |
| dev – MA2 | 2,00 | 2,12 | 2,26 | 2,52 | 2,73 | 2,90 | 3,13 | 3,38 |
| **test 2025 – ensemble** | **4,42** | **4,71** | **5,12** | **5,52** | **6,13** | **7,21** | **7,71** | **8,28** |
| test – naive | 5,33 | 6,23 | 7,13 | 8,04 | 10,19 | 11,44 | 12,98 | 13,94 |
| test – MA2 | 5,09 | 6,22 | 7,11 | 8,90 | 10,51 | 12,02 | 13,29 | 14,45 |
| test – NB | 4,50 | 4,69 | 5,06 | 5,67 | 6,51 | 6,81 | 7,00 | 7,39 |
| test – RF F | 4,51 | 5,04 | 5,73 | 5,90 | 6,28 | 8,04 | 8,99 | 9,93 |
| test – SARIMA | 4,88 | 5,56 | 6,16 | 6,96 | 7,97 | 8,64 | 9,15 | 9,53 |
| extra 2026 – ensemble | 1,02 | 1,08 | 1,33 | 1,43 | 1,53 | 2,01 | 2,07 | 2,09 |
| extra – naive | 1,32 | 1,68 | 1,82 | 2,32 | 2,27 | 3,09 | 3,45 | 3,82 |

Sai số tăng đơn điệu, trơn theo h ở cả ba cửa sổ (không có horizon "lệch" nào), cho thấy các horizon trung gian ứng xử nhất quán với 1, 2, 4, 8.

## 2. Mức cải thiện so với naive (test 2025) với KTC 90% block-bootstrap và DM test

| h | Δ MAE % | KTC 90% | p (DM) |
|---|---|---|---|
| 1 | −17 | [−25, −9] | < 0,01 |
| 2 | −24 | [−31, −14] | < 0,01 |
| 3 | −28 | [−39, −16] | < 0,01 |
| 4 | −31 | [−49, −13] | < 0,01 |
| 5 | −40 | [−58, −20] | < 0,01 |
| 6 | −37 | [−57, −16] | < 0,01 |
| 7 | −41 | [−62, −16] | < 0,01 |
| 8 | −41 | [−63, −16] | < 0,01 |

Trên dev (năm lặng) mức cải thiện nhỏ hơn và KTC chứa 0 ở h = 2, 3, 4, 6, 7, 8 (−7…−13%, p 0,1–0,6); chỉ h = 1 và h = 5 loại trừ 0. Như vậy lợi ích của mô hình **tập trung ở năm dịch**; trong năm lặng mô hình xấp xỉ baseline.

## 3. Khoảng dự báo (ensemble: hợp khoảng NB và conformal RF)

| Cửa sổ | cov80 h=1…8 | cov95 h=1…8 |
|---|---|---|
| dev | 0,87 / 0,86 / 0,85 / 0,92 / 0,92 / 0,94 / 0,96 / 0,94 | 0,96 / 0,99 / 0,96 / 0,99 / 0,98 / 1,00 / 1,00 / 1,00 |
| test 2025 | 0,90 / 0,90 / 0,88 / 0,88 / 0,87 / 0,92 / 0,92 / 0,92 | 0,98 / 0,98 / 1,00 / 0,96 / 1,00 / 1,00 / 1,00 / 1,00 |
| extra 2026 | 0,95 / 1,00 … 1,00 | 1,00 |

Khoảng 80% bao phủ 0,85–0,96 (hơi rộng – thiên về an toàn), khoảng 95% bao phủ 0,96–1,00. Không horizon nào thiếu bao phủ.

## 4. Trạng thái kiểm định từng horizon (quy tắc cố định trước khi xem kết quả)

`validated` nếu: MAE ensemble < naive trên **cả** dev và test, **và** cov80 trên test ∈ [0,70; 0,95]. Kết quả: **h = 1…8 đều `validated`** (hồi cứu). Trên giao diện, phần mềm hiển thị nhãn "✔ hồi cứu" và kèm thông báo cố định cho h ≥ 5: *"chủ yếu phục vụ theo dõi xu hướng mùa, chưa đủ tin cậy để dự đoán biên độ đỉnh dịch"* — căn cứ: ở h ≥ 5 bias trong các tuần tăng ca −14…−19 ca và dự báo tại đỉnh 2025 chỉ bằng 50–60% giá trị thực (FINAL_BACKTEST_RESULTS §3).

## 4b. Tín hiệu cảnh báo theo 8 horizon (ngưỡng nghiên cứu 32,4 ca; test 2025)

| Mô hình | Độ nhạy h=1…8 | Precision h=1…8 | Tỷ lệ báo động giả h=1…8 |
|---|---|---|---|
| ens_nb_rfF | 0.73 / 0.73 / 0.82 / 0.73 / 0.64 / 0.45 / 0.36 / 0.00 | 0.80 / 0.80 / 0.82 / 0.80 / 0.78 / 0.71 / 0.67 / 0.00 | 0.20 / 0.20 / 0.18 / 0.20 / 0.22 / 0.29 / 0.33 / 1.00 |
| negbin | 0.73 / 0.64 / 0.73 / 0.73 / 0.64 / 0.36 / 0.27 / 0.00 | 0.89 / 0.78 / 0.80 / 0.80 / 0.70 / 0.57 / 0.60 / 0.00 | 0.11 / 0.22 / 0.20 / 0.20 / 0.30 / 0.43 / 0.40 / 1.00 |
| rf_F_p3 | 0.91 / 0.91 / 0.82 / 0.64 / 0.55 / 0.45 / 0.45 / 0.09 | 0.77 / 0.71 / 0.75 / 0.70 / 0.86 / 0.83 / 0.71 / 0.33 | 0.23 / 0.29 / 0.25 / 0.30 / 0.14 / 0.17 / 0.29 / 0.67 |
| sarima_fourier | 0.73 / 0.64 / 0.64 / 0.45 / 0.36 / 0.18 / 0.09 / 0.00 | 0.89 / 0.78 / 0.78 / 0.62 / 0.57 / 0.40 / 0.25 / — | 0.11 / 0.22 / 0.22 / 0.38 / 0.43 / 0.60 / 0.75 / — |
| naive | 0.73 / 0.73 / 0.73 / 0.64 / 0.55 / 0.45 / 0.36 / 0.27 | 0.73 / 0.73 / 0.73 / 0.64 / 0.55 / 0.45 / 0.36 / 0.27 | 0.27 / 0.27 / 0.27 / 0.36 / 0.45 / 0.55 / 0.64 / 0.73 |
| ma2 | 0.73 / 0.73 / 0.64 / 0.55 / 0.45 / 0.36 / 0.27 / 0.18 | 0.73 / 0.73 / 0.64 / 0.55 / 0.45 / 0.36 / 0.27 / 0.18 | 0.27 / 0.27 / 0.36 / 0.45 / 0.55 / 0.64 / 0.73 / 0.82 |

Kết luận: tín hiệu chỉ có giá trị ở h ≤ 4; ở h = 5–7 độ nhạy 0,36–0,64 với báo động giả 0,22–0,33; h = 8 không có giá trị cảnh báo (độ nhạy 0). Chi tiết Hình 11.

## 5. Giới hạn

- Kiểm định hồi cứu trên chuỗi đã hoàn thiện (không trễ báo cáo); một mùa dịch trong test; ensemble là lựa chọn hậu nghiệm (FINAL_MODEL_SELECTION §3).
- Sai số conformal của RF được **đóng băng** từ các backtest này (`models/v1/residuals_rf_F_h{h}.csv`); khi vận hành, chỉ dùng các sai số có tuần đích ≤ mốc phát. Khi có ≥ 26 tuần dự báo tiến cứu, cần hiệu chuẩn lại bằng sai số thực.

# FINAL_MODEL_SELECTION.md — Lựa chọn mô hình cho phần mềm V1 (2026-11-23)

## 1. Quy tắc lựa chọn (cố định trước khi nhìn test)

1. Ứng viên: baseline, Poisson, NB, NB+khí tượng, SARIMA(X), RF/XGBoost/LightGBM (B, F; tham số chọn trên dev), ensemble NB + RF F.
2. **Chọn theo dev 2023–2024** (MAE trung bình trên tuần đích). Test 2025 chỉ để báo cáo.
3. Loại trừ bất kể MAE: mô hình có coverage 80% < 0,70 trên dev hoặc tỷ lệ hội tụ < 100% (Poisson bị loại vì KDB quá hẹp: cov80 0,56–0,82 dev, 0,54–0,65 test).
4. Ứng viên được đề xuất **sau khi** xem test (ensemble, NB cho h=8) được gắn nhãn "hậu nghiệm — cần kiểm định prospective", không được dùng test 2025 làm bằng chứng độc lập.

## 2. Kết quả chọn theo giao thức (dev) và đối chiếu test

| h | Chọn theo dev | dev MAE | test MAE | test Δ vs naive % [KTC 90%] | test cov80/95 | Tốt nhất hậu nghiệm trên test | test MAE |
|---|---|---|---|---|---|---|---|
| 1 | MA2 | 2,00 | 5,09 | −5 [−15, +6] (p=0,50) | 0,90 / 1,00 | Ensemble NB+RF F | 4,42 |
| 2 | SARIMA-Fourier | 2,07 | 5,56 | −11 [−28, +12] (p=0,27) | 0,94 / 1,00 | XGBoost F | 4,48 |
| 4 | NB + khí tượng | 2,31 | 6,72 | −16 [−40, +7] (p=0,39) | 0,77 / 0,88 | Ensemble NB+RF F | 5,52 |
| 8 | RF F (tuned) | 3,12 | 9,93 | −29 [−53, +3] (p=0,17) | 0,69 / 0,85 | NB | 7,39 |

Kết luận quan trọng: **lựa chọn thuần theo dev (hai năm lặng) không chuyển sang năm dịch** — cả bốn mô hình dev-best đều có KTC cải thiện chứa 0 trên test 2025, trong khi NB và ensemble có KTC loại trừ 0 ở mọi h (FINAL_BACKTEST_RESULTS.md §2). Đây là hệ quả của việc dev không chứa mùa dịch, không phải lỗi mô hình.

## 3. Kiểm tra ensemble và NB so với dev-best **trên dev** (DM test, `final_candidate_vs_devbest_DM.csv`)

| h | dev-best | Ensemble: Δ dev % (p) | NB: Δ dev % (p) |
|---|---|---|---|
| 1 | MA2 | +1,5 (0,73) | +4,9 (0,26) |
| 2 | SARIMA | +2,3 (0,51) | +5,0 (0,25) |
| 4 | NB_wx | +5,3 (0,35) | +13,9 (0,06) |
| 8 | RF F | +3,9 (0,69) | +28,7 (0,07) |

Ensemble **không khác biệt có ý nghĩa với dev-best ở mọi h trên dev** (chênh 1,5–5,3%, p ≥ 0,35) và có coverage dev 0,87–0,94. NB đơn lẻ kém dev-best có ý nghĩa biên ở h=4, 8 (năm lặng). Vì vậy, theo tiêu chí "không kém dev-best có ý nghĩa + có KDB + một cấu hình nhất quán cho mọi horizon + đơn giản", ensemble là lựa chọn V1 hợp lệ dựa trên dev; nhưng **ý tưởng ghép NB+RF F xuất hiện sau khi xem test**, nên test 2025 chỉ là "xác nhận có điều kiện", không phải kiểm định độc lập.

## 4. Cấu hình V1 chính thức (`configs/deployment.yaml`)

| h | Mô hình V1 | Lý do | Dự phòng khi thiếu khí tượng |
|---|---|---|---|
| 1 | Ensemble NB + RF F | không kém MA2 trên dev (p=0,73); test 4,42 (−17% vs naive, KTC [−25, −9]); cov80 0,90 | NB (test 4,50) |
| 2 | Ensemble NB + RF F | không kém SARIMA trên dev; test 4,71 (−24%, [−31, −14]); cov80 0,90 | NB (4,69) |
| 4 | Ensemble NB + RF F | +5% so với NB_wx trên dev (p=0,35) nhưng NB_wx thiếu bao phủ (0,77); test 5,52 (−31%, [−49, −13]); cov80 0,88 | NB (5,67) |
| 8 | Ensemble NB + RF F | không kém RF F trên dev (p=0,69); test 8,28 (−41%, [−63, −16]); cov80 0,92 — RF F đơn lẻ cov80 0,69 và KTC chứa 0 | NB (7,39) |
| 3, 5, 6, 7 | kế thừa từ horizon chuẩn gần nhất (4, 4, 8, 8) | chưa kiểm định riêng | |

Các ứng viên thay thế cần kiểm định prospective trước khi đưa vào V2: NB đơn lẻ cho h=8 (test tốt nhất 7,39 nhưng dev kém 29%); XGBoost F cho h=2 (test 4,48).

**Không khẳng định** V1 cảnh báo được đỉnh dịch trước 8 tuần: ở h=8, ensemble có độ nhạy 0,00 với ngưỡng P90 (LightGBM B tốt nhất cũng chỉ 0,36), bias −19 ca trong các tuần đang tăng, dự báo tại đỉnh 2025 ≈ 31 so với 57 ca. Giá trị h=8 giới hạn ở xu hướng mùa (độ chính xác xu hướng 0,88) và dải khả dĩ.

## 5. Bảng so sánh cuối (test 2025, MAE h=1/2/4/8; coverage 80% h=8)

| Mô hình | MAE | cov80 h=8 | Ổn định dev↔test | KDB | Đơn giản/duy trì | Kết luận |
|---|---|---|---|---|---|---|
| Naive / MA2 | 5,33 / 6,23 / 8,04 / 13,94 | 0,81 | chuẩn so sánh | conformal | rất đơn giản | chuẩn so sánh bắt buộc |
| NB | 4,50 / 4,69 / 5,67 / 7,39 | 0,90 | kém năm lặng h=8, tốt năm dịch | phân phối NB | 12 tham số, hội tụ 100% sau sửa | thành viên ensemble; dự phòng |
| NB + khí tượng | 4,73 / 5,43 / 6,72 / 7,52 | 0,75 | tốt dev, kém test h ≤ 4 | NB (thiếu bao phủ) | cần khí tượng | không dùng V1 |
| Poisson | 4,45 / 4,70 / 5,72 / 7,84 | 0,54 | – | quá hẹp | – | loại |
| SARIMA-Fourier | 4,88 / 5,56 / 6,96 / 9,53 | 0,77 | ổn định, không nổi bật | lognormal | 6 tham số | đối chứng |
| RF F (tuned) | 4,51 / 5,04 / 5,90 / 9,93 | 0,69 | tốt dev, kém test h=8 | conformal | 200 cây, cần khí tượng | thành viên ensemble |
| XGBoost F / LightGBM B | 4,63 / 4,48 / 6,11 / 9,66; 5,69 / 5,18 / 5,93 / 9,55 | 0,75 / 0,87 | tương đương RF | conformal | tương tự | không thêm giá trị so với RF |
| **Ensemble NB + RF F** | **4,42 / 4,71 / 5,52 / 8,28** | **0,92** | không bao giờ xấu nhất ở 3 cửa sổ | hợp NB + conformal | 2 mô hình | **V1** (hậu nghiệm, cần prospective) |

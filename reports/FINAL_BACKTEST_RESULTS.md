# FINAL_BACKTEST_RESULTS.md — Kết quả kiểm định chính thức sau kiểm toán (2026-11-23)

Thay thế các bảng trong FORECASTING_RESULTS.md (bản trước kiểm toán, có lỗi NB). Nguồn: `results/metrics/final_evaluation_by_horizon.csv`, `final_selection.json`, `final_candidate_vs_devbest_DM.csv`, `ensemble_nb_rfF.csv`, `alert_metrics_P90.csv`, `metrics_by_year_selected.csv`. Toàn bộ là kết quả **đã chạy** (rolling-origin, 179 mốc phát 02/01/2023–01/06/2026, huấn luyện lại hằng tuần). Chuỗi mục tiêu: số ca tuần ISO theo ngày khởi bệnh, **đã hoàn thiện** (không có trễ báo cáo) → sai số thực tế khi vận hành sẽ cao hơn (xem LEAKAGE_AND_ASOF_AUDIT.md).

Cửa sổ: **dev** = tuần đích 2023–2024 (năm lặng, 96–104 tuần; dùng để chọn), **test** = 2025 (năm dịch, 52 tuần; giữ riêng), **extra** = 01/01–07/06/2026 (22 tuần, TT54). Mô hình cây dùng tham số chọn trên dev (`tuned_selection_dev.json`); ensemble = trung bình NB và RF F, KDB = hợp hai khoảng.

## 1. MAE theo mô hình và horizon

| Mô hình | dev h=1/2/4/8 | **test 2025 h=1/2/4/8** | extra 2026 h=1/2/4/8 |
|---|---|---|---|
| Naive | 2,37 / 2,30 / 2,66 / 3,47 | 5,33 / 6,23 / 8,04 / 13,94 | 1,32 / 1,68 / 2,32 / 3,82 |
| MA2 | **2,00** / 2,12 / 2,52 / 3,38 | 5,09 / 6,22 / 8,90 / 14,45 | 1,27 / 1,48 / 2,20 / 4,34 |
| MA4 | 2,02 / 2,18 / 2,57 / 3,51 | 5,88 / 7,18 / 10,20 / 15,09 | 1,47 / 1,77 / 2,56 / 5,06 |
| Seasonal mean | 7,46 / 7,50 / 7,62 / 7,88 | 11,55 (mọi h) | 3,06 (mọi h) |
| Poisson GLM | 2,11 / 2,21 / 2,68 / 4,07 | 4,45 / 4,70 / 5,72 / 7,84 | 1,20 / 1,35 / 1,82 / 2,25 |
| **Negative Binomial** | 2,10 / 2,17 / 2,63 / 4,01 | 4,50 / 4,69 / 5,67 / **7,39** | 1,19 / 1,30 / 1,78 / 2,51 |
| NB + khí tượng | 2,04 / 2,09 / **2,31** / 3,27 | 4,73 / 5,43 / 6,72 / 7,52 | 1,13 / 1,22 / 1,42 / 2,21 |
| SARIMA-Fourier | 2,02 / **2,07** / 2,47 / 3,17 | 4,88 / 5,56 / 6,96 / 9,53 | **1,03** / 1,22 / 1,51 / 1,95 |
| SARIMAX + khí tượng | 2,01 / 2,07 / 2,46 / 3,19 | 4,87 / 5,61 / 7,03 / 9,63 | 1,15 / 1,41 / 1,55 / 1,99 |
| RF B (tuned) | 2,04 / 2,24 / 2,52 / 3,38 | 4,50 / 4,99 / 6,15 / 10,33 | 1,05 / 1,09 / 1,44 / **1,45** |
| RF F (tuned) | 2,01 / 2,19 / 2,45 / **3,12** | 4,51 / 5,04 / 5,90 / 9,93 | 1,04 / **1,07** / 1,29 / 1,82 |
| XGBoost B (tuned) | 2,17 / 2,31 / 2,64 / 3,50 | 5,65 / 5,19 / 5,83 / 9,78 | 1,09 / 1,23 / 1,85 / 1,64 |
| XGBoost F (tuned) | 2,19 / 2,32 / 2,47 / 3,45 | 4,63 / **4,48** / 6,11 / 9,66 | 1,04 / 1,10 / **1,26** / 1,68 |
| LightGBM B (tuned) | 2,16 / 2,32 / 2,67 / 3,44 | 5,69 / 5,18 / 5,93 / 9,55 | 1,09 / 1,14 / 1,67 / 1,49 |
| LightGBM F (tuned) | 2,16 / 2,23 / 2,56 / 3,50 | 5,74 / 5,30 / 6,04 / 10,38 | 1,19 / 1,27 / 1,27 / 2,11 |
| Ensemble NB + RF F | 2,03 / 2,12 / 2,43 / 3,24 | **4,42** / 4,71 / **5,52** / 8,28 | 1,02 / 1,08 / 1,43 / 2,09 |

## 2. Test 2025 chi tiết: RMSE, WAPE, bias, mức cải thiện so với naive (KTC 90% block-bootstrap, DM test)

| Mô hình | h | MAE | RMSE | WAPE | bias | Δ vs naive % [KTC 90%] | p (DM) | Δ vs MA2 % [KTC 90%] |
|---|---|---|---|---|---|---|---|---|
| NB | 1 | 4,50 | 5,69 | 0,22 | −0,9 | −16 [−23, −9] | 0,04 | −12 [−19, −6] |
| Ensemble | 1 | 4,42 | 5,66 | 0,22 | −1,2 | −17 [−25, −9] | 0,02 | −13 [−23, −6] |
| RF F | 1 | 4,51 | 5,91 | 0,23 | −1,4 | −15 [−25, −5] | 0,06 | −11 [−24, 1] |
| MA2 (chọn theo dev) | 1 | 5,09 | 6,39 | 0,25 | −0,1 | −5 [−15, 6] | 0,50 | 0 |
| XGBoost F | 2 | 4,48 | 5,52 | 0,22 | −1,3 | −28 [−38, −15] | 0,01 | −28 [−43, −12] |
| NB | 2 | 4,69 | 6,27 | 0,23 | −1,3 | −25 [−33, −15] | 0,00 | −25 [−36, −15] |
| Ensemble | 2 | 4,71 | 6,15 | 0,24 | −1,2 | −24 [−31, −14] | 0,00 | −24 [−35, −13] |
| SARIMA (chọn theo dev) | 2 | 5,56 | 7,64 | 0,28 | −2,7 | −11 [−28, 12] | 0,27 | −11 [−28, 6] |
| Ensemble | 4 | 5,52 | 8,19 | 0,28 | −2,8 | −31 [−49, −13] | 0,02 | −38 [−55, −21] |
| NB | 4 | 5,67 | 8,19 | 0,28 | −2,3 | −29 [−43, −17] | 0,01 | −36 [−50, −26] |
| RF F | 4 | 5,90 | 9,02 | 0,29 | −3,3 | −27 [−49, 2] | 0,12 | −34 [−56, −7] |
| NB + khí tượng (chọn theo dev) | 4 | 6,72 | 9,81 | 0,34 | −3,9 | −16 [−40, 7] | 0,39 | −25 [−46, −5] |
| NB | 8 | 7,39 | 11,32 | 0,37 | −4,5 | −47 [−67, −27] | 0,01 | −49 [−68, −29] |
| NB + khí tượng | 8 | 7,52 | 11,59 | 0,38 | −5,8 | −46 [−64, −27] | 0,02 | −48 [−66, −29] |
| Ensemble | 8 | 8,28 | 13,17 | 0,41 | −6,8 | −41 [−63, −16] | 0,03 | −43 [−64, −18] |
| LightGBM B | 8 | 9,55 | 13,39 | 0,48 | −6,1 | −32 [−42, −16] | 0,02 | −34 [−45, −19] |
| RF F (chọn theo dev) | 8 | 9,93 | 15,53 | 0,50 | −9,1 | −29 [−53, 3] | 0,17 | −31 [−55, −1] |

Đọc: KTC 90% của mức cải thiện **không chứa 0** (tức có bằng chứng thống kê vượt naive trên 52 tuần 2025) cho NB và ensemble ở mọi h, XGBoost F ở h=2, LightGBM B ở h=8; các mô hình chọn theo dev tại h=1,2,4,8 (MA2, SARIMA, NB_wx, RF F) đều có KTC chứa 0 ở h ≤ 4 (RF F h=8: [−53, +3]).

Trên dev (năm lặng), mức cải thiện so với naive nhỏ hơn và chỉ có ý nghĩa ở h=1 (MA2/SARIMA/RF F −15%, p ≈ 0,01) và h=4 với NB_wx (−13%, p=0,06); ở h=8 không mô hình nào có KTC loại trừ 0.

## 3. Giai đoạn tăng ca và tuần nguy cơ cao (test 2025)

- Tuần "đang tăng" (Y_{t+h} > Y_t và ≥ 10 ca; 16–20 tuần): mọi mô hình **dự báo thấp** (bias âm): h=1 −2,5 … −6,6; h=4 −4,4 (LightGBM F) … −12,7; h=8 −13,7 (Poisson) … −24,6. Mô hình cây B/F có bias nhỏ nhất ở h=1–4 (LightGBM B: −3,2 / −3,3 / −4,8), NB/Poisson nhỏ nhất ở h=8 (−15,6 / −13,7). Naive: −6,1 / −8,4 / −11,7 / −21,9.
- Tuần cao (≥ P90 cửa sổ, 6 tuần): MAE h=1 4,0–7,2; h=4 4,2–5,2 (cây) vs 11,5 (NB); h=8 25–33 với mọi mô hình → **ở h=8 không mô hình nào bám được biên độ đỉnh**.
- Cảnh báo (ngưỡng P90 tập huấn luyện = 32,4 ca; 11 tuần vượt ngưỡng, 3 đợt): độ nhạy/precision h=1: LightGBM B 0,91/0,71, RF F 0,91/0,77, NB 0,73/0,89, ensemble 0,73/0,80; h=2: XGBoost F 0,91/0,83, ensemble 0,73/0,80, NB 0,64/0,78; h=4: LightGBM B 0,82/0,75, NB 0,73/0,80, ensemble 0,73/0,80; h=8: tốt nhất LightGBM B 0,36/0,44, NB 0,00, ensemble 0,00. Độ sớm so với tuần đầu vượt ngưỡng của đợt chính: 0 đến +1 tuần ở h=1–2, −2 đến +1 tuần ở h=4, −3 đến −8 tuần ở h=8.
- Tại tuần đỉnh (57 ca, 18/08/2025): dự báo trước 1/4/8 tuần — NB 51/51/28; RF F 47/57/34; naive 49/56/34.



### 3b. Tín hiệu cảnh báo của cấu hình V1 (ensemble) so với đối chứng, đủ 8 horizon (test 2025; nguồn `alert_metrics_P90_h1to8_with_ensemble.csv`; Hình 11)

| Mô hình | Độ nhạy h=1…8 | Precision h=1…8 | Tỷ lệ báo động giả h=1…8 |
|---|---|---|---|
| ens_nb_rfF | 0.73 / 0.73 / 0.82 / 0.73 / 0.64 / 0.45 / 0.36 / 0.00 | 0.80 / 0.80 / 0.82 / 0.80 / 0.78 / 0.71 / 0.67 / 0.00 | 0.20 / 0.20 / 0.18 / 0.20 / 0.22 / 0.29 / 0.33 / 1.00 |
| negbin | 0.73 / 0.64 / 0.73 / 0.73 / 0.64 / 0.36 / 0.27 / 0.00 | 0.89 / 0.78 / 0.80 / 0.80 / 0.70 / 0.57 / 0.60 / 0.00 | 0.11 / 0.22 / 0.20 / 0.20 / 0.30 / 0.43 / 0.40 / 1.00 |
| rf_F_p3 | 0.91 / 0.91 / 0.82 / 0.64 / 0.55 / 0.45 / 0.45 / 0.09 | 0.77 / 0.71 / 0.75 / 0.70 / 0.86 / 0.83 / 0.71 / 0.33 | 0.23 / 0.29 / 0.25 / 0.30 / 0.14 / 0.17 / 0.29 / 0.67 |
| sarima_fourier | 0.73 / 0.64 / 0.64 / 0.45 / 0.36 / 0.18 / 0.09 / 0.00 | 0.89 / 0.78 / 0.78 / 0.62 / 0.57 / 0.40 / 0.25 / — | 0.11 / 0.22 / 0.22 / 0.38 / 0.43 / 0.60 / 0.75 / — |
| naive | 0.73 / 0.73 / 0.73 / 0.64 / 0.55 / 0.45 / 0.36 / 0.27 | 0.73 / 0.73 / 0.73 / 0.64 / 0.55 / 0.45 / 0.36 / 0.27 | 0.27 / 0.27 / 0.27 / 0.36 / 0.45 / 0.55 / 0.64 / 0.73 |
| ma2 | 0.73 / 0.73 / 0.64 / 0.55 / 0.45 / 0.36 / 0.27 / 0.18 | 0.73 / 0.73 / 0.64 / 0.55 / 0.45 / 0.36 / 0.27 / 0.18 | 0.27 / 0.27 / 0.36 / 0.45 / 0.55 / 0.64 / 0.73 / 0.82 |

Đọc: ensemble (lựa chọn hậu nghiệm) có độ nhạy 0,73–0,82 và tỷ lệ báo động giả 0,18–0,22 ở h = 1–4, tương đương NB và không tốt hơn RF F/LightGBM ở h = 1–2 (0,91); từ h = 5 độ nhạy giảm nhanh, **h = 8: độ nhạy 0 và mọi tín hiệu là báo động giả** → V1 không dùng h ≥ 5 để tạo tín hiệu. Vì ensemble được chọn sau khi xem 2025, các con số này không phải xác nhận độc lập; cần kiểm định tiến cứu.

## 4. Khoảng dự báo (test 2025, coverage 80% / 95%; độ rộng KDB 80%)

| Mô hình | h=1 | h=2 | h=4 | h=8 |
|---|---|---|---|---|
| NB (phân phối NB) | 0,83 / 0,90; 17 | 0,85 / 0,98; 20 | 0,87 / 0,96; 25 | 0,90 / 1,00; 31 |
| Poisson | 0,65 / 0,85; 10 | 0,63 / 0,85; 10 | 0,65 / 0,77; 10 | 0,54 / 0,63; 9 |
| SARIMA | 0,90 / 0,98; 28 | 0,94 / 1,00; 30 | 0,90 / 0,98; 33 | 0,77 / 1,00; 35 |
| RF F (conformal) | 0,88 / 0,98; 30 | 0,83 / 0,98; 34 | 0,81 / 0,90; 36 | 0,69 / 0,85; 30 |
| XGBoost F (conformal) | 0,90 / 1,00; 31 | 0,85 / 1,00; 31 | 0,88 / 0,98; 34 | 0,75 / 0,85; 34 |
| LightGBM B (conformal) | 0,87 / 1,00; 33 | 0,85 / 1,00; 38 | 0,85 / 0,98; 41 | 0,87 / 0,98; 35 |
| Ensemble (hợp) | 0,90 / 0,98; 30 | 0,90 / 0,98; 35 | 0,88 / 0,96; 38 | 0,92 / 1,00; 37 |

NB cho KDB hẹp nhất với bao phủ đạt yêu cầu ở h ≥ 2 (hơi thiếu ở h=1: 0,83/0,90); Poisson thiếu bao phủ nghiêm trọng (loại khỏi V1); conformal của cây thiếu bao phủ ở h=8 năm dịch; ensemble bao phủ đủ nhưng rộng. Năm 2026 (lặng): mọi mô hình trừ Poisson bao phủ ≥ 0,82/0,95.

## 5. Theo năm (MAE h=1/2/4/8)

| Mô hình | 2023 | 2024 | 2025 | 2026 (đến 07/06) |
|---|---|---|---|---|
| Naive | 2,22 / 2,20 / 2,62 / 3,23 | 2,51 / 2,40 / 2,70 / 3,68 | 5,33 / 6,23 / 8,04 / 13,94 | 1,30 / 1,61 / 2,22 / 3,65 |
| NB | 2,04 / 2,16 / 2,86 / 4,37 | 2,16 / 2,18 / 2,43 / 3,71 | 4,50 / 4,69 / 5,67 / 7,39 | 1,15 / 1,29 / 1,79 / 2,76 |
| RF F | 1,87 / 1,87 / 2,21 / 2,73 | 2,15 / 2,48 / 2,67 / 3,43 | 4,51 / 5,04 / 5,90 / 9,93 | 1,01 / 1,03 / 1,25 / 1,75 |
| XGBoost F | 2,08 / 2,25 / 2,55 / 3,22 | 2,30 / 2,39 / 2,40 / 3,65 | 4,63 / 4,48 / 6,11 / 9,66 | 1,02 / 1,06 / 1,22 / 1,63 |
| SARIMA | 1,94 / 2,03 / 2,47 / 3,01 | 2,09 / 2,11 / 2,48 / 3,30 | 4,88 / 5,56 / 6,96 / 9,53 | 0,99 / 1,21 / 1,50 / 1,98 |

Nhận xét trung tâm: **NB thua ở các năm lặng tại h=8 (4,4 và 3,7 vs 2,7–3,4 của cây/SARIMA, do dự báo cao trong mùa thấp) nhưng thắng rõ ở năm dịch 2025 (7,4 vs 9,5–9,9)**. Không mô hình đơn nào tốt nhất ở cả hai chế độ; ensemble nằm giữa (3,24 dev; 8,28 test).

## 6. Chiến lược, ablation, oracle (không đổi sau kiểm toán — chi tiết ở FORECASTING_RESULTS.md §3–4)

Direct tốt hơn recursive ở h=2–4 (+17…+30% sai số khi recursive); khí tượng không cải thiện có ý nghĩa (5/144 so sánh p<0,05); oracle-weather ±5%. Sau sửa NB: NB + khí tượng tốt hơn NB trên dev ở h=4 (2,31 vs 2,63, p=0,06) và h=8 (3,27 vs 4,01, p=0,07) nhưng **xấu hơn** trên test ở h=1–4 (4,73/5,43/6,72 vs 4,50/4,69/5,67) và thiếu bao phủ (cov80 0,75–0,79) → không khuyến nghị cho V1.

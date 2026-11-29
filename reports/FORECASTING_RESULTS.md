# FORECASTING_RESULTS.md — Kết quả kiểm định dự báo SXHD tuần, phường Trảng Dài

> **ĐÍNH CHÍNH (kiểm toán 2026-11-23):** các số liệu Negative Binomial/NB+khí tượng trong tài liệu này được tính khi bộ tối ưu MLE thất bại âm thầm ở 2–12% mốc phát (hệ số = 0 → dự báo = 1,0 ca). Lỗi đã được sửa (`src/models.py`, khởi tạo Poisson + kiểm tra hội tụ) và toàn bộ GLM đã chạy lại: NB test 2025 MAE h=1/2/4/8 = 4,50 / 4,69 / 5,67 / 7,39 (trước: 4,60 / 6,98 / 5,67 / 7,42). Số liệu mô hình cây, baseline, SARIMA không đổi (tái lập đến 1e-13). Bảng chính thức: `FINAL_BACKTEST_RESULTS.md`; lựa chọn: `FINAL_MODEL_SELECTION.md`.


Ngày: 2026-11-23. Mọi con số dưới đây **[ĐÃ CHẠY]** từ `results/metrics/*.csv` (rolling-origin, huấn luyện lại hằng tuần, 179 mốc phát từ 02/01/2023 đến 01/06/2026). Cửa sổ đánh giá theo tuần đích: **dev** 2023–2024 (104 tuần; dùng để chọn mô hình/tham số), **test** 2025 (52 tuần, giữ riêng), **extra** 01/01–07/06/2026 (22 tuần, hệ thống TT54). Chuỗi mục tiêu: `weekly_cases_raw` (độ nhạy với chuỗi trừ nghi trùng ở §7). **Chuỗi lịch sử là chuỗi đã hoàn thiện** (không có ngày báo cáo) → mọi sai số là giới hạn trên của vận hành thực.

Bối cảnh ba cửa sổ rất khác nhau: dev là hai năm lặng (trung bình 4,6–5,9 ca/tuần, đỉnh 14–18); test 2025 là năm dịch (19,9 ca/tuần, đỉnh 57); extra 2026 là nửa đầu năm lặng (2,8 ca/tuần). Vì vậy sai số tuyệt đối giữa các cửa sổ không so sánh trực tiếp được; so sánh **giữa mô hình trong cùng cửa sổ** mới có ý nghĩa.

## 1. Bảng chính — MAE theo mô hình và horizon

Mô hình cây dùng tham số chọn trên dev (`tuned_selection_dev.json`): LightGBM B/F = p0 (300 cây, lr 0,03, 7 lá, depth 3, λ = 5); XGBoost B = p2, F = p4; RF B/F = p3 (200 cây, depth không giới hạn, min_leaf 5, max_features 0,33). "B" = số ca + Fourier; "F" = B + khí tượng POWER (2 lag/biến chọn trên 2020–2022).

### 1a. TEST 2025 (52 tuần đích, năm dịch)

| Mô hình | MAE h=1 | MAE h=2 | MAE h=4 | MAE h=8 | RMSE h=8 | MASE h=8 | bias h=8 |
|---|---|---|---|---|---|---|---|
| Naive | 5,33 | 6,23 | 8,04 | 13,94 | 18,3 | 1,30 | −0,02 |
| MA2 / MA4 / MA8 | 5,09 / 5,88 / 8,42 | 6,22 / 7,18 / 9,89 | 8,90 / 10,20 / 12,30 | 14,45 / 15,09 / 15,93 | 18,7 / 19,6 / 21,0 | 1,35 / 1,41 / 1,49 | ≈ 0 |
| Seasonal naive | 14,89 | 14,89 | 14,89 | 14,89 | 20,8 | 1,39 | −14,2 |
| Seasonal mean | 11,55 | 11,55 | 11,55 | 11,55 | 16,3 | 1,08 | −10,9 |
| Poisson GLM | **4,45** | 4,70 | 5,72 | 7,84 | 11,6 | 0,73 | −4,7 |
| **Negative Binomial** | 4,60 | 6,98 | **5,67** | **7,42** | 11,3 | **0,69** | −4,5 |
| NB + khí tượng | 4,73 | 5,43 | 6,79 | 7,42 | 11,5 | 0,69 | −6,0 |
| SARIMA-Fourier | 4,88 | 5,56 | 6,96 | 9,53 | 14,8 | 0,89 | −6,5 |
| SARIMAX + khí tượng lag 8 | 4,87 | 5,61 | 7,03 | 9,63 | 14,8 | 0,90 | −6,5 |
| Random Forest B (tuned) | 4,50 | 4,99 | 6,15 | 10,33 | 16,1 | 0,96 | −9,0 |
| Random Forest F (tuned) | 4,51 | 5,04 | 5,90 | 9,93 | 15,5 | 0,93 | −9,1 |
| XGBoost B (tuned) | 5,65 | 5,19 | 5,83 | 9,78 | 13,9 | 0,91 | −6,9 |
| XGBoost F (tuned) | 4,63 | **4,48** | 6,11 | 9,66 | 14,8 | 0,90 | −7,9 |
| LightGBM B (tuned) | 5,69 | 5,18 | 5,93 | 9,55 | 13,4 | 0,89 | −6,1 |
| LightGBM F (tuned) | 5,74 | 5,30 | 6,04 | 10,38 | 14,9 | 0,97 | −6,3 |

### 1b. DEV 2023–2024 (104 tuần, năm lặng) — cửa sổ dùng để chọn

| Mô hình | h=1 | h=2 | h=4 | h=8 |
|---|---|---|---|---|
| Naive | 2,37 | 2,30 | 2,66 | 3,47 |
| MA2 | **2,00** | 2,12 | 2,53 | 3,38 |
| Negative Binomial | 2,06 | 2,17 | 2,70 | 4,18 |
| NB + khí tượng | 2,04 | 2,09 | 2,62 | 3,31 |
| SARIMA-Fourier | 2,02 | **2,07** | 2,47 | 3,17 |
| SARIMAX + khí tượng | 2,01 | 2,07 | 2,46 | 3,19 |
| RF F (tuned) | 2,01 | 2,19 | **2,45** | **3,12** |
| RF B (tuned) | 2,04 | 2,24 | 2,52 | 3,38 |
| XGBoost F (tuned) | 2,19 | 2,32 | 2,47 | 3,45 |
| LightGBM B (tuned) | 2,16 | 2,32 | 2,67 | 3,44 |
| Seasonal mean / naive | 7,46 / 13,3 | 7,50 / 13,4 | 7,62 / 13,7 | 7,88 / 14,1 |

### 1c. EXTRA 2026 (22 tuần, TT54)

| Mô hình | h=1 | h=2 | h=4 | h=8 |
|---|---|---|---|---|
| Naive | 1,32 | 1,68 | 2,32 | 3,82 |
| SARIMA-Fourier | **1,03** | 1,22 | 1,51 | 1,95 |
| RF F (tuned) | 1,04 | **1,07** | 1,29 | 1,82 |
| XGBoost F (tuned) | 1,04 | 1,10 | **1,26** | 1,68 |
| RF B (tuned) | 1,05 | 1,09 | 1,44 | **1,45** |
| Negative Binomial | 1,19 | 1,30 | 2,11 | 2,18 |
| NB + khí tượng | 1,13 | 1,22 | 1,42 | 1,71 |

**Lựa chọn theo dev (giao thức, không nhìn test):** h=1 → MA2; h=2 → SARIMA-Fourier; h=4 → RF F; h=8 → RF F. Kết quả tương ứng trên test 2025: 5,09 / 5,56 / 5,90 / 9,93 so với naive 5,33 / 6,23 / 8,04 / 13,94 (giảm 5% / 11% / 27% / 29%). Tuy nhiên ở h=8 trên test, NB (7,42) và Poisson (7,84) tốt hơn hẳn lựa chọn theo dev (9,93) → **thứ hạng mô hình ở h=8 không ổn định giữa năm lặng và năm dịch** (xem §8).

## 2. Trả lời RQ1 — có vượt baseline không?

- h=1: cải thiện so với naive rất nhỏ ở cả ba cửa sổ (dev: 2,00 vs 2,37; test: 4,45–4,60 vs 5,33, tức 13–17%; MASE ≈ 1,25–1,6 so với naive 1 bước trong mẫu). Ở h=1, phần lớn phương sai là nhiễu đếm.
- h=2: cải thiện 10–28% trên test (tốt nhất XGBoost F 4,48; Poisson 4,70) nhưng chỉ ~10% trên dev.
- h=4: cải thiện rõ: test 5,67–6,15 vs naive 8,04 (−24…−29%); dev 2,45 vs 2,66 (−8%).
- h=8: cải thiện lớn nhất về tỷ lệ: test NB 7,42 vs naive 13,94 (−47%); dev RF F 3,12 vs 3,47 (−10%). MASE < 1 cho mọi mô hình thống kê/ML ở h ≥ 2 trên test.
- Seasonal naive và seasonal mean **thua xa** mọi mô hình khác ở mọi horizon (MAE 7–15) vì biên độ giữa các năm khác nhau quá lớn → "mùa vụ thuần" không đủ; cần thông tin trạng thái hiện tại.

Kết luận RQ1: **Có**, nhưng mức vượt tăng theo horizon: không đáng kể ở h=1, vừa phải ở h=2, rõ rệt ở h=4–8. Bằng chứng ở h=4–8 trên test 2025 dựa trên **một** mùa dịch.

## 3. Trả lời RQ2 — khí tượng có giúp không? (ablation, DM test)

Ablation với tham số mặc định, cùng tập tuần đích (`ablation_MAE_pivot`, `ablation_DM_vs_B`). Thay đổi MAE tương đối so với cấu hình B (âm = tốt hơn), DM test HAC bandwidth h−1:

| Mô hình cây | Cấu hình | dev h=1/2/4/8 (%) | test h=1/2/4/8 (%) | p < 0,05? |
|---|---|---|---|---|
| LightGBM | A (bỏ Fourier) | +1 / +4 / +9 / **+26** | 0 / −3 / +5 / +4 | dev h=8 (p=0,03) |
| | C nhiệt độ | −2 / −3 / −3 / +2 | +1 / 0 / +14 / +17 | không |
| | D mưa | −1 / −3 / −7 / −7 | −1 / −6 / −4 / −4 | không |
| | E độ ẩm | −2 / −2 / −5 / −3 | −2 / −3 / +12 / +3 | không |
| | F tất cả | 0 / −4 / −4 / +2 | +1 / +3 / +2 / +9 | không |
| | F_all (11 lag) | −2 / −2 / +1 / +6 | −14 / −7 / −8 / −4 | không (p=0,10 h=1) |
| Random Forest | D mưa | −1 / −3 / −7 / **−14** | −4 / +2 / −1 / −2 | dev h=4 (0,048), h=8 (0,027) |
| | E độ ẩm | −1 / −3 / −4 / −4 | +1 / **+5** / +1 / 0 | test h=2 (0,03, xấu đi) |
| | F tất cả | −2 / −4 / −3 / −8 | −3 / +3 / −1 / −5 | không |
| XGBoost | D mưa | 0 / −4 / −3 / −5 | −3 / −11 / −2 / −3 | không |
| | E độ ẩm | −4 / +1 / **−9** / −5 | −4 / −4 / +8 / +2 | dev h=4 (0,011) |
| | F tất cả | +2 / +2 / −2 / +3 | +3 / −4 / −7 / +10 | không |

Tổng cộng 72 phép so sánh (3 mô hình × 6 cấu hình × 4 h) trên dev và 72 trên test: **5 phép có p < 0,05**, xấp xỉ số kỳ vọng do ngẫu nhiên (0,05 × 144 ≈ 7), trong đó 1 phép theo chiều xấu đi. Không có cấu hình khí tượng nào cải thiện **nhất quán** cả dev và test ở cùng horizon. Tín hiệu nhất quán nhất là **mưa (D)**: giảm MAE 1–14% ở dev h=4–8 (RF có ý nghĩa) và 1–11% ở test cho cả ba mô hình, nhưng không đạt ý nghĩa thống kê trên test. Nhiệt độ (C) làm **xấu** rõ ở test h=4–8 với LightGBM/XGBoost (+13…+17%).

**Thí nghiệm oracle-weather** (khí tượng thực đo của tuần đích, cấu hình O — không hợp lệ vận hành): LightGBM O trên test: 5,36 / 4,92 / 5,54 / 9,80 so với B 5,69 / 5,18 / 5,93 / 9,55 → ngay cả khi *biết trước* thời tiết, MAE chỉ giảm 4–7% ở h ≤ 4 và không giảm ở h=8; dev cũng không khác (2,19 / 2,20 / 2,58 / 3,32 vs 2,16 / 2,32 / 2,67 / 3,44).

**Mô hình thống kê:** NB + khí tượng vs NB: dev −1 / −4 / −3 / **−21%** (h=8: 3,31 vs 4,18); test +3 / −22 / +20 / 0%; SARIMAX vs SARIMA: ≈ 0% mọi nơi.

Nguồn khí tượng thay thế (ERA5 cho F, CHIRPS đa giác cho D; `sensitivity_all`): LightGBM F-ERA5 test 4,81 / 4,91 / 6,69 / 9,93 vs F-POWER 5,74 / 5,30 / 6,04 / 10,38; D-CHIRPS 5,52 / 4,81 / 6,06 / **8,45** vs D-POWER 5,63 / 4,89 / 5,68 / 9,21 → thay nguồn làm MAE dao động ±10%, cùng cỡ với hiệu ứng "có/không có khí tượng" → **hiệu ứng khí tượng không tách được khỏi nhiễu chọn nguồn/lag**.

Kết luận RQ2 (trả lời câu hỏi của đề bài): **Với dữ liệu hiện có, khí tượng không cải thiện dự báo một cách có ý nghĩa thống kê ở bất kỳ horizon nào so với chỉ dùng số ca lịch sử + mùa vụ Fourier.** Có gợi ý yếu (không có ý nghĩa) rằng lượng mưa tích lũy giúp ở h=4–8 trong các năm lặng, và NB + khí tượng giảm 21% MAE h=8 trên dev. Kết quả oracle cho thấy giới hạn không nằm ở việc *không biết thời tiết tương lai* mà ở việc chuỗi 6,5 năm chỉ có 2 mùa dịch để học quan hệ khí tượng–ca. Không suy luận nhân quả từ các số này.

## 4. Trả lời RQ3 — mô hình nào phù hợp?

- **Negative Binomial GLM** (5 đặc trưng số ca log + Fourier K=2): ổn định nhất qua ba cửa sổ ở h=4–8, tốt nhất test h=4, h=8 và MASE thấp nhất (0,69), có phân phối dự báo, 12 tham số. Nhược: KDB 80% thiếu bao phủ ở h=1–2 (0,71–0,79), xu hướng dự báo thấp trong đỉnh dịch (bias −4,5 ở h=8; tại tuần đỉnh 57 ca dự báo 28 ca trước 8 tuần, 51 ca trước 4 tuần).
- **Poisson GLM**: MAE tương đương NB nhưng KDB quá hẹp (cov95 0,63–0,85) vì bỏ qua overdispersion (phương sai/trung bình = 24) → không dùng cho KDB.
- **Random Forest / XGBoost / LightGBM**: tương đương nhau (chênh < 10%, không có ý nghĩa); tốt ở h=1–4 (RF B/F 4,5 ở h=1, XGBoost F 4,48 ở h=2), **kém NB rõ ở h=8 trên test** (9,5–10,4 vs 7,4) vì bias âm lớn (−6…−9): cây không ngoại suy vượt mức đã thấy khi mùa dịch 2025 vượt các năm 2023–24. KDB conformal hiệu chuẩn tốt (cov80 0,83–0,90, cov95 0,94–1,00 ở h ≤ 4).
- **SARIMA-Fourier**: tốt nhất dev h=2, extra h=1; h=8 test 9,5; KDB cov80 0,77–0,96.
- **Chiến lược**: Direct > Recursive ở h=2–4 (LightGBM B test: direct 5,18 / 5,93 vs recursive 6,07 / 7,72, tức tích lũy sai số +17…+30%); ở h=8 recursive lại bằng/tốt hơn (9,08 vs 9,55) do chuỗi recursive "trôi về trung bình" trùng với mùa dịch suy giảm — không phải đặc tính đáng tin. Multi-output RF: tốt ở h=1–2 (4,60 / 4,43) nhưng xấu ở h=8 (11,1).
- Siêu tham số: chênh MAE dev giữa 6 tổ hợp LightGBM chỉ 2,61–3,06 → **lợi ích tuning nhỏ**, phù hợp dữ liệu nhỏ.

Kết luận RQ3: với ~150–300 mẫu/horizon và 2 mùa dịch, **NB GLM + Fourier** là mô hình xương sống; mô hình cây là bổ sung cho h ≤ 4; deep learning không được thử và không có cơ sở kỳ vọng tốt hơn.

## 5. Trả lời RQ4 — sai số và bất định theo horizon

| h | MAE test (tốt nhất) | MAE test / MAE h=1 | Độ rộng KDB 80% test (RF F / NB) | cov80 (RF F / NB) | cov95 (RF F / NB) | Độ chính xác xu hướng (RF F / NB) |
|---|---|---|---|---|---|---|
| 1 | 4,45 | 1,0 | 30 / 17 | 0,88 / 0,79 | 0,98 / 0,87 | 0,70 / 0,66 |
| 2 | 4,48 | 1,0 | 34 / 18 | 0,83 / 0,71 | 0,98 / 0,85 | 0,63 / 0,63 |
| 4 | 5,67 | 1,3 | 36 / 25 | 0,81 / 0,87 | 0,90 / 0,96 | 0,69 / 0,88 |
| 8 | 7,42 | 1,7 | 30 / 31 | 0,69 / 0,90 | 0,85 / 0,98 | 0,75 / 0,90 |

- MAE tăng gần tuyến tính theo h (dev: 2,0 → 3,1; test: 4,5 → 7,4), **không** bùng nổ; nhưng sai số ở các tuần cao (≥ P90) tăng mạnh: RF F test MAE_high 4,0 (h=1) → 32,9 (h=8); NB 5,1 → 25,9. Tức mô hình ở h=8 chủ yếu "biết mùa" chứ không biết **biên độ** mùa dịch.
- Độ rộng KDB tăng theo h cho NB (17 → 31) và SARIMA (28 → 35); conformal của cây tăng chậm hơn vì cửa sổ 104 sai số bao gồm cả năm lặng → **thiếu bao phủ ở h=8 năm dịch** (RF F cov80 0,69, cov95 0,85). NB bao phủ tốt ở h=4–8 nhưng thiếu ở h=1–2.
- Năm 2026 (lặng): mọi KDB đều bao phủ ≥ 0,82 và thường quá rộng (cov95 = 1,0).

## 6. Trả lời RQ5 — cảnh báo sớm (ngưỡng P90 của 2020–2022 = 32,4 ca/tuần)

Dev 2023–2024 không có tuần nào ≥ 32 ca → không đánh giá được. Test 2025 có 11 tuần ≥ ngưỡng, gom thành 3 "đợt" (một đợt 1 tuần đơn lẻ, đợt chính 07–09/2025, một đợt ngắn cuối 9/2025).

| Mô hình | h | Độ nhạy | Precision | F1 | Đợt phát hiện / 3 | Độ sớm so với tuần đầu vượt ngưỡng (tuần) |
|---|---|---|---|---|---|---|
| Naive | 1 / 2 / 4 / 8 | 0,73 / 0,73 / 0,64 / 0,27 | 0,73 / 0,73 / 0,64 / 0,27 | 0,73 / 0,73 / 0,64 / 0,27 | 2 / 2 / 2 / 2 | 1 / 0 / −2 / −6 (đợt chính) |
| NB | 1 / 2 / 4 / 8 | 0,73 / 0,55 / 0,73 / 0,00 | 0,89 / 0,75 / 0,80 / 0,00 | 0,80 / 0,63 / 0,76 / – | 2 / 2 / 2 / 1 | −1 / −2 / −2 / – |
| NB + khí tượng | 1 / 2 / 4 / 8 | 0,73 / 0,73 / 0,64 / 0,18 | 0,89 / 0,80 / 0,78 / 1,00 | 0,80 / 0,76 / 0,70 / 0,31 | 2 / 2 / 2 / 2 | −1 / 0 / 0 / −3 |
| LightGBM B | 1 / 2 / 4 / 8 | 0,91 / 0,91 / 0,82 / 0,36 | 0,71 / 0,83 / 0,75 / 0,44 | 0,80 / 0,87 / 0,78 / 0,40 | 3 / 2 / 2 / 2 | +1 / 0 / +1 / −3 |
| RF F | 1 / 2 / 4 / 8 | 0,91 / 0,91 / 0,64 / 0,09 | 0,77 / 0,71 / 0,70 / 0,33 | 0,83 / 0,80 / 0,67 / 0,14 | 2 / 2 / 2 / 2 | 0 / 0 / −2 / −6 |
| XGBoost F | 1 / 2 / 4 / 8 | 0,91 / 0,91 / 0,64 / 0,00 | 0,77 / 0,83 / 0,78 / 0,00 | 0,83 / 0,87 / 0,70 / – | 2 / 2 / 2 / 0 | 1 / 0 / −2 / – |

(Độ sớm dương = cảnh báo trước tuần vượt ngưỡng; âm = cảnh báo sau.) Ở h=1–2 các mô hình cây nhận diện 82–91% tuần cao với precision 0,7–0,83, cảnh báo trùng hoặc sớm 1 tuần so với lúc thực tế vượt ngưỡng; nhưng đó là "xác nhận sớm" chứ không phải cảnh báo trước nhiều tuần. Ở h=4 LightGBM B còn phát hiện 82% tuần cao; **ở h=8 không mô hình nào cảnh báo được đỉnh dịch 2025** (độ nhạy ≤ 0,36, dự báo tại đỉnh 22–34 ca so với thực tế 57). Kết luận RQ5 ở §MODEL_RECOMMENDATION.

## 7. Phân tích độ nhạy (LightGBM trừ khi ghi khác; MAE h=1/2/4/8)

| Kịch bản | dev | test 2025 | Nhận xét |
|---|---|---|---|
| Chuẩn (B) | 2,16/2,32/2,67/3,44 | 5,69/5,18/5,93/9,55 | |
| Trừ nghi trùng (B) | 2,15/2,33/2,61/3,57 | 5,61/4,78/6,28/9,48 | chênh < 7%, không đổi kết luận; NB dedup h=2 5,26 vs 6,98 (ngẫu nhiên khởi tạo MLE) |
| Loại nhãn 7–12/2021 (B / NB) | 2,04/2,23/2,56/3,87 ; NB 2,22/2,25/2,93/4,74 | 5,77/5,23/6,56/**7,56** ; NB 5,39/4,49/5,49/**7,29** | giúp h=8 năm dịch (bớt tuần 0 ca giả tạo), hại h=8 dev |
| Loại năm 2022 khỏi huấn luyện (B / F) | 2,24/2,28/2,60/3,29 | **7,78/9,11/11,08/14,63** / 8,20/9,39/12,30/15,14 | **sai số 2025 tăng 40–75%, xấp xỉ hoặc tệ hơn naive** → mùa dịch 2022 là tín hiệu học duy nhất cho biên độ 2025 |
| Cửa sổ huấn luyện 3 năm (B / F) | 2,17/2,44/2,90/3,89 | 5,26/4,85/6,05/**6,75** / 5,65/5,64/6,64/6,93 | tốt nhất test h=8 nhưng xấu nhất dev h=4–8 → không ổn định |
| Nguồn ERA5 (F) / CHIRPS (D) | 2,17/2,21/2,31/3,50 ; 2,25/2,38/2,68/3,16 | 4,81/4,91/6,69/9,93 ; 5,52/4,81/6,06/8,45 | ±10%, xem §3 |
| 1 lag/biến thay vì 2 (F) | 2,15/2,23/2,65/3,51 | 5,69/4,81/6,08/10,47 | không khác |
| Toàn bộ 11 lag (F_all) | 2,12/2,26/2,71/3,65 | 4,89/4,79/5,45/9,21 | tốt hơn F ở test, xấu hơn ở dev |
| Hệ thống TT54 (extra 2026) | – | MAE 1,0–2,2 cho mọi mô hình | không thấy đứt gãy rõ; nhưng mức ca quá thấp để kết luận |

## 8. Đánh giá tổng thể độ tin cậy của bằng chứng

- **Mạnh:** mọi mô hình có thông tin trạng thái hiện tại thắng seasonal baseline; MASE < 1 ở h ≥ 2; cây/NB giảm 25–47% MAE so với naive ở h=4–8 trong cả năm dịch 2025 và nửa đầu 2026; khí tượng không cải thiện có ý nghĩa (kết luận âm tính này nhất quán qua 3 mô hình, 2 cửa sổ, 3 nguồn khí tượng và cả oracle).
- **Yếu:** thứ hạng mô hình ở h=8 đổi giữa dev (RF F) và test (NB); chỉ có 1 mùa dịch trong test và 1 trong train → ước lượng sai số đỉnh dịch có phương sai rất lớn; coverage KDB tính trên 52 tuần phụ thuộc thời gian; không có ngày báo cáo nên sai số vận hành thực sẽ cao hơn.
- Các hình: `results/figures/05–08_forecast_h*.png`, `09_metrics_by_horizon_*.png`, `10_intervals_alerts.png`, `11_ablation_*.png`.

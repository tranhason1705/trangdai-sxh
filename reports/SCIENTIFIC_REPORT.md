# Dự báo số ca sốt xuất huyết Dengue theo tuần tại phường Trảng Dài, tỉnh Đồng Nai, bằng mô hình thống kê và học máy: kiểm định rolling-origin 2023–2026

> **ĐÍNH CHÍNH (kiểm toán 2026-11-23):** các số liệu Negative Binomial/NB+khí tượng trong tài liệu này được tính khi bộ tối ưu MLE thất bại âm thầm ở 2–12% mốc phát (hệ số = 0 → dự báo = 1,0 ca). Lỗi đã được sửa (`src/models.py`, khởi tạo Poisson + kiểm tra hội tụ) và toàn bộ GLM đã chạy lại: NB test 2025 MAE h=1/2/4/8 = 4,50 / 4,69 / 5,67 / 7,39 (trước: 4,60 / 6,98 / 5,67 / 7,42). Số liệu mô hình cây, baseline, SARIMA không đổi (tái lập đến 1e-13). Bảng chính thức: `FINAL_BACKTEST_RESULTS.md`; lựa chọn: `FINAL_MODEL_SELECTION.md`.


Báo cáo nghiên cứu (bản 0.1, 2026-11-23). Toàn bộ số liệu lấy từ các file trong `results/` và các báo cáo thành phần (DATA_AUDIT, WEATHER_DATA_REPORT, EXPERIMENT_PROTOCOL, FORECASTING_RESULTS, MODEL_RECOMMENDATION). Những gì chưa chạy hoặc là giả định được ghi rõ bằng [CHƯA CHẠY] / [GIẢ ĐỊNH].

## Tóm tắt

Chúng tôi xây dựng và kiểm định hệ thống dự báo số ca SXHD khởi bệnh theo tuần ISO cho phường Trảng Dài (mới) ở bốn thời hạn 1, 2, 4, 8 tuần, từ 3.475 ca (01/2020–13/06/2026, 337 tuần) và khí tượng lưới (NASA POWER, ERA5, CHIRPS). Với 179 mốc phát dự báo huấn luyện lại hằng tuần, mô hình hồi quy Negative Binomial với mùa vụ Fourier đạt MAE 5,67 (h=4) và 7,42 ca/tuần (h=8) trong năm dịch 2025 so với 8,04 và 13,94 của dự báo naive; Random Forest/XGBoost tương đương hoặc tốt hơn ở h=1–2 nhưng kém ở h=8. Ensemble NB + RF ổn định nhất qua ba cửa sổ đánh giá. Thêm biến khí tượng trễ không cải thiện sai số một cách có ý nghĩa thống kê ở bất kỳ thời hạn nào (Diebold–Mariano, 5/144 so sánh có p < 0,05, tương đương kỳ vọng ngẫu nhiên), và ngay cả thời tiết tương lai thực đo (thí nghiệm oracle) cũng chỉ thay đổi sai số ±5%. Khoảng dự báo conformal/NB đạt bao phủ 80–98% ở h ≤ 4 nhưng thiếu bao phủ ở h=8 trong năm dịch. Không mô hình nào dự báo được biên độ đỉnh dịch 2025 trước 8 tuần. Kết luận: dữ liệu ca bệnh cấp phường cho phép dự báo hữu ích 1–4 tuần cho điều hành, dự báo 8 tuần chỉ cho biết xu hướng mùa; bằng chứng còn giới hạn bởi việc chỉ có hai mùa dịch lớn và không có ngày báo cáo.

## 1. Giới thiệu

**Bối cảnh.** Trảng Dài là phường đông dân (ước ~105.000 người sau sáp nhập với xã Thiện Tân năm 2025) của Biên Hòa, Đồng Nai — tỉnh có gánh nặng SXHD cao nhất nhì Đông Nam Bộ (toàn tỉnh > 13.700 ca đến tháng 9/2025 theo CDC Đồng Nai). Trong 2020–06/2026 phường ghi nhận hai mùa dịch lớn: 2022 (1.376 ca, đỉnh 96 ca/tuần) và 2025 (1.036 ca, đỉnh 57 ca/tuần), xen giữa là các năm 164–308 ca.

**Nhu cầu.** Cán bộ CDC/trạm y tế cần biết trước 1–8 tuần để bố trí phun hóa chất, chiến dịch diệt lăng quăng, giường bệnh và truyền thông. Các hệ thống dự báo hiện có ở Việt Nam (D-MOSS cấp tỉnh, DART cấp quận/xã ở TP.HCM) chưa phủ địa bàn này.

**Mục tiêu và câu hỏi.** Xây dựng pipeline tái lập được, kiểm định ngoài mẫu theo thời gian, trả lời: (RQ1) số ca lịch sử có cho phép vượt baseline ở h=1,2,4,8? (RQ2) khí tượng có giúp, nhất là h=2–8? (RQ3) mô hình nào phù hợp dữ liệu nhỏ, biến động mạnh? (RQ4) sai số/bất định thay đổi thế nào theo h? (RQ5) đủ tin cậy cho CDC?

## 2. Dữ liệu

**Ca bệnh.** Workbook ẩn danh 3.475 bản ghi, hai hệ thống báo cáo (phần mềm SXH 2020–2025: 3.414 ca; TT54 2026: 61 ca), ngày khởi bệnh 01/01/2020–13/06/2026. Chuỗi tuần ISO (thứ Hai–Chủ nhật) 337 tuần, không thiếu tuần, tái lập đúng 100% sheet tổng hợp của nguồn. 13 bản ghi nghi trùng (cùng người, ≤ 14 ngày) tạo chuỗi thứ hai. Trung bình 10,3 ca/tuần, trung vị 5, max 96; phương sai/trung bình = 24 (overdispersion mạnh). 39 tuần 0 ca, tập trung 7–12/2021 (giai đoạn giãn cách COVID-19; không phân biệt được giảm thật hay giảm báo cáo). Không có ngày báo cáo/ngày nhập → không tái dựng được số ca "biết tại thời điểm phát".

**Địa giới.** Nguồn đã lọc theo địa bàn phường mới (P. Trảng Dài cũ + X. Thiện Tân cũ) cho toàn bộ 2020–2026; xã Thiện Tân chiếm 3–12% ca/năm. Từ 03/08/2025 nguồn không ghi địa bàn cũ. Ranh giới GIS: OSM relation 8392665 (37,29 km², khớp 14,46 + 22,83 km² của đề án), trọng tâm 11,0029°N 106,8829°E.

**Khí tượng.** NASA POWER (MERRA-2, 0,5°×0,625°, 2020-01-01→2026-11-19; T2M, Tmax, Tmin, RH2M, PRECTOTCORR, WS2M, T2MDEW, bức xạ); ERA5 0,25° và ERA5-Land 0,1° qua Open-Meteo (không có mưa cho ERA5-Land; CDS không truy cập được); CHIRPS v2.0 0,05° qua ClimateSERV theo điểm và trung bình đa giác phường (đến 2026-09-30). Gộp tuần: mean/max/min/sum, số ngày mưa ≥ 1 mm, ≥ 20 mm, biên độ nhiệt. Nhiệt độ/RH nhất quán giữa nguồn (r 0,84–0,92); mưa kém nhất quán (r 0,75–0,82; CHIRPS cao hơn POWER 25–40% tổng năm). Tương quan trễ (tập huấn luyện ≤ 2022): mưa cực đại ρ = 0,29 ở trễ 7 tuần; RH 0,26 ở 4 tuần; nhiệt độ âm (−0,24) ở 0–5 tuần.

**Dữ liệu véc-tơ/can thiệp.** Chỉ có 5 điểm giám sát bọ gậy tháng 1–5/2026 ở 5 khu phố khác nhau → không dựng được chuỗi; Dataset_C không tồn tại.

## 3. Phương pháp

**Đặc trưng** (tại tuần phát t, chỉ dùng thông tin ≤ t): 12 lag số ca, trung bình/tổng/SD trượt 2–8 tuần, hiệu và log-ratio; Fourier K=2 của tuần đích; khí tượng tại lag 0–12 tuần và tích lũy 2/4/8 tuần, với 2 lag/biến chọn theo |Spearman| trên 2020–2022 cho từng horizon. Cấu hình ablation A (số ca), B (A + Fourier), C/D/E (B + nhiệt độ/mưa/RH), F (B + tất cả), F_all (11 lag), O (oracle: khí tượng thực đo của tuần đích, chỉ để đo giới hạn trên).

**Mô hình.** Baseline: naive, MA2/4/8, seasonal naive, seasonal mean. Thống kê: Poisson GLM, Negative Binomial NB2 (α MLE), NB + khí tượng, SARIMA(1,0,1)+Fourier trên log1p, SARIMAX + mưa/nhiệt/RH lag 8. Học máy: Random Forest, XGBoost, LightGBM direct cho từng h trên log1p(Y); recursive LightGBM và multi-output RF để so sánh chiến lược. Deep learning không triển khai (150–300 mẫu/horizon, 2 mùa dịch). Lưới siêu tham số nhỏ (6/6/4 tổ hợp) chọn theo MAE trung bình trên dev.

**Kiểm định.** Rolling-origin expanding window, huấn luyện lại mỗi tuần, 179 mốc (02/01/2023–01/06/2026); tập huấn luyện tại t chỉ gồm cặp (X_s, Y_{s+h}) với s+h ≤ t. Cửa sổ theo tuần đích: dev 2023–2024 (chọn mô hình), test 2025 (giữ riêng), extra 2026 (TT54). Chỉ tiêu: MAE, RMSE, WAPE, MASE, bias, MAE tuần cao, sai số tại đỉnh, độ chính xác xu hướng, coverage/độ rộng KDB 80/95%; Diebold–Mariano với HAC bandwidth h−1 cho ablation; cảnh báo với ngưỡng P90 của 2020–2022 (32,4 ca). KDB: phân phối NB/Poisson; dự báo SARIMA; conformal thích nghi trên thang log từ sai số ngoài mẫu đã biết tại t (cửa sổ 104). Unit tests cho tuần ISO, lag, horizon, chống rò rỉ nhãn và khí tượng tương lai.

## 4. Kết quả

**4.1. Sai số theo mô hình và horizon (test 2025, MAE ca/tuần).** Naive 5,33 / 6,23 / 8,04 / 13,94 (h = 1/2/4/8). Poisson 4,45 / 4,70 / 5,72 / 7,84; NB 4,60 / 6,98 / 5,67 / 7,42; NB + khí tượng 4,73 / 5,43 / 6,79 / 7,42; SARIMA-Fourier 4,88 / 5,56 / 6,96 / 9,53; RF F 4,51 / 5,04 / 5,90 / 9,93; XGBoost F 4,63 / 4,48 / 6,11 / 9,66; LightGBM B 5,69 / 5,18 / 5,93 / 9,55; seasonal mean 11,55; seasonal naive 14,89. Trên dev (năm lặng) mọi mô hình nằm trong 2,0–2,7 (h ≤ 4) và 3,1–4,2 (h=8), naive 2,37–3,47. Lựa chọn theo dev: MA2 (h=1), SARIMA (h=2), RF F (h=4, 8); trên test chúng giảm 5 / 11 / 27 / 29% so với naive. Ensemble NB + RF F: test 4,46 / 5,85 / 5,52 / 8,29; dev 2,01 / 2,12 / 2,39 / 3,33 — không bao giờ xấu nhất ở bất kỳ cửa sổ/horizon nào. Theo năm: 2023–2024 mọi mô hình ≈ naive; 2025 cải thiện lớn nhất ở h=8 (NB −47%); 2026 mọi mô hình MAE 1,0–2,2.

**4.2. Giá trị của khí tượng.** Trong 144 so sánh ablation (3 mô hình cây × 6 cấu hình × 4 h × 2 cửa sổ), 5 có p < 0,05 (1 theo chiều xấu đi). Mưa (D) giảm MAE 1–14% ở dev h=4–8 (RF có ý nghĩa) và 1–11% ở test (không ý nghĩa); nhiệt độ (C) làm xấu 13–17% ở test h=4–8 với LightGBM/XGBoost; F không khác B. NB + khí tượng giảm 21% ở dev h=8 nhưng không ở test. Thay nguồn ERA5/CHIRPS làm MAE dao động ±10% — cùng cỡ hiệu ứng có/không khí tượng. Oracle-weather (LightGBM O) chỉ giảm 4–7% ở h ≤ 4 và không ở h=8. Trả lời RQ2: **không có bằng chứng khí tượng cải thiện đáng kể ở bất kỳ horizon nào** với dữ liệu hiện có.

**4.3. Mùa dịch.** Tại tuần đỉnh 2025 (57 ca): NB dự báo 51 (h=1), 51 (h=4), 28 (h=8); RF F 47, 57, 34; naive 49, 56, 34. Loại năm 2022 khỏi huấn luyện làm MAE 2025 tăng 40–75% (LightGBM B h=8: 14,6 ≈ naive). Dev-chọn RF F nhưng test-tốt NB ở h=8 → thứ hạng phụ thuộc năm lặng/năm dịch.

**4.4. Khoảng dự báo.** Test 2025, cov80/cov95: RF F 0,88/0,98 (h=1), 0,81/0,90 (h=4), 0,69/0,85 (h=8); NB 0,79/0,87, 0,87/0,96, 0,90/0,98; Poisson 0,65/0,85 → 0,54/0,63 (quá hẹp); ensemble 0,90–0,92 / 0,96–1,0. Độ rộng KDB 80% tăng theo h với NB (17 → 31 ca) và SARIMA (28 → 35). Năm 2026 lặng: mọi KDB bao phủ ≥ 0,82.

**4.5. Cảnh báo.** Dev không có tuần ≥ 32 ca. Test: 11 tuần cao, 3 đợt. h=1–2: cây đạt độ nhạy 0,91, precision 0,71–0,83, cảnh báo cùng tuần hoặc sớm 1 tuần. h=4: LightGBM B độ nhạy 0,82, NB 0,73. h=8: độ nhạy ≤ 0,36 — không mô hình nào cảnh báo được đỉnh.

**4.6. Độ nhạy.** Trừ nghi trùng: chênh < 7%. Loại 7–12/2021: giúp h=8 năm dịch (LightGBM 7,56, NB 7,29), hại h=8 dev. Cửa sổ 3 năm: test h=8 tốt nhất (6,75) nhưng dev xấu nhất. 1 hay 2 hay 11 lag khí tượng: không đổi kết luận. Recursive tích lũy +17…+30% sai số ở h=2–4 so với direct. Multi-output RF tốt h=1–2, xấu h=8.

## 5. Thảo luận

**Mô hình phù hợp quy mô Trảng Dài.** Với ~300 mẫu và hai mùa dịch, mô hình đếm NB có mùa vụ là lựa chọn mạnh và ổn định nhất ở h=4–8, phù hợp với kết quả ở Bà Rịa–Vũng Tàu (NB > SARIMAX/XGBoost/LSTM). Mô hình cây cạnh tranh ở h=1–4 và cho KDB conformal hiệu chuẩn tốt, nhưng không ngoại suy vượt mức đã thấy nên bias âm lớn trong mùa dịch ở h=8. Ensemble đơn giản hai mô hình khắc phục phần lớn nhược điểm của mỗi bên.

**Có dự báo hiệu quả 4–8 tuần không?** Có theo nghĩa giảm 25–47% sai số so với naive và MASE < 1, chủ yếu nhờ nắm được pha mùa; không theo nghĩa dự báo biên độ bùng phát: sai số ở các tuần cao tăng 6–8 lần từ h=1 lên h=8, và ở h=8 dự báo tại đỉnh chỉ bằng một nửa thực tế.

**Khi nào tốt, khi nào thất bại.** Tốt: giai đoạn lặng, giai đoạn suy giảm sau đỉnh, h ≤ 4 khi dịch đã khởi phát. Thất bại: khởi phát mùa dịch có biên độ khác lịch sử (6–7/2025 ở h=8), tuần 0 ca liên tiếp (2021), và khi dữ liệu huấn luyện thiếu mùa dịch lớn (loại 2022 → ≈ naive). Khí tượng không bù được những thất bại này; kết quả oracle cho thấy giới hạn là số mùa dịch quan sát được, không phải thông tin thời tiết — nhất quán với bằng chứng ngược trong tài liệu (Mexico; thách thức Peru/Puerto Rico).

**Ứng dụng cho CDC.** Dùng được ngay cho theo dõi và huy động 1–4 tuần (dashboard nguyên mẫu `results/dashboard.html`); 8 tuần dùng cho lập kế hoạch theo kịch bản với KDB rộng. Chưa đủ điều kiện làm cảnh báo sớm 8 tuần.

**Dữ liệu cần bổ sung.** Ngày báo cáo/nhập (bắt buộc để đánh giá vận hành và nowcast); số ca sau 13/06/2026; giám sát véc-tơ cố định điểm ≥ 3 năm; dữ liệu can thiệp; số ca phường lân cận; type huyết thanh. Dự báo thời tiết phát hành chỉ có giá trị sau khi khí tượng quan trắc cho thấy tín hiệu — hiện chưa.

**Giới hạn phương pháp.** Chuỗi đã hoàn thiện (sai số thực tế cao hơn); test chỉ một mùa dịch; 144 phép so sánh ablation làm tăng dương tính giả; coverage tính trên 52 tuần phụ thuộc; khí tượng lưới thô so với diện tích phường; chưa thử deep learning và CatBoost; lưới siêu tham số nhỏ.

## 6. Kết luận

- **Khuyến nghị theo horizon** (chi tiết MODEL_RECOMMENDATION.md): h=1 NB (hoặc MA2) với KDB conformal; h=2 XGBoost F / SARIMA-Fourier; h=4 ensemble NB + RF F; h=8 NB (ensemble NB + RF F là lựa chọn ổn định thứ hai). Phiên bản vận hành hiện dùng lựa chọn theo giao thức dev (MA2, SARIMA, RF F, RF F) và sẽ được đổi sang ensemble sau một vòng kiểm định prospective.
- **Giới hạn bằng chứng:** 2 mùa dịch, 1 mùa dịch test; không ngày báo cáo; kết luận "khí tượng không giúp" là kết luận âm tính trên dữ liệu nhỏ, không phải bằng chứng khí hậu không liên quan.
- **Điều kiện triển khai:** cập nhật ca ≤ 7 ngày kèm ngày báo cáo; chạy và lưu dự báo hằng tuần (prospective) ít nhất một mùa dịch; ngưỡng cảnh báo theo quy trình CDC; đào tạo đọc KDB; giữ pipeline độc lập với nguồn khí tượng.

Không đưa ra tuyên bố về tính mới; đây là nghiên cứu ứng dụng một địa bàn với pipeline và kết quả có thể tái lập (REPRODUCIBILITY.md).

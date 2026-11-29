# MODEL_RECOMMENDATION.md — Khuyến nghị mô hình và điều kiện triển khai

> **ĐÍNH CHÍNH (kiểm toán 2026-11-23):** các số liệu Negative Binomial/NB+khí tượng trong tài liệu này được tính khi bộ tối ưu MLE thất bại âm thầm ở 2–12% mốc phát (hệ số = 0 → dự báo = 1,0 ca). Lỗi đã được sửa (`src/models.py`, khởi tạo Poisson + kiểm tra hội tụ) và toàn bộ GLM đã chạy lại: NB test 2025 MAE h=1/2/4/8 = 4,50 / 4,69 / 5,67 / 7,39 (trước: 4,60 / 6,98 / 5,67 / 7,42). Số liệu mô hình cây, baseline, SARIMA không đổi (tái lập đến 1e-13). Bảng chính thức: `FINAL_BACKTEST_RESULTS.md`; lựa chọn: `FINAL_MODEL_SELECTION.md`.


Ngày: 2026-11-23. Căn cứ: FORECASTING_RESULTS.md (đã chạy). Phân biệt: **[ĐÃ KIỂM ĐỊNH]** = có số liệu rolling-origin; **[ĐỀ XUẤT]** = suy luận từ kết quả, chưa chạy; **[CHƯA CÓ]** = dữ liệu/điều kiện còn thiếu.

## 1. Mô hình khuyến nghị theo horizon

| h | Theo giao thức (chọn trên dev 2023–24) [ĐÃ KIỂM ĐỊNH] | MAE test 2025 / naive | Khuyến nghị vận hành [ĐỀ XUẤT] | Lý do |
|---|---|---|---|---|
| 1 | MA2 (trung bình 2 tuần) | 5,09 / 5,33 | **NB GLM** làm trung tâm, KDB lấy từ conformal của RF (hoặc trung bình NB và RF B) | Ở h=1 mọi mô hình ≈ naive; NB cho phân phối, RF cho KDB hiệu chuẩn tốt hơn (cov80 0,88 vs 0,79) |
| 2 | SARIMA-Fourier | 5,56 / 6,23 | **XGBoost F hoặc RF B** (test 4,48–4,99) kết hợp NB_wx; SARIMA là lựa chọn giao thức | SARIMA ổn định cả 3 cửa sổ; cây tốt hơn trong năm dịch |
| 4 | RF F (tuned) | 5,90 / 8,04 | **RF F** + **NB** (trung bình đơn giản) | RF F tốt nhất dev và thứ 2 test; NB tốt nhất test (5,67); cả hai giảm ≥ 25% so với naive |
| 8 | RF F (tuned) | 9,93 / 13,94 | **NB GLM** (test 7,42, MASE 0,69, cov80 0,90) hoặc NB + mưa; RF F chỉ như thành phần ensemble | Cây bias −9 ca trong mùa dịch; NB ổn định hơn qua năm dịch và năm lặng |

Phiên bản vận hành hiện tại (`src/forecast.py`, `configs/deployment.yaml` nếu có) **dùng lựa chọn theo giao thức** để không "nhìn test"; bảng khuyến nghị vận hành là đề xuất cho vòng kiểm định tiếp theo, cần xác nhận bằng mùa dịch 2026–2027 trước khi đổi.

**Ensemble NB + RF F (trung bình điểm, KDB = hợp hai khoảng) [ĐÃ KIỂM ĐỊNH, tính từ dự báo đã lưu, `results/metrics/ensemble_nb_rfF.csv`]:**

| Cửa sổ | MAE h=1 / 2 / 4 / 8 | So với thành viên tốt nhất | cov80 / cov95 h=8 |
|---|---|---|---|
| dev 2023–24 | 2,01 / 2,12 / 2,39 / 3,33 | tốt nhất ở h=1,2,4; h=8 kém RF F (3,12) | 0,94 / 1,00 |
| test 2025 | 4,46 / 5,85 / 5,52 / 8,29 | tốt nhất ở h=1,4; h=8 kém NB (7,42) nhưng hơn RF F (9,93) | 0,92 / 1,00 |
| extra 2026 | 1,02 / 1,13 / 1,54 / 1,83 | tốt nhất h=1,2 | 1,00 / 1,00 |

Ensemble ổn định hơn từng thành viên qua cả ba cửa sổ (không bao giờ là mô hình xấu nhất), đổi lại KDB hơi rộng (cov95 ≈ 1,0). Đây là lựa chọn được khuyến nghị cho vòng vận hành thử nghiệm; chưa có trong `forecast.py` (cần thêm chế độ ensemble, việc nhỏ).

## 2. Trả lời RQ5 — có đủ tin cậy để CDC dùng không?

- **Theo dõi và chuẩn bị nguồn lực 1–4 tuần: Có, ở mức hỗ trợ.** Dự báo h=1–4 giảm 15–30% sai số so với naive trong năm dịch, nhận diện 82–91% tuần cao với precision 0,7–0,83 (h=1–2); KDB 80/95% của cây hiệu chuẩn tốt ở h ≤ 4. Dùng được để quyết định mức huy động tuần tới và xác nhận sớm khi dịch vượt ngưỡng.
- **Cảnh báo sớm 8 tuần: Chưa.** Không mô hình nào dự báo được biên độ đỉnh 2025 trước 8 tuần (dự báo 22–34 so với 57 ca; độ nhạy ≤ 0,36). Ở h=8 mô hình chỉ cho biết *mùa* (xu hướng đúng 75–90%) và dải khả dĩ rộng (KDB 80% ≈ 30 ca). Giá trị h=8 nằm ở việc loại trừ kịch bản "không có mùa dịch" và lập kế hoạch mua sắm, không ở con số điểm.
- Bằng chứng dựa trên 1 mùa dịch test; cần ít nhất một mùa dịch nữa được dự báo **prospective** (phát và lưu dự báo hằng tuần trước khi biết kết quả) để kết luận.

## 3. Điều kiện cần để triển khai thực tế

1. **Số ca theo tuần cập nhật ≤ 7 ngày** sau khi tuần kết thúc, kèm **ngày báo cáo/ngày nhập** để (a) hiệu chỉnh trễ báo cáo (nowcasting) và (b) kiểm định lại với số "biết tại thời điểm phát" — hiện là giới hạn lớn nhất [CHƯA CÓ].
2. Thống nhất định nghĩa ca (lâm sàng + xác định) và phạm vi địa bàn qua TT54; theo dõi đứt gãy sau 2026.
3. Khí tượng: giữ NASA POWER (độ trễ 3 ngày, miễn phí) nhưng **không phụ thuộc** — mô hình khuyến nghị (NB, RF B) chạy được không cần khí tượng.
4. Chạy pipeline hằng tuần (thứ Hai) với `forecast_dengue(issue_date)`; lưu mọi dự báo để tích lũy sai số conformal và đánh giá prospective; cập nhật `results/forecasts` bằng `run_experiments.py` mỗi quý.
5. Ngưỡng cảnh báo: dùng ngưỡng của quy trình giám sát hiện hành của CDC thay cho P90 2020–2022 (32 ca) nếu có; không tối ưu trên dữ liệu kiểm định.
6. Người dùng cần được đào tạo đọc KDB (không chỉ dự báo điểm) và hiểu rằng dự báo 8 tuần không nắm bắt được biên độ bùng phát.

## 4. Dữ liệu bổ sung cần thiết (ưu tiên giảm dần)

| Dữ liệu | Hiện trạng | Kỳ vọng tác động |
|---|---|---|
| Ngày báo cáo/nhập hệ thống cho từng ca | [CHƯA CÓ] | Bắt buộc để đánh giá vận hành thực; cho phép nowcast |
| Số ca 2026 sau 13/06 và các năm tiếp theo | [CHƯA CÓ] | Thêm mùa dịch → giảm phương sai ước lượng sai số đỉnh |
| Giám sát véc-tơ BI/HI/CI hằng tháng 2020–2026, cố định điểm | chỉ 5 điểm 2026 [CHƯA ĐỦ] | Có thể giúp h=2–4 ở quy mô phường; cần ≥ 3 năm |
| Can thiệp (phun hóa chất, chiến dịch diệt lăng quăng, ngày và địa bàn) | [CHƯA CÓ] | Giải thích sụt giảm sau đỉnh; tránh mô hình học nhầm |
| Dân số theo năm (phường mới) | dự thảo 2025: ~105.000 | Chuẩn hóa tỷ lệ mắc nếu mở rộng ra nhiều phường |
| Số ca các phường lân cận / toàn Biên Hòa | [CHƯA CÓ] | Tín hiệu lan truyền không gian — nhiều nghiên cứu cho thấy hữu ích hơn khí tượng ở quy mô nhỏ |
| Type huyết thanh | [CHƯA CÓ] | Giải thích biên độ mùa dịch (đổi type) |
| Dự báo thời tiết phát hành (S2S) | [CHƯA CÓ] | Chỉ có giá trị nếu khí tượng quan trắc đã cho thấy tín hiệu — hiện chưa |

## 5. Giới hạn bằng chứng (tóm tắt)

- 337 tuần, 2 mùa dịch; test = 1 mùa dịch; dev = 2 năm lặng → thứ hạng ở h=8 không ổn định.
- Chuỗi đã hoàn thiện, không có trễ báo cáo → sai số vận hành thực cao hơn.
- Khí tượng lưới (ô 55 km với POWER) không phải quan trắc tại phường; mưa lệch 25–40% giữa nguồn.
- Không có dữ liệu véc-tơ/can thiệp → Dataset_C không tồn tại; ablation G không chạy.
- Deep learning không thử (thiếu dữ liệu để đánh giá tin cậy); CatBoost không thử.
- Không có tuyên bố về tính mới; đây là nghiên cứu ứng dụng một địa bàn.

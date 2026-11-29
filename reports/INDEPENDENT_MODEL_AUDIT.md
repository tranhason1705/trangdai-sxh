# INDEPENDENT_MODEL_AUDIT.md — Kiểm toán mã nguồn, kết quả và tính nhất quán (2026-11-23)

Phạm vi: toàn bộ `src/`, `configs/`, `data/processed/`, `results/`, `logs/`, 7 báo cáo trước kiểm toán. Phương pháp: đọc mã + **chạy kiểm tra thực nghiệm** (`src/audit_leakage.py`, `src/audit_stability.py`, `src/asof_delay_simulation.py`, `src/final_evaluation.py`), chạy lại các thí nghiệm bị ảnh hưởng, đối chiếu số liệu. Ký hiệu: **[LỖI – ĐÃ SỬA]**, **[LỖI NHỎ – ĐÃ SỬA]**, **[XÁC NHẬN ĐÚNG]**, **[HẠN CHẾ – GHI NHẬN]**.

## 1. Tóm tắt phát hiện

| # | Phát hiện | Mức | Tác động | Xử lý |
|---|---|---|---|---|
| A1 | `CountGLM.fit` dùng `NegativeBinomial.fit_regularized` không kiểm tra hội tụ; ở 2–12% mốc phát (tới 21/179) bộ tối ưu trả về mọi hệ số = 0 → dự báo = e⁰ = 1,0 ca kể cả khi tuần trước có 53 ca | **[LỖI – ĐÃ SỬA]** | MAE NB h=2 test bị thổi từ 4,69 lên 6,98; các bảng NB trong FORECASTING_RESULTS/SCIENTIFIC_REPORT/MODEL_RECOMMENDATION sai; giải thích hoàn toàn "NB h=2 thay đổi mạnh khi loại nghi trùng" (chạy dedup ngẫu nhiên không rơi vào lỗi) | Viết lại bộ ước lượng: Poisson IRLS → khởi tạo; NB2 MLE Newton (dự phòng BFGS, Nelder–Mead) với kiểm tra `converged`, α > 0, hệ số không suy biến; dự phòng cuối GLM-NB với α moment. Ghi `fit_method/converged/alpha/llf` vào mọi dòng dự báo. Chạy lại GLM + 4 phân tích độ nhạy NB: **179/179 hội tụ (Newton) ở 28/28 cấu hình**, 0 dự báo = 1,0 |
| A2 | Tuần chưa hoàn chỉnh (08/06/2026, 6 ngày, 2 ca) vẫn có giá trị trong `weekly_master` và lọt vào cột `y_true` của file dự báo (phát hiện bởi kiểm tra 3 của `audit_leakage.py`) | **[LỖI NHỎ – ĐÃ SỬA]** | Không ảnh hưởng chỉ tiêu nào (cửa sổ đánh giá kết thúc 07/06/2026; không dùng làm nhãn huấn luyện vì mốc phát cuối là 01/06) | `load_master` đặt NaN cho tuần `week_complete = False` |
| A3 | `forecast.py` không xử lý nhãn SARIMA và ensemble; horizon 3, 5, 6, 7 dùng mô hình khác với horizon chuẩn kề; KDB có biên dưới âm | **[LỖI NHỎ – ĐÃ SỬA]** | Chỉ ảnh hưởng dự báo vận hành (không ảnh hưởng backtest) | Thêm nhánh SARIMA và ensemble; horizon trung gian kế thừa mô hình của horizon chuẩn gần nhất; clip ≥ 0; sai số conformal cho h trung gian mượn của horizon chuẩn lớn hơn (ghi rõ trong `interval_method`) |
| A4 | `evaluate.load_forecasts` đọc cả file dự báo vận hành (cấu trúc khác) → `make_results` lỗi sau khi có `operational_forecast_*.csv` | **[LỖI NHỎ – ĐÃ SỬA]** | Pipeline tổng hợp bị gãy sau lần phát dự báo đầu | Chỉ nạp file `*__h*.csv` |
| A5 | Lựa chọn mô hình theo dev (2 năm lặng) không chuyển sang năm dịch: 4/4 mô hình dev-best có KTC 90% mức cải thiện so với naive chứa 0 trên test 2025 | **[HẠN CHẾ – GHI NHẬN]** | Báo cáo trước ghi "giảm 5/11/27/29% so với naive" cho các mô hình được chọn mà không nêu bất định; nay bổ sung KTC bootstrap và DM test | FINAL_BACKTEST_RESULTS §2; quy tắc chọn V1 bổ sung tiêu chí bao phủ và nhất quán (FINAL_MODEL_SELECTION) |
| A6 | Ensemble NB + RF F được đề xuất sau khi xem test 2025 | **[HẠN CHẾ – GHI NHẬN]** | Test 2025 không còn là kiểm định độc lập cho ensemble | Gắn nhãn "hậu nghiệm"; bổ sung bằng chứng chỉ từ dev (DM vs dev-best, p ≥ 0,35 mọi h); yêu cầu kiểm định prospective |
| A7 | Khí tượng lag 0 (tuần t) được dùng làm đặc trưng; POWER có độ trễ ~3 ngày nên nếu phát dự báo sáng thứ Hai thì tuần t chưa đủ | **[HẠN CHẾ – GHI NHẬN]** | Ảnh hưởng các cấu hình C–F, GLM_WX khi vận hành | Kịch bản `wxlag1` trong mô phỏng as-of; V1 mặc định không phụ thuộc khí tượng ngoài thành viên RF F (có dự phòng NB) |

## 2. Kiểm tra đặc trưng (Nhiệm vụ 1.1) — [XÁC NHẬN ĐÚNG]

Đọc `features.py`: `cases_lag_k = y.shift(k−1)` (lag_1 = Y_t), rolling/std/diff chỉ dùng cửa sổ kết thúc tại t; Fourier của tuần đích là hàm xác định của lịch; khí tượng `shift(L)`, L ∈ {0,…,12} ≥ 0; rolling khí tượng kết thúc tại t hoặc dịch thêm 4/8 tuần; biến bất thường (tắt mặc định) dùng khí hậu các năm trước với khoảng đệm 26 tuần; chọn lag khí tượng chỉ dùng nhãn ≤ 2022-12-31 (`select_weather_lags`). Oracle (`orc_*`) dùng `shift(L − h)` âm — tương lai — chỉ trong cấu hình `O`, được tách thí nghiệm riêng và bị unit test cấm trong cấu hình vận hành. Số cột: A 28, B 32, F 68, F_all 140; GLM 9, GLM_WX 12. Không có mã năm, không có biến "tuần trong năm" dạng số trong mô hình cây.

## 3. Kiểm tra rò rỉ (Nhiệm vụ 1.2) — [XÁC NHẬN ĐÚNG] bằng thực nghiệm

`src/audit_leakage.py` (kết quả `results/metrics/leakage_audit.json`):
- Kiểm tra 1 (cắt tương lai): tại 4 mốc (06/2023, 10/2024, 07/2025, 08/2025) × h = 1, 4, 8 × 5 mô hình (naive, NB, LightGBM B, LightGBM F, RF F), dự báo từ dữ liệu đầy đủ và từ dữ liệu **đã cắt bỏ mọi tuần sau t** (cả ca bệnh lẫn khí tượng) chênh lệch tuyệt đối tối đa = **0,0**.
- Kiểm tra 2 (nhiễu tương lai): thay số ca và khí tượng sau t bằng số ngẫu nhiên → 140 cột đặc trưng tại mọi mốc ≤ t không đổi (max |Δ| = 0).
- Kiểm tra 3: 332 file dự báo: `target_week = issue_week + h` đúng 100%; `n_train` không bao giờ vượt số nhãn đã quan sát tại t; phát hiện A2 (đã sửa).
- Kiểm tra 4: chọn lag khí tượng bất biến khi thay dữ liệu sau 2022.
- Rò rỉ loại 4 (tuning): `tuned_selection_dev.json` chỉ dùng cửa sổ dev; test không tham gia. Rò rỉ loại 5 (trễ báo cáo): không có ngày báo cáo → xem LEAKAGE_AND_ASOF_AUDIT.md.

## 4. Rolling-origin và phân chia tập (Nhiệm vụ 1.3–1.4) — [XÁC NHẬN ĐÚNG]

`_train_mask`: nhãn Y_{s+h} chỉ khi s + h ≤ t; với h = 8 mẫu huấn luyện cuối là s = t − 8 (unit test `test_train_mask_excludes_unobserved_labels`). Mốc phát: 179 tuần hoàn chỉnh 02/01/2023–01/06/2026; mọi mô hình huấn luyện lại tại mỗi mốc (`n_train` tăng đúng 1/tuần: 143 → 321 ở h = 1). Tập huấn luyện ban đầu (mốc đầu, h = 1): nhãn 23/03/2020–02/01/2023 (143 mẫu sau khi bỏ 12 tuần lag). Dev = tuần đích 2023–2024 (h=1: 104; h=8: 97 vì mốc đầu + 8 tuần); test = 2025 (52); extra = 2026 đến 07/06 (22). Không tuần nào thuộc hai cửa sổ. Baseline được đánh giá trên cùng tập mốc/tuần đích (giao các chỉ số trước khi tính DM/bootstrap).

## 5. Chạy lại và tái lập MAE (Nhiệm vụ 1.5–1.6)

| Nhóm | Cách kiểm | Kết quả |
|---|---|---|
| Baseline, SARIMA, cây (RF F p3, LightGBM B p0, XGBoost F p4) | chạy lại cùng seed, so từng dự báo (`stability_reproducibility.csv`) | max |Δ dự báo| = 6×10⁻¹⁴ … 7×10⁻¹⁵; MAE test trùng đến 3 chữ số với FORECASTING_RESULTS.md |
| GLM (Poisson, NB, NB_wx) | chạy lại sau sửa A1 | NB test 4,50/4,69/5,67/7,39 (cũ 4,60/6,98/5,67/7,42); NB_wx 4,73/5,43/6,72/7,52 (cũ 4,73/5,43/6,79/7,42); Poisson không đổi (IRLS); dev NB 2,10/2,17/2,63/4,01 (cũ 2,06/2,17/2,70/4,18) |
| Độ nhạy NB | chạy lại | dedup NB 4,49/4,70/5,70/7,38 (cũ 4,59/5,26/5,77/8,90) → chênh với NB gốc < 1%: **không còn hiện tượng "nhạy với nghi trùng"** |
| Ensemble | tính lại từ file mới | test 4,42/4,71/5,52/8,28 (cũ 4,46/5,85/5,52/8,29) |

Mọi số liệu MAE của mô hình cây, baseline, SARIMA trong FORECASTING_RESULTS.md **tái lập được chính xác**; số liệu NB/NB_wx không tái lập được vì lỗi A1 và đã được thay thế (đính chính đầu mỗi báo cáo cũ).

## 6. Nhất quán giữa các báo cáo (Nhiệm vụ 1.7)

- Số ca, tuần, mốc địa giới, nguồn khí tượng: nhất quán giữa DATA_AUDIT, WEATHER_DATA_REPORT, SCIENTIFIC_REPORT (đối chiếu `audit_summary.json`, `weather_quality.json`).
- Không nhất quán đã sửa: (i) NB h=2 test "6,98" và lời giải thích "ngẫu nhiên khởi tạo MLE" trong FORECASTING_RESULTS §7 — sai, nguyên nhân thật là A1; (ii) MODEL_RECOMMENDATION khuyến nghị "NB cho h=8" dựa trên test — nay gắn nhãn hậu nghiệm; (iii) RESEARCH_REPORT dòng SOTA ghi NB 5,67/7,42 — giữ (7,39 sau sửa, chênh không đáng kể) và thêm chú thích; (iv) SCIENTIFIC_REPORT tóm tắt ghi "NB 5,67 (h=4), 7,42 (h=8)" — đính chính 7,39.
- Hình 05–11 được vẽ lại bởi `make_results.py` sau khi chạy lại GLM (mô hình được chọn theo dev ở h=4 đổi từ RF F sang NB_wx).

## 7. Những gì kiểm toán không thể xác nhận

- Tính đúng của dữ liệu nguồn (ngày khởi bệnh 2020–2025 là cột "NgayKB" giả định) và việc gán ca vào phường.
- Hiệu năng vận hành thực khi có trễ báo cáo (chỉ có mô phỏng kịch bản).
- Khả năng tổng quát hóa ngoài hai mùa dịch đã quan sát.

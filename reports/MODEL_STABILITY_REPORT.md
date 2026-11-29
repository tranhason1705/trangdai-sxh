# MODEL_STABILITY_REPORT.md — Độ ổn định các mô hình (2026-11-23)

Mã: `src/audit_stability.py` (phần glm, sarima, seeds, repro, overfit). Kết quả: `results/metrics/stability_*.csv`. Tất cả **đã chạy**.

## 1. Hội tụ thuật toán tối ưu

| Mô hình | Trước kiểm toán | Sau sửa (A1) | Bằng chứng |
|---|---|---|---|
| Negative Binomial (NB2 MLE) | `fit_regularized` không kiểm tra hội tụ: 3/179 (h=1), 13/179 (h=2), 8/179 (h=4), 10/179 (h=8) mốc có hệ số = 0 → dự báo = 1,0; NB_wx h=4: 21/179; dedup h=8: 21/179 | Khởi tạo từ Poisson IRLS + α moment, Newton với kiểm tra `converged`; **179/179 hội tụ bằng Newton ở 28/28 cấu hình**, không cần dự phòng BFGS/GLM-NB; 0 dự báo suy biến | `stability_glm_convergence.csv`; cột `fit_*` trong mọi file NB |
| Poisson GLM (IRLS) | hội tụ 100% | không đổi | như trên |
| SARIMA(1,0,1)+Fourier | — | hội tụ 45/45 mốc kiểm tra (mỗi 4 tuần); `enforce_stationarity=False` nhưng ar.L1 ∈ [0,954; 0,965] < 1 | `stability_sarima_params.csv` |
| RF / XGBoost / LightGBM | không áp dụng (không có bước tối ưu lặp) | — | — |

## 2. Ổn định tham số theo thời gian (expanding window)

**NB, h=4, cấu hình GLM (chuẩn hóa z-score), 23 mốc cách 8 tuần 2023-01 → 2026-05** (`stability_nb_coef_trajectory_h4.csv`):

| Tham số | 2023-01 | 2024-01 | 2025-01 | 2025-08 (giữa mùa dịch) | 2026-05 |
|---|---|---|---|---|---|
| α (overdispersion) | 0,377 | 0,335 | 0,316 | 0,288 | 0,246 |
| hệ số log(1+Y_t) | 1,01 | 0,63 | 0,67 | 0,61 | 0,59 |
| hệ số log(1+MA4) | −2,59 | −1,82 | −1,66 | −0,96 | −1,29 |
| cos (mùa, k=1) | −0,142 | −0,141 | −0,154 | −0,196 | −0,203 |

α giảm đều khi thêm dữ liệu (mô hình giải thích được nhiều phương sai hơn); hệ số lag 1 ổn định (0,59–0,69 sau 2023-08); hệ số MA4 dao động mạnh nhất (−2,6 → −1,0) — đây là tham số "mean reversion", thay đổi khi mùa dịch 2025 vào mẫu. Không có bước nhảy đột ngột ngoài kỳ 2025-06 → 2025-10 (mùa dịch). Dấu hệ số không đổi.

**SARIMA** (45 mốc): intercept 0,057–0,076; ar.L1 0,954–0,965 (SD 0,003); ma.L1 −0,49…−0,36; σ² 0,26–0,30; hệ số Fourier k=1 (x1) −0,58…−0,23 — ổn định, trừ x1 trôi theo mùa dịch 2025.

**α của NB theo horizon** (median qua 179 mốc): h=1 0,075; h=2 0,142; h=4 0,338; h=8 0,792 — overdispersion tăng theo h như kỳ vọng; khoảng [min, max] hẹp (ví dụ h=8: 0,57–0,93).

## 3. Ảnh hưởng giá trị khởi tạo / seed

- **GLM**: khởi tạo cố định (Poisson IRLS, tất định) → kết quả tất định; trước sửa, khởi tạo mặc định của statsmodels là nguyên nhân thất bại.
- **SARIMA**: khởi tạo mặc định statsmodels, hội tụ 100%, llf đơn điệu theo số quan sát.
- **Mô hình cây**, 5 seed (1–5) × cấu hình đã chọn, rolling-origin đầy đủ 179 mốc (`stability_seeds_summary.csv`):

| Mô hình | Cửa sổ | h=1 MAE (SD, CV%) | h=4 | h=8 |
|---|---|---|---|---|
| RF F (tuned) | dev | 2,03 (0,020; 1,0%) | 2,41 (0,031; 1,3%) | 3,16 (0,049; 1,5%) |
| | test | 4,53 (0,048; 1,1%) | 5,99 (0,055; 0,9%) | 9,87 (0,252; 2,6%) |
| RF B (tuned) | dev | 2,06 (0,014; 0,7%) | 2,54 (0,042; 1,7%) | 3,36 (0,050; 1,5%) |
| | test | 4,57 (0,039; 0,9%) | 6,05 (0,128; 2,1%) | 10,12 (0,161; 1,6%) |
| XGBoost F (tuned) | dev | 2,20 (0,035; 1,6%) | 2,53 (0,018; 0,7%) | 3,42 (0,085; 2,5%) |
| | test | 4,78 (0,106; 2,2%) | 6,09 (0,132; 2,2%) | 9,67 (0,109; 1,1%) |
| LightGBM B (tuned) | dev | 2,17 (0,019; 0,9%) | 2,67 (0,036; 1,4%) | 3,51 (0,075; 2,1%) |
| | test | 5,68 (0,073; 1,3%) | 5,98 (0,177; 3,0%) | 9,61 (0,121; 1,3%) |

Biến thiên do seed (CV 0,7–3,0%, SD ≤ 0,25 ca) **nhỏ hơn một bậc** so với khác biệt giữa mô hình ở h=8 test (NB 7,39 vs cây 9,6–10,1) và so với KTC bootstrap của mức cải thiện. Thứ hạng mô hình không đổi theo seed.

## 4. Khả năng tái lập

Chạy lại cùng seed: RF F p3, LightGBM B p0, XGBoost F p4 ở h=1 và h=8 — sai lệch tối đa giữa hai lần chạy 6×10⁻¹⁴ (RF), 7×10⁻¹⁵ (LightGBM) (`stability_reproducibility.csv`); MAE test trùng đến 6 chữ số. GLM/SARIMA tất định. Môi trường ghi ở REPRODUCIBILITY.md.

## 5. Overfitting (`stability_overfit.csv`, MAE 26 tuần ngoài mẫu / MAE trong mẫu)

| Mô hình | h | Gốc 2023-12 (ra: năm lặng) | Gốc 2024-12 (ra: đầu mùa dịch 2025) | Gốc 2025-06 (ra: đỉnh dịch) |
|---|---|---|---|---|
| NB | 1 / 4 / 8 | 0,51 / 0,36 / 0,43 | 1,54 / 1,80 / 2,06 | 1,52 / 1,16 / 0,63 |
| RF F | 1 / 4 / 8 | 0,66 / 0,60 / 0,52 | 2,19 / 3,13 / 4,39 | 2,08 / 1,49 / 1,15 |
| XGBoost F | 1 / 4 / 8 | 0,45 / 0,36 / 0,45 | 1,61 / 1,96 / 3,45 | 1,82 / 1,36 / 0,69 |
| LightGBM B | 1 / 4 / 8 | 0,87 / 0,80 / 0,65 | 3,31 / 2,90 / 4,38 | 3,28 / 2,53 / 2,06 |

Tỷ lệ < 1 ở năm lặng (vì tập huấn luyện chứa mùa dịch 2022 với sai số lớn) và 2–4,4 khi bước vào mùa dịch 2025 — mô hình cây có tỷ lệ cao nhất ở h=8 (RF 4,4; LightGBM 4,4) so với NB (2,1): **cây khớp mẫu chặt hơn và tổng quát hóa kém hơn khi chế độ thay đổi**. Tuning đã giới hạn độ sâu/regularization; sai số trong mẫu của cây vẫn chỉ bằng 1/3–1/4 sai số ngoài mẫu khi có dịch.

## 6. Sai số tại năm dịch mạnh và tính ổn định dev ↔ test

(FINAL_BACKTEST_RESULTS §5) 2022 chỉ nằm trong huấn luyện; 2025 là test. Thứ hạng ở h=8: dev RF F < SARIMA < NB_wx < ens < … < NB; test NB < NB_wx < ens < LightGBM B < … < RF F. Hệ số tương quan hạng Spearman giữa MAE dev và MAE test của 16 mô hình (tính từ `final_evaluation_by_horizon.csv`): h=1 0,31; h=2 −0,12; h=4 0,11; h=8 0,18 → **thứ hạng mô hình gần như không chuyển giao giữa năm lặng và năm dịch ở mọi horizon**. Độ nhạy "loại 2022 khỏi huấn luyện" làm MAE 2025 tăng 40–75% (FORECASTING_RESULTS §7) xác nhận mô hình phụ thuộc vào một mùa dịch mẫu.

## 7. Cấu hình giữ lại / loại bỏ

| Giữ lại cho V1 | Lý do |
|---|---|
| NB (GLM, 9 đặc trưng) | hội tụ 100% sau sửa, tham số ổn định, KDB hợp lý, tốt nhất năm dịch h ≥ 4 |
| RF F (tuned p3) | ổn định seed (CV ≤ 2,6%), tốt nhất dev h=4–8, KDB conformal tốt h ≤ 4 |
| Ensemble NB + RF F | ổn định nhất qua 3 cửa sổ; coverage 0,88–0,92 test |
| Naive, MA2 | chuẩn so sánh vận hành |
| **Loại/không dùng** | |
| Poisson | KDB thiếu bao phủ nặng (cov95 0,63 ở h=8) |
| NB + khí tượng | kém NB trên test h ≤ 4; coverage 0,75–0,79; phụ thuộc khí tượng lag 0 |
| SARIMAX khí tượng, XGBoost/LightGBM B/F | không thêm giá trị so với RF F/NB; giữ làm đối chứng nghiên cứu |
| Recursive, multi-output | kém direct ở h=2–4 / h=8 |

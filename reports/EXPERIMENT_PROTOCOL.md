# EXPERIMENT_PROTOCOL.md — Giao thức thực nghiệm và kiểm soát rò rỉ

Phiên bản 0.1.0, 2026-11-22. Mã: `src/features.py`, `src/models.py`, `src/backtesting.py`, `src/run_experiments.py`, `src/evaluate.py`, `src/make_results.py`.

## 1. Bài toán

Y_t = số ca SXHD khởi bệnh trong tuần ISO t của phường Trảng Dài (mới). Tại mốc phát t (tuần hoàn chỉnh cuối cùng đã quan sát) dự báo Ŷ_{t+h}, h ∈ {1, 2, 4, 8}, và đường 1..8 tuần (hàm `forecast_dengue(..., all_8)`). Mục tiêu chính là **số ca từng tuần đích**; tổng tích lũy 2/4/8 tuần không phải mục tiêu huấn luyện (có thể suy từ đường dự báo nhưng khoảng bất định của tổng chưa được hiệu chuẩn → chưa báo cáo).

## 2. Đặc trưng (tất cả tính từ thông tin ≤ t)

| Nhóm | Đặc trưng | Ghi chú |
|---|---|---|
| A – số ca | `cases_lag_1..12` (lag_1 = Y_t), MA 2/4/8, tổng 2/4/8, SD 4/8, hiệu 1 tuần, hiệu MA4 4 tuần, log-ratio 1 tuần và MA4 (log1p, an toàn với 0), log1p của lag 1–2 và MA4/MA8 | 28 cột |
| B – mùa vụ | sin/cos(2πk·pos_{t+h}/52,18), k = 1,2 (k = 3 có sẵn nhưng không dùng mặc định) **của tuần đích**; tuần/tháng của tuần đích có trong bảng nhưng không đưa vào mô hình cây (tránh học thuộc) | không có biến năm |
| C/D/E – khí tượng | mỗi biến (tmean, tmax_mean, tmin_mean, dtr, rh, rain_sum, rain_days, heavy_rain_days) tại lag L ∈ {0,1,2,3,4,5,6,7,8,10,12} so với t; mưa tích lũy 2/4/8 tuần (và dịch 4, 8 tuần); nhiệt độ/RH trung bình 4/8 tuần (và dịch 4 tuần) | Cấu hình `F` chỉ giữ 2 lag/biến chọn trên tập huấn luyện ban đầu (≤ 2022-12-31) theo |Spearman| với log1p(Y_{t+h}); `F_all` giữ toàn bộ 11 lag |
| O – oracle | khí tượng thực đo tuần đích và 2, 4 tuần trước tuần đích | **chỉ thí nghiệm giới hạn trên** |

Dataset_A = A + B; Dataset_B = A + B + C + D + E; Dataset_C **không tạo** (không có dữ liệu véc-tơ/dự báo thời tiết theo tuần, xem DATA_AUDIT.md §6).

## 3. Mô hình

| Nhóm | Mô hình | Thang dự báo | Khoảng dự báo |
|---|---|---|---|
| Baseline | naive (Y_t), MA2/MA4/MA8, seasonal naive (Y cùng tuần năm trước của tuần đích), seasonal mean (TB cùng tuần ISO các năm trước) | ca | conformal |
| Thống kê | Poisson GLM, Negative Binomial NB2 (α MLE, L2 nhỏ 1e-4), NB + khí tượng (1 lag tốt nhất/biến cho tmean, rain, rh); SARIMA(1,0,1)+Fourier K=2 trên log1p; SARIMAX + mưa/nhiệt/RH lag 8 | ca / log | phân phối NB/Poisson; phân phối dự báo SARIMAX |
| Học máy | Random Forest, XGBoost, LightGBM – direct cho từng h, học log1p(Y), back-transform expm1 | log | conformal |
| Chiến lược | Direct (mặc định) vs Recursive (LightGBM 1 bước, cấu hình B, lặp 8 lần) vs Multi-output (RF 8 đầu ra) | | |
| Deep learning | **Không triển khai**: ~150–300 mẫu huấn luyện/horizon, 2 mùa dịch lớn → không đủ để đánh giá tin cậy LSTM/N-BEATS; ghi trong MODEL_RECOMMENDATION.md | | |
| CatBoost | Không dùng (không cài sẵn, không có lý do kỳ vọng khác biệt so với LightGBM/XGBoost trên dữ liệu số thuần) | | |

Siêu tham số: lưới nhỏ (LightGBM 6, XGBoost 6, RF 4 tổ hợp; `results/metrics/tune_grid.json`) cho hai cấu hình B và F; **chọn theo MAE trung bình 4 horizon trên tập dev 2023–2024**; tập test 2025 không tham gia chọn.

## 4. Kiểm định rolling-origin (expanding window)

- Mốc phát: mọi tuần hoàn chỉnh từ 02/01/2023 đến 01/06/2026 (179 mốc). Huấn luyện lại **mỗi tuần**.
- Tại mốc t và horizon h: tập huấn luyện = {(X_s, Y_{s+h}) : s + h ≤ t} — nhãn đã quan sát tại t (hàm `_train_mask`, test `test_train_mask_excludes_unobserved_labels`). Với h = 8 mẫu cuối cùng là s = t − 8.
- Cửa sổ đánh giá theo **tuần đích**: dev = 2023–2024 (chọn mô hình/tham số); test = 2025 (giữ riêng); extra = 01/01–07/06/2026 (hệ thống TT54, đánh giá bổ sung). Chỉ tính các tuần đích có giá trị thật; tuần chưa quan sát không bị tính 0.
- Chỉ tiêu: MAE, RMSE, WAPE, MASE (chia cho MAE của naive h-bước trong mẫu ≤ 2022), bias, MAE trên các tuần cao (≥ P90 của cửa sổ), sai số tại tuần đỉnh, MAE theo năm, độ chính xác xu hướng (dấu của Y_{t+h} − Y_t), deviance Poisson; coverage và độ rộng KDB 80/95%.
- So sánh thống kê: Diebold–Mariano với phương sai HAC Newey–West bandwidth h − 1 (dự báo chồng lấn), hiệu chỉnh mẫu nhỏ Harvey–Leybourne–Newbold, trên **cùng tập tuần đích**.
- Cảnh báo: ngưỡng = phân vị 90 của số ca tuần trong tập huấn luyện ban đầu 2020–2022 (không tối ưu trên test); báo cáo độ nhạy, precision, F1, số đợt phát hiện và độ sớm.

## 5. Khoảng dự báo

- NB/Poisson: phân vị của phân phối dự báo NB(μ̂, α̂) (bỏ qua bất định tham số → có xu hướng hẹp).
- SARIMAX: phân phối dự báo chuẩn trên thang log1p, back-transform.
- Mô hình cây và baseline: **conformal thích nghi theo thời gian** trên thang log1p: phân vị (hiệu chỉnh mẫu hữu hạn) của sai số ngoài mẫu rolling-origin của chính mô hình/h đó, chỉ từ các mốc có tuần đích ≤ t, cửa sổ 104 sai số gần nhất, tối thiểu 20 sai số (trước đó KDB = NaN → coverage chỉ tính trên các tuần có KDB).
- Không gọi khoảng tin cậy của trung bình là khoảng dự báo; toàn bộ KDB ở đây là khoảng cho **giá trị quan sát tương lai**.

## 6. Kiểm soát rò rỉ (checklist)

| Loại | Biện pháp | Kiểm chứng |
|---|---|---|
| 1. Số ca tương lai | lag ≥ 0 so với t; nhãn Y_{s+h} chỉ khi s + h ≤ t | unit test; `n_train` tăng đúng 1 mỗi tuần |
| 2. Khí tượng tương lai | shift(L), L ≥ 0; oracle tách riêng với tiền tố `orc_` và cấu hình `O` | unit test |
| 3. Feature engineering | rolling/lag chỉ nhìn quá khứ; chuẩn hóa GLM (mean/sd) tính trên tập huấn luyện mỗi mốc; chọn lag khí tượng trên dữ liệu ≤ 2022-12-31; biến bất thường expanding (tắt mặc định) | mã |
| 4. Tuning | lưới chọn trên dev 2023–2024; test 2025 chỉ báo cáo | `tuned_selection_dev.json` |
| 5. Trễ báo cáo | **không có ngày báo cáo** → chuỗi là chuỗi đã hoàn thiện; kết quả backtest là giới hạn trên; ghi rõ trong mọi báo cáo. Mô phỏng theo kịch bản chưa thực hiện (không có phân phối trễ thực tế để mô phỏng) | – |

## 7. Phân tích độ nhạy (đã chạy, stage `sensitivity`)

1. Loại nhãn 7–12/2021 (COVID) khỏi huấn luyện: `nocovid_*`. 2. Mục tiêu trừ nghi trùng: `dedup_*`. 3. Chỉ số ca vs thêm khí tượng: ablation A–F_all. 4. Nguồn khí tượng ERA5 / CHIRPS thay POWER: `src_era5_*`, `src_chirps_*`. 5. Tập lag: `F` (2 lag), `lagsel_top1`, `F_all`. 6. Cửa sổ huấn luyện 3 năm trượt: `win3y_*`. 7. Loại năm 2022 khỏi huấn luyện: `no2022_*`; 2025 là test → ảnh hưởng thấy qua MAE theo năm. 8. Chuyển hệ thống báo cáo: cửa sổ `extra_2026` riêng.

## 8. Những gì KHÔNG làm (và lý do)

- Không random split; không dùng tập test để chọn; không điền 0 cho tuần chưa quan sát; không tạo dữ liệu khí tượng/véc-tơ giả.
- Không tối ưu ngưỡng cảnh báo trên test.
- Không dùng dự báo thời tiết tương lai làm đầu vào vận hành (không có kho lưu trữ).

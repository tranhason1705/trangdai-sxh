# LEAKAGE_AND_ASOF_AUDIT.md — Kiểm toán rò rỉ dữ liệu và tình huống "as-of" (2026-11-23)

Mã: `src/audit_leakage.py` → `results/metrics/leakage_audit.json`; `src/asof_delay_simulation.py` → `results/metrics/asof_delay_simulation.csv`; unit tests `tests/test_pipeline.py` (10 test, pass).

## 1. Năm loại rò rỉ — kết quả kiểm tra

| Loại | Cơ chế kiểm soát trong mã | Kiểm tra thực nghiệm | Kết luận |
|---|---|---|---|
| 1. Số ca tương lai | lag ≥ 0; nhãn chỉ khi s + h ≤ t; tuần chưa hoàn chỉnh = NaN (sửa A2) | Cắt mọi dữ liệu sau t → dự báo **không đổi** (Δ = 0,0) cho naive/NB/LightGBM B/LightGBM F/RF F × h = 1, 4, 8 × 4 mốc; nhiễu ngẫu nhiên sau t → 140 cột đặc trưng tại ≤ t không đổi | **Không rò rỉ** |
| 2. Khí tượng tương lai | shift(L), L ≥ 0; oracle tách cấu hình `O` | Cùng phép cắt/nhiễu (khí tượng sau t bị xóa/nhiễu) → Δ = 0; unit test cấm `orc_*` trong cấu hình vận hành | **Không rò rỉ** (oracle chỉ trong thí nghiệm giới hạn trên) |
| 3. Feature engineering | rolling kết thúc tại t; chuẩn hóa GLM tính trên tập huấn luyện mỗi mốc; chọn lag khí tượng ≤ 2022-12-31; conformal chỉ dùng sai số có tuần đích ≤ t | Chọn lag bất biến khi thay dữ liệu sau 2022 (kiểm tra 4); phép cắt bao phủ cả chuẩn hóa và conformal | **Không rò rỉ** |
| 4. Tuning / chọn mô hình | lưới chọn trên dev 2023–2024; test chỉ báo cáo | Đối chiếu `tuned_selection_dev.json` và mã `make_results.py`/`final_evaluation.py` | **Không rò rỉ** cho mô hình chọn theo giao thức; **ensemble là hậu nghiệm** (đề xuất sau khi xem test) → gắn nhãn, cần prospective |
| 5. Trễ báo cáo (as-of) | **không kiểm soát được** — dữ liệu không có ngày báo cáo | Mô phỏng kịch bản (§3) | Backtest = **giới hạn trên** của hiệu năng vận hành |

Kiểm tra bổ sung trên 332 file dự báo: `target_week = issue_week + h` (100%), `n_train` ≤ số nhãn đã quan sát tại t (100%), không có y_true cho tuần chưa quan sát (sau sửa A2).

## 2. Phân biệt backtest và dự báo vận hành

| | Backtest trong nghiên cứu này | Vận hành thực tại CDC |
|---|---|---|
| Số ca tuần t khi phát dự báo | giá trị **cuối cùng** theo ngày khởi bệnh (đã hoàn thiện nhiều tuần sau) | số ca **đã nhập đến thời điểm phát**, thường thiếu do: khởi bệnh → khám (trung vị 2–3 ngày, P90 4–6 ngày), nhập liệu, xác nhận |
| Khí tượng tuần t | đủ 7 ngày | POWER trễ ~3 ngày → thiếu 2–3 ngày nếu phát sáng thứ Hai |
| Tuần hoàn chỉnh cuối | xác định bởi lịch | phụ thuộc quy ước "chốt" dữ liệu |
| Sai số | như FINAL_BACKTEST_RESULTS | cao hơn, mức độ phụ thuộc hồ sơ trễ (§3) |

Vì vậy mọi tuyên bố "giảm X% so với naive" chỉ đúng với **dữ liệu đã hoàn thiện**; sai số thực tế sẽ nằm giữa kịch bản S0 và S2 dưới đây tùy quy trình nhập liệu.

## 3. Mô phỏng độ trễ báo cáo theo kịch bản [GIẢ ĐỊNH — không phải kiểm định vận hành]

Giả định: tại mốc t, số ca "biết được" của tuần t, t−1, t−2 = Y × (c₀, c₁, c₂); nhãn huấn luyện (các tuần cũ) đã hoàn thiện. Kịch bản: S0 (1, 1, 1) = backtest; **S1 nhẹ** (0,85; 0,97; 1,0) — tương ứng trung vị khởi bệnh → nhập viện 2–3 ngày và nhập liệu trong tuần; **S2 vừa** (0,6; 0,9; 1,0); **S3 nặng** (0,3; 0,7; 0,9). Thêm biến thể `wxlag1`: bỏ khí tượng tuần t (POWER chưa có).

MAE test 2025 (h = 1 / 2 / 4 / 8):

| Mô hình | S0 (backtest) | S1 nhẹ | S2 vừa | S3 nặng |
|---|---|---|---|---|
| Naive | 5,33 / 6,23 / 8,04 / 13,94 | 5,65 / 6,23 / 7,58 / 12,56 | 9,02 / 8,88 / 9,37 / 10,98 | 14,48 / 14,52 / 14,60 / 14,58 |
| NB | 4,50 / 4,69 / 5,67 / 7,39 | 4,73 / 5,25 / 6,23 / 7,93 | 6,65 / 7,07 / 8,33 / 9,28 | 10,69 / 11,18 / 12,63 / 12,73 |
| RF F | 4,51 / 5,04 / 5,90 / 9,93 | 5,27 / 5,39 / 6,77 / 10,61 | 6,53 / 7,16 / 8,56 / 12,14 | 11,23 / 12,34 / 12,81 / 14,22 |
| RF F, bỏ khí tượng tuần t | 4,60 / 4,86 / 6,06 / 9,94 | 5,25 / 5,29 / 6,74 / 10,56 | 6,46 / 6,92 / 8,37 / 11,92 | 11,22 / 11,95 / 12,62 / 14,24 |
| LightGBM B | 5,69 / 5,18 / 5,93 / 9,55 | 5,93 / 5,66 / 6,88 / 10,17 | 6,27 / 6,60 / 8,16 / 11,04 | 11,53 / 10,85 / 12,67 / 12,99 |

Bias test (h=1): NB −0,9 (S0) → −3,0 (S1) → −5,9 (S2) → −10,6 (S3); RF F −1,4 → −3,4 → −5,9 → −11,1.

Kết luận:
- Trễ **nhẹ** làm MAE tăng 5–12% ở h ≤ 4 và 7% ở h=8 (NB), 5–17% (RF F); mô hình vẫn hơn naive cùng kịch bản.
- Trễ **vừa** làm MAE tăng 40–50% ở h ≤ 4; mô hình vẫn hơn naive (NB 6,65 vs naive 9,02 ở h=1) nhưng **bias âm hệ thống** 6–9 ca vì đặc trưng tuần gần bị khấu trừ mà mô hình không biết.
- Trễ **nặng** xóa gần hết giá trị dự báo (MAE ≈ naive ≈ 11–14).
- Bỏ khí tượng tuần t (POWER trễ) **không** ảnh hưởng (±2%) → yêu cầu khí tượng cập nhật tức thời không cần thiết.
- Hàm ý vận hành: (i) cần **ngày báo cáo** để ước lượng hồ sơ hoàn thiện thực và thêm bước nowcast (hiệu chỉnh tuần gần theo hệ số hoàn thiện lịch sử) — chưa có trong V1; (ii) quy trình nhập liệu phải bảo đảm ≥ 85% ca của tuần vừa kết thúc được nhập trước khi phát dự báo (kịch bản S1), nếu không nên **dời mốc phát lùi 1 tuần** (dùng t−1 làm tuần cuối, chấp nhận mất 1 tuần thời hạn).

## 4. Điều kiện để chuyển từ backtest sang kiểm định vận hành thật

1. Lưu snapshot số ca theo tuần tại mỗi lần phát (bảng `weekly_cases_asof`, CDC_SOFTWARE_V1_SPEC §5).
2. Sau ≥ 26 tuần vận hành, tính lại MAE với snapshot (as-of) và với dữ liệu cuối; chênh lệch cho biết "chi phí trễ báo cáo" thực.
3. Khi có ngày báo cáo cho ≥ 1 năm, thay kịch bản S1–S3 bằng hồ sơ hoàn thiện ước lượng, và huấn luyện mô hình nowcast.

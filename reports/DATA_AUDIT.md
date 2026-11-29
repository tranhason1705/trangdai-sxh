# DATA_AUDIT.md — Kiểm tra dữ liệu ca bệnh SXHD phường Trảng Dài (2020–06/2026)

Ngày kiểm tra: 2026-11-22. Mã: `src/audit_cases.py` → `data/processed/weekly_cases.csv`, `data/processed/audit_summary.json`.
Quy ước: **[ĐÃ CHẠY]** = số liệu do mã tính trực tiếp từ workbook; **[TỪ NGUỒN]** = thông tin ghi trong sheet `HuongDan`/`TuDienCot` của workbook, chưa kiểm chứng độc lập; **[GIẢ ĐỊNH]** = giả định của nhóm nghiên cứu; **[CHƯA CÓ]** = dữ liệu không thu thập được.

## 1. Xác minh thông tin sơ bộ của đề bài

| Thông tin đề bài | Kết quả kiểm tra | Trạng thái |
|---|---|---|
| 3.475 bản ghi ca bệnh | 3.475 dòng trong sheet `CaBenh` (3.414 từ phần mềm SXH 2020–2025, 61 từ TT54 2026) | [ĐÃ CHẠY] khớp |
| Khởi bệnh 01/01/2020–13/06/2026 | min = 2020-01-01, max = 2026-06-13, 0 bản ghi thiếu ngày khởi bệnh | [ĐÃ CHẠY] khớp |
| 337 tuần liên tục | Chuỗi tuần ISO từ thứ Hai 30/12/2019 đến 08/06/2026 = 337 tuần, không tuần nào bị thiếu dòng | [ĐÃ CHẠY] khớp (sheet `TheoTuan` có 338 dòng vì 1 dòng ghi chú) |
| 13 bản ghi nghi trùng | `nghi_trung == "Có"`: 13 bản ghi; định nghĩa trong nguồn: cùng `ma_nguoi` và khởi bệnh cách ≤ 14 ngày | [ĐÃ CHẠY] khớp |
| 8 sheet | `HuongDan, CaBenh, TheoNam, TheoThang, TheoTuan, TuoiGioi, KhuPho, TuDienCot` | [ĐÃ CHẠY] khớp |
| Hai chuỗi tổng hợp | Chuỗi tuần gốc (3.475) và trừ nghi trùng (3.462) tái tạo từ `CaBenh` khớp 100% với sheet `TheoTuan` (0 tuần lệch) | [ĐÃ CHẠY] khớp |
| Tuần ISO tính lại từ ngày khởi bệnh | 0/3.475 bản ghi lệch so với cột `nam_iso`/`tuan_iso` của nguồn; 4 bản ghi 2026 có giờ-phút trong ngày khởi bệnh đã chuẩn hóa về ngày | [ĐÃ CHẠY] |

## 2. Chuỗi tuần và đặc điểm thống kê [ĐÃ CHẠY]

| Năm ISO | Số tuần | Tổng ca (gốc) | Trừ nghi trùng | Tuần 0 ca | TB ca/tuần | Max tuần (tuần bắt đầu) | Phương sai |
|---|---|---|---|---|---|---|---|
| 2020 | 53 | 290 | 287 | 6 | 5,47 | 17 (16/11/2020) | 21,4 |
| 2021 | 52 | 164 | 159 | 20 | 3,15 | 13 (18/01/2021) | 14,3 |
| 2022 | 52 | 1.376 | 1.374 | 0 | 26,46 | 96 (18/07/2022) | 802,2 |
| 2023 | 52 | 237 | 235 | 2 | 4,56 | 14 (23/10/2023) | 8,1 |
| 2024 | 52 | 306 | 306 | 10 | 5,88 | 18 (30/09/2024) | 29,8 |
| 2025 | 52 | 1.036 | 1.035 | 0 | 19,92 | 57 (18/08/2025) | 257,9 |
| 2026 (đến tuần 24) | 24 | 66 | 66 | 1 | 2,75 | 10 (29/12/2025) | 4,9 |

(Tổng theo năm ISO khác tổng theo năm dương lịch trong sheet `TheoNam` vì tuần 1/2020 bắt đầu 30/12/2019 và tuần 1/2026 bắt đầu 29/12/2025.)

- Toàn chuỗi: trung bình 10,3 ca/tuần, trung vị 5, max 96; tỷ số phương sai/trung bình = 24,3 → **overdispersion rất mạnh** so với Poisson (tỷ số = 1). Đây là căn cứ ưu tiên Negative Binomial thay vì Poisson.
- 39/337 tuần không có ca (11,6%), tập trung vào 2021 (20 tuần, chủ yếu 7–12/2021) và mùa khô 2024 (10 tuần).
- Hai mùa dịch lớn: **2022** (đỉnh 96 ca/tuần, tuần 18/07/2022; 1.376 ca/năm) và **2025** (đỉnh 57 ca/tuần, tuần 18/08/2025; 1.036 ca/năm). Các năm còn lại đỉnh chỉ 13–18 ca/tuần. Như vậy chuỗi 6,5 năm chỉ chứa **2 mùa dịch lớn** và chúng có quy mô khác nhau gấp ~1,7 lần → khả năng tổng quát hóa của mọi mô hình với các đợt bùng phát là hạn chế về mặt bằng chứng.
- Tuần cuối (08/06/2026–14/06/2026) **chưa hoàn chỉnh** (dữ liệu chỉ đến 13/06/2026) → gắn cờ `week_complete = False`, không dùng làm nhãn hay mốc phát dự báo.

## 3. Địa giới hành chính

**Sự kiện [FACT, nguồn ngoài]:** Nghị quyết 1662/NQ-UBTVQH15 (2025) của Ủy ban Thường vụ Quốc hội sắp xếp đơn vị hành chính cấp xã tỉnh Đồng Nai, trong đó nhập toàn bộ phường Trảng Dài (TP. Biên Hòa) và xã Thiện Tân (H. Vĩnh Cửu) thành phường Trảng Dài; một nguồn tổng hợp pháp luật ghi hiệu lực từ 16/06/2025 (các đơn vị mới vận hành từ 01/07/2025 theo lộ trình chung toàn quốc – [GIẢ ĐỊNH] chưa đối chiếu văn bản gốc). Dự thảo đề án (4/2025) ghi P. Trảng Dài 14,46 km², 98.864 dân; X. Thiện Tân 22,83 km², 6.108 dân.

**Ranh giới GIS [ĐÃ CHẠY]:** OpenStreetMap relation 8392665 "Phường Trảng Dài" (qua Nominatim, 2026-11-22) có diện tích tính được ≈ 37,29 km², khớp tổng 14,46 + 22,83 = 37,29 km² → đây là ranh giới **phường mới**. Lưu tại `data/external/osm_boundaries_trangdai.geojson`. Trọng tâm diện tích: 11,00288°N, 106,88292°E. OSM không còn relation riêng cho xã Thiện Tân cũ.

**Tính đồng nhất phạm vi theo năm [ĐÃ CHẠY, cột `dia_ban_cu`]:**

| Năm | P. Trảng Dài (cũ) | Xã Thiện Tân (cũ) | Không ghi (sau sáp nhập) | Khác |
|---|---|---|---|---|
| 2020 | 278 | 9 | 0 | 0 |
| 2021 | 147 | 19 | 0 | 0 |
| 2022 | 1.288 | 88 | 0 | 0 |
| 2023 | 229 | 9 | 0 | 0 |
| 2024 | 294 | 14 | 0 | 0 |
| 2025 | 452 | 15 | 571 | 1 |
| 2026 | 0 | 0 | 61 | 0 |

- Nguồn 1 được lọc theo `Xa` hoặc `XaMoi` chứa "Trảng Dài" [TỪ NGUỒN], do đó dữ liệu 2020–2024 **đã bao gồm xã Thiện Tân cũ** (3–12% số ca mỗi năm). Phạm vi địa lý của chuỗi là phường mới trong toàn bộ 2020–2026 → **đồng nhất về địa giới**.
- Từ ngày khởi bệnh **03/08/2025** nguồn không còn ghi xã cũ; bản ghi cuối có nhãn địa bàn cũ cũng là 03/08/2025. Không thể tách riêng phường cũ sau mốc này; đề bài yêu cầu dự báo toàn phường mới nên không ảnh hưởng mục tiêu chính. Không suy diễn địa bàn cũ từ khu phố/ấp.
- Rủi ro còn lại [GIẢ ĐỊNH]: cách xác định "ca thuộc Trảng Dài" (theo địa chỉ cư trú) có thể thay đổi khi hệ thống đổi sang TT54 (2026) và khi mã địa bàn thay đổi sau sáp nhập (8/2025); không có bằng chứng trong dữ liệu để kiểm tra. Phân tích độ nhạy: đánh giá riêng tuần đích 2026, và cờ `dia_ban_recorded` trong `weekly_cases.csv`.

## 4. Các vấn đề chất lượng dữ liệu

| Vấn đề | Bằng chứng [ĐÃ CHẠY] | Cách xử lý trong nghiên cứu |
|---|---|---|
| Giai đoạn COVID-19 2021 | 8–12/2021 chỉ 11 ca; 20 tuần 0 ca trong năm 2021; nguồn ghi không phân biệt giảm thật hay giảm báo cáo | Cờ `covid_restriction_flag` (01/07–31/10/2021, [GIẢ ĐỊNH] theo mốc Chỉ thị 16 tại Đồng Nai 9/7/2021); phân tích độ nhạy loại nhãn 7–12/2021 khỏi huấn luyện |
| Hai hệ thống báo cáo | 2020–2025 phần mềm SXH; 2026 TT54 (61 ca). Ngày khởi bệnh 2020–2025 là cột `NgayKB` "giả định là ngày khởi bệnh, chưa xác nhận" [TỪ NGUỒN] | Cột `reporting_system`; tuần đích 2026 được đánh giá riêng (`extra_2026`), không gộp vào tập test chính |
| Trễ báo cáo | Không có cột ngày báo cáo / ngày nhập hệ thống. Trung vị khởi bệnh → nhập viện 2–3 ngày, P90 4–6 ngày | Backtest dùng **chuỗi đã hoàn thiện** → kết quả là giới hạn trên của vận hành thực. Xem EXPERIMENT_PROTOCOL.md §Leakage loại 5 |
| Nghi trùng | 13 bản ghi (0,4%), chênh lệch tối đa 3 ca/tuần (tuần 9/2020) | Hai biến mục tiêu `weekly_cases_raw` và `weekly_cases_deduplicated`; độ nhạy |
| Xét nghiệm | 2022 không có kết quả XN dùng được (1.376 "không có kết quả"); tỷ lệ dương/đã XN các năm khác 95–100% (trừ 2025: 381 dương/46 âm) | Dùng ca lâm sàng + xác định như một chuỗi; không lập mô hình riêng ca xác định |
| Khu phố không rõ | 75 ca (2,2%) | Không ảnh hưởng (chỉ dự báo tổng toàn phường) |
| Tuổi | 56–75% ca dưới 15 tuổi; 2021: 112/166 ngày sinh không khớp tuổi [TỪ NGUỒN] | Không dùng |
| Tuần chưa đủ dữ liệu | Tuần 08/06/2026 chỉ có 6/7 ngày | Loại khỏi nhãn và mốc phát |

## 5. Khả năng cập nhật số ca sau 13/06/2026 [CHƯA CÓ]

Tìm kiếm web (2026-11-22) chỉ có số liệu toàn tỉnh/toàn thành phố (ví dụ báo chí: hơn 9.000 ca toàn Đồng Nai từ đầu 2026) và không có số liệu cấp phường công khai. **Giữ mốc 13/06/2026**; dự báo vận hành phát tại ngày sau mốc này chỉ dùng tuần hoàn chỉnh cuối cùng (01/06–07/06/2026) làm tuần phát. Khi CDC cung cấp số liệu bổ sung, chỉ cần cập nhật `data/raw/*.xlsx` và chạy lại `src/audit_cases.py`.

## 6. Dữ liệu giám sát véc-tơ [CHƯA ĐỦ ĐỂ DÙNG]

File `Giám sát côn trùng Trảng Dài 2026.xlsx` chỉ có 5 điểm giám sát tháng 1–5/2026, mỗi tháng tại một khu phố khác nhau (KP3, KP5, KP Ông Hường, KP4C, KP3A), 30 hộ/điểm, BI Ae. aegypti 23–27, HI 20–26,7%, CI 7,3–11,9%, DI 0,23–0,26; Ae. albopictus = 0. Không có dữ liệu 2020–2025, không có dữ liệu phun hóa chất/diệt lăng quăng, không có dân số theo thời gian. **Không tạo được Dataset_C** vì không thể dựng chuỗi tuần; ghi nhận là dữ liệu tiềm năng (xem MODEL_RECOMMENDATION.md §Dữ liệu cần bổ sung).

## 7. Kết luận kiểm tra

- Chuỗi tuần 337 tuần, không thiếu, tái lập đúng sheet `TheoTuan` → dùng được làm chuỗi mục tiêu.
- Phạm vi địa giới đồng nhất (phường mới) trong toàn kỳ theo cách lọc của nguồn; không thể tách phường cũ sau 03/08/2025.
- Hạn chế lớn nhất cho mô hình hóa: chỉ 2 mùa dịch lớn (2022, 2025) với biên độ khác nhau; năm 2021 có khả năng thiếu báo cáo; không có ngày báo cáo nên không mô phỏng được số ca "biết tại thời điểm phát".

# Research — Dự báo số ca sốt xuất huyết Dengue theo tuần ở quy mô phường (Trảng Dài, Đồng Nai) bằng mô hình thống kê và học máy

<!-- Theo skill problem-research. [FACT] có nguồn / [INFERENCE] suy luận / [SPECULATION] kèm tín hiệu xác nhận/bác bỏ. -->

- Ngày khảo sát: 2026-11-22
- Người/agent thực hiện: nhóm nghiên cứu liên ngành (agent Claude) theo yêu cầu đề bài; kết quả thực nghiệm trong `FORECASTING_RESULTS.md`
- Độ tin cậy tổng: **vừa** — phần lịch sử/SOTA dựa trên tài liệu có bình duyệt và tài liệu dự án chính thức (cao); phần kết luận cho Trảng Dài dựa trên một chuỗi 337 tuần với chỉ 2 mùa dịch lớn (thấp–vừa, xem §4)

## 1. Định nghĩa vấn đề

**Phát biểu (2–3 câu, không jargon):** Cán bộ CDC/trạm y tế phường Trảng Dài cần biết trước 1–8 tuần số ca SXHD sẽ khởi bệnh để bố trí phun hóa chất, diệt lăng quăng và nhân lực. Hiện nay họ chỉ có số ca đã xảy ra, nên hành động luôn đi sau dịch; số ca tuần biến động từ 0 đến gần 100 và hai mùa dịch gần nhất (2022, 2025) bùng phát với quy mô khác nhau.

**Vấn đề gốc vs lời giải đang giả định:** Lời giải giả định trong đề bài là "mô hình học máy dùng số ca + khí tượng". Vấn đề gốc là *giảm độ trễ giữa nhận biết và hành động* với bằng chứng định lượng về sai số và bất định; mô hình học máy chỉ là một phương án, cần so với baseline (naive, trung bình trượt) và mô hình đếm cổ điển — nếu không vượt baseline thì không có giá trị vận hành. [INFERENCE] từ yêu cầu RQ1–RQ5.

**Câu hỏi nghiên cứu:**
1. RQ1: Số ca lịch sử cấp phường có cho phép dự báo h = 1, 2, 4, 8 tuần tốt hơn baseline không?
2. RQ2: Khí tượng có cải thiện đáng kể, nhất là h = 2–8, so với chỉ số ca + mùa vụ?
3. RQ3: Mô hình nào phù hợp dữ liệu nhỏ, biến động lớn giữa các năm, có mùa vụ?
4. RQ4: Sai số và bất định tăng thế nào theo h?
5. RQ5: Độ tin cậy có đủ để CDC dùng cho cảnh báo sớm và chuẩn bị nguồn lực?

## 2. Lịch sử hình thành & phát triển

**Điều kiện sinh ra vấn đề:** [FACT] Dengue nhạy với khí hậu vì virus phải hoàn tất một phần chu kỳ phát triển trong muỗi (thời kỳ ủ bệnh ngoại lai phụ thuộc nhiệt độ) và nhiệt độ/mưa/ẩm chi phối phát triển, sống sót và chu kỳ sinh sản của Aedes (tổng quan Curr Environ Health Rep 2021, PMC8416809). Quan hệ này sinh ra ý tưởng dùng khí tượng để dự báo trước. Ở Việt Nam, D-MOSS (từ 6/2019) và gần đây DART (OUCRU/Oxford, 2022–2025) là các hệ thống vận hành cấp tỉnh/quận–huyện; không có hệ thống nào cho cấp phường/xã [FACT: OUCRU 6/2026 nêu DART đang thích nghi sang cấp xã sau khi bỏ cấp huyện năm 2025].

**Dòng thời gian các thế hệ lời giải:**

| Mốc | Lời giải | Bối cảnh ra đời | Sửa cái gì của thế hệ trước |
|-----|----------|-----------------|------------------------------|
| ~2000–2010 | Ngưỡng cảnh báo dịch tễ (TB + 2 SD của các năm trước, "endemic channel") và tương quan trễ khí hậu–ca | Giám sát thủ công, dữ liệu tháng | Lần đầu lượng hóa "bất thường"; nhưng không dự báo trước, chỉ phát hiện khi đã vượt ngưỡng |
| 2010–2016 | Hồi quy đếm (Poisson/NB) + lag khí hậu; SARIMA/SARIMAX; DLNM | Dữ liệu tuần, chuỗi dài hơn; nhận ra overdispersion | Dự báo có phân phối, lag tường minh; nhưng tuyến tính, nhạy với chọn lag; [FACT] nghiên cứu Mexico (Sci Rep 2016, srep33707) cho thấy khí hậu không cải thiện đáng kể mô hình tự hồi quy có mùa |
| 2016–2020 | Ensemble đa mô hình, thách thức dự báo cộng đồng (Peru/Puerto Rico), superensemble theo mùa cho Việt Nam (PLOS Med 2021), D-MOSS vận hành 63 tỉnh | Dữ liệu vệ tinh, dự báo mùa, nhiều nhóm so sánh chung | [FACT] Ensemble ổn định hơn mô hình đơn; skill thấp nhất ở mùa dịch cao — chính lúc cần nhất (PMC6883829) |
| 2020–2024 | Boosting (XGBoost/LightGBM), LSTM/Transformer trên chuỗi khí hậu; so sánh với NB/SARIMAX | Phần mềm ML phổ biến, GPU | [FACT] Ở Bà Rịa–Vũng Tàu (2003–2022) NB vẫn tốt nhất so với SARIMAX, XGBoost, LSTM (Trop Med Infect Dis 2024, PMC11511084) → "hiện đại" không đồng nghĩa "tốt hơn" trên dữ liệu nhỏ |
| 2024–2026 | Ensemble cấp huyện + conformal/xác suất (Mekong Delta E-Dengue, PMC12507206; Peru, medRxiv 2024.10.18), DART cấp quận/xã (1–12 tuần), đánh giá vận hành D-MOSS (PLOS GPH 2026) | Yêu cầu khoảng bất định hiệu chuẩn và đánh giá *prospective* | Chuyển trọng tâm từ "MAE thấp nhất" sang hiệu chuẩn, tính vận hành và chấp nhận của cơ quan y tế |

**Pattern tiến hoá nhận ra được:** chu kỳ *đơn giản → phức tạp → quay về đơn giản + bất định*: mỗi thế hệ tăng độ phức tạp mô hình, rồi các đánh giá nghiêm ngặt kéo lại baseline tự hồi quy mạnh và phân phối đếm; giá trị gia tăng dịch chuyển sang (i) ensemble, (ii) hiệu chuẩn khoảng, (iii) đánh giá ngoài mẫu theo thời gian thực. [INFERENCE] từ hàng 2–5 của bảng.

## 3. Bản đồ trade-off

| Lời giải | Giải được gì | Đánh đổi gì | Thất bại ở đâu | Vì sao bị thay/còn sống |
|----------|--------------|-------------|----------------|--------------------------|
| Naive / trung bình trượt | Baseline không tham số, h = 1 rất khó bị đánh bại khi tự tương quan cao | Không có mùa vụ, không khoảng bất định, sai hệ thống ở điểm uốn | h ≥ 4: trễ pha, bỏ lỡ đỉnh/đáy | Còn sống như **chuẩn so sánh bắt buộc** |
| Ngưỡng dịch tễ (TB + 2 SD) | Dễ hiểu, phù hợp quy trình CDC | Chỉ phát hiện, không dự báo; nhạy với năm dịch lớn trong lịch sử | Năm sau mùa dịch lớn, ngưỡng bị kéo cao → mất nhạy | Còn sống trong quy trình giám sát; dùng để định nghĩa sự kiện cảnh báo |
| Poisson/NB GLM + Fourier + lag | Phân phối đếm, overdispersion, khoảng dự báo tự nhiên, ít tham số, ổn định với 150–300 mẫu | Tuyến tính trên log; phải chọn lag thủ công; bất định tham số bị bỏ qua → KDB hẹp | Khi quan hệ phi tuyến/tương tác (bùng phát) | Còn sống: [FACT] tốt nhất ở BRVT 2024; dễ giải thích cho CDC |
| SARIMA/SARIMAX | Tự hồi quy + sai số MA, dự báo nhiều bước nhất quán | Exog khí tượng chỉ dùng được lag ≥ h; chuỗi tuần mùa 52 với 6 năm khó ước lượng | Chuỗi nhiều tuần 0 ca; đổi chế độ (2022) | Còn sống như đối chứng |
| RF/XGBoost/LightGBM direct | Phi tuyến, tương tác, nhiều lag không cần chọn tay | Overfit dễ với <300 mẫu; không ngoại suy vượt max lịch sử; cần conformal cho KDB; "hộp đen" hơn | Mùa dịch lớn hơn mọi mùa từng thấy; drift hệ thống báo cáo | Sống nhờ hiệu năng ở h ≥ 2 trong nhiều nghiên cứu; cần regularization mạnh |
| Recursive 1 bước | Một mô hình cho mọi h | Tích lũy sai số; khí tượng lag < h không dùng được | h = 8 | Thường thua direct; dùng để so sánh |
| LSTM/Transformer | Học biểu diễn chuỗi dài | Cần nhiều mùa; biến thiên seed; khó hiệu chuẩn | Dữ liệu < 500 điểm | [FACT] thua NB ở BRVT; chưa có bằng chứng hơn ở quy mô phường |
| D-MOSS (EO + dự báo mùa) | Dự báo 1–6 tháng cấp tỉnh, vận hành | Dự báo mùa thô, sai số lớn ở tỉnh phía Nam | Đợt dịch sớm bất thường 6/2022 | Sống: [FACT] vượt null model gần như mọi chỉ tiêu (PLOS GPH 2026) |
| Ensemble + conformal (SOTA 2024–26) | Ổn định top-3 mọi nơi; KDB hiệu chuẩn | Chi phí vận hành nhiều mô hình; khó giải thích; cần đủ sai số quá khứ để hiệu chuẩn | Khi tất cả thành viên cùng sai (đổi chế độ) | Đang là hướng chính |

**Điều kiện biên quan trọng:** Baseline thắng khi h = 1 và chuỗi có tự tương quan cao; GLM/NB thắng khi mẫu nhỏ và cần giải thích; cây thắng khi h ≥ 2 và có đủ mùa dịch để học hình dạng; khí tượng chỉ có giá trị khi (a) lag so với tuần đích khớp sinh học muỗi (4–12 tuần) **và** (b) tín hiệu mùa chưa bị Fourier hấp thụ hết — nếu khí hậu năm nào cũng giống nhau thì Fourier đã "biết" nó.

## 4. State of the art hiện tại

| Điều kiện tối ưu | SOTA | Trưởng thành | Giá phải trả | Nguồn (≤2 năm) |
|-------------------|------|--------------|--------------|-----------------|
| Cấp tỉnh, 1–6 tháng, Việt Nam | D-MOSS (EO + dự báo mùa + mô hình thống kê) | production (63 tỉnh từ 2019) | Dữ liệu vệ tinh, dự báo mùa, đội vận hành | PLOS Glob Public Health 2026 (pgph.0005867) |
| Cấp quận/xã, 1–12 tuần, TP.HCM | DART (ML + khoảng tin cậy) | early adopter (HCDC, 2025–26) | Pipeline dữ liệu ca hằng tuần, tích hợp thể chế | OUCRU 06/2026 |
| Cấp huyện ĐBSCL, 1–3 tháng | Ensemble xác suất 112 huyện, E-Dengue | early adopter (2026) | Nhiều mô hình thành phần | PLOS NTD 2025 (pntd.0013571) |
| Dữ liệu tỉnh dài (20 năm), tuần | Negative Binomial > SARIMAX/XGBoost/LSTM | research | Chọn lag; chỉ tuyến tính | Trop Med Infect Dis 2024 (PMC11511084) |
| Khoảng bất định | Conformal (EnbPI/split theo thời gian) + ensemble | research → early adopter | Cần sai số quá khứ | medRxiv 2024.10.18.24315690; arXiv 2607.26854 |
| Phường/xã, 6,5 năm, 2 mùa dịch (bài toán này) | [FACT, đã chạy] NB GLM + Fourier tốt nhất h=4–8 trên test 2025 (MAE 5,67 / 7,42 vs naive 8,04 / 13,94); RF/XGBoost tương đương ở h=1–4; khí tượng không cải thiện có ý nghĩa (DM p > 0,05 trừ 5/144 so sánh, cả oracle-weather cũng không) | research (1 mùa dịch test) | 337 tuần, không có ngày báo cáo → giới hạn trên | FORECASTING_RESULTS.md (2026-11-23) |

**Bằng chứng ngược đã tìm:** [FACT] khí hậu không cải thiện mô hình tự hồi quy có mùa ở Mexico (srep33707); [FACT] skill thấp nhất ở mùa dịch cao và đầu mùa trong thách thức Peru/Puerto Rico (PMC6883829); [FACT] tổng quan 99 mô hình: không có đồng thuận mô hình tốt nhất, chọn predictor rất khác nhau (PMC7971894); [FACT] lag khí hậu trong 18 nghiên cứu trải từ vài ngày đến 8 tháng → không có "lag chuẩn" (PMC8416809). [INFERENCE] Với một phường có ~10 ca/tuần trung vị 5, nhiễu Poisson/NB chiếm phần lớn phương sai ở mức thấp → trần skill tuyệt đối thấp; lợi ích của khí tượng, nếu có, sẽ chủ yếu ở việc định thời điểm mùa (h = 4–8) chứ không ở h = 1.

## 5. Dự đoán định hướng tương lai

1. [SPECULATION] Trong 2 năm, dự báo SXH cấp xã/phường ở Việt Nam sẽ do hệ thống dạng DART/E-Dengue mở rộng xuống cấp xã sau sáp nhập 2025, dùng ensemble + conformal, thay vì mô hình đơn lẻ cấp địa phương — vì lực đẩy thể chế (bỏ cấp huyện, TT54/hệ thống báo cáo điện tử thống nhất) và vì bằng chứng ensemble ổn định hơn — đúng nếu thấy OUCRU/HCDC công bố mô hình cấp xã và CDC tỉnh khác tiếp nhận; sai nếu sau 2028 các tỉnh vẫn chỉ dùng ngưỡng TB + 2 SD — chân trời 2 năm.
2. [SPECULATION] Khí tượng quan trắc trễ sẽ được thay bằng dự báo thời tiết/khí hậu phát hành (S2S, ECMWF open data từ 2024–25) làm đầu vào cho h = 4–8 — vì đó là trade-off đau nhất hiện nay (khí tượng tương lai không có tại mốc phát) và dữ liệu mở đang rẻ — đúng nếu các bài 2027–28 báo cáo lợi ích từ dự báo thời tiết phát hành với đánh giá leak-free; sai nếu đánh giá prospective cho thấy không hơn khí hậu mùa — chân trời 2–5 năm.
3. [SPECULATION] Dữ liệu giám sát véc-tơ (BI/HI) và can thiệp (phun, diệt lăng quăng) số hóa sẽ trở thành biến có giá trị gia tăng lớn hơn khí tượng ở cấp phường — vì ở quy mô nhỏ, tác động can thiệp và ổ dịch cục bộ lấn át tín hiệu khí hậu — đúng nếu ablation có véc-tơ giảm MAE h = 2–4 ≥ 10% khi dữ liệu có đủ ≥ 3 năm; sai nếu không — chân trời 5 năm.
4. [SPECULATION] Mô hình nền chuỗi thời gian (foundation models như TiRex/Chronos) với adapter dịch tễ sẽ được thử ở cấp xã nhưng không thắng NB/LightGBM nếu không có dữ liệu nhiều địa phương gộp — vì cần học chuyển giao giữa các chuỗi — đúng nếu có kết quả tốt khi huấn luyện gộp ≥ 100 xã; sai nếu đơn chuỗi vẫn thắng — chân trời 2 năm.

**Khuyến nghị cho dự án hiện tại:** đặt cược vào (i) NB GLM làm mô hình "xương sống" giải thích được + (ii) LightGBM/XGBoost direct cho h ≥ 2 nếu bằng chứng dev–test nhất quán, (iii) conformal cho mọi KDB; giữ cửa thoát: pipeline đặc trưng nguồn-độc lập (`pw_/e5_/chp_`) để thay khí tượng, hàm `forecast_dengue` tách khỏi mô hình để ghép ensemble sau; quyết định **đảo ngược được**: chọn mô hình theo horizon (file `configs/deployment.yaml`); quyết định **khó đảo ngược**: định nghĩa tuần ISO theo ngày khởi bệnh và phạm vi phường mới (đã chốt, mọi số liệu sau phải theo).

## 6. Nguồn

1. Trop Med Infect Dis 2024;9(10):250 — "Leveraging Climate Data for Dengue Forecasting in Ba Ria Vung Tau Province, Vietnam" (PMC11511084), truy cập 2026-11-22 — chống lưng: NB tốt nhất so với SARIMAX/XGBoost/LSTM; lag khí hậu giúp nhưng đỉnh ngắn hạn vẫn khó.
2. Sci Rep 2016;6:33707 — Johansson et al., "Evaluating the performance of infectious disease forecasts: climate-driven vs seasonal dengue forecasts for Mexico" — chống lưng: khí hậu không cải thiện đáng kể mô hình tự hồi quy có mùa.
3. PLOS Negl Trop Dis 2019 (PMC6883829) — Johansson et al., "An open challenge to advance probabilistic forecasting for dengue epidemics" — chống lưng: skill thấp ở mùa cao; ensemble tốt hơn mô hình đơn.
4. PLOS Glob Public Health 2026 (pgph.0005867) — "Performance evaluation of an operational dengue forecasting system (D-MOSS) in Vietnam" — chống lưng: hệ thống vận hành vượt null model; sai số lớn ở tỉnh phía Nam; đợt 6/2022 bất thường.
5. OUCRU, "DART dengue forecasting", 09/06/2026 (oucru.org/dart-dengue-forecasting) — chống lưng: dự báo 1–12 tuần cấp quận, chuyển sang cấp xã sau 2025; chấp nhận thể chế là thử thách chính.
6. PLOS NTD 2025 (PMC12507206 / pntd.0013571) — "A district-level ensemble model to enhance dengue prediction and control for the Mekong Delta Region of Vietnam" — chống lưng: ensemble xác suất 1–3 tháng, E-Dengue 2026.
7. Curr Environ Health Rep 2021 (PMC8416809) — tổng quan dengue–khí hậu, lag từ vài ngày đến 8 tháng.
8. PMC7971894 — tổng quan 99 mô hình dự báo dengue: không đồng thuận mô hình tốt nhất.
9. PMC12400830 — "Forecasting Dengue: Evaluating the Role of Hydroclimate Information in Subseasonal to Seasonal Prediction" (Colombia) — khí hậu giúp ở lead 3–6 tháng khi incidence thấp.
10. medRxiv 2024.10.18.24315690 (Mills, Kraemer, Donnelly) — ensemble xác suất + conformal, Peru; medRxiv 2024.10.22.24315925 — ensemble đa quốc gia 1–3 tháng.
11. Nghị quyết 1662/NQ-UBTVQH15 (2025) về sắp xếp ĐVHC cấp xã tỉnh Đồng Nai (luatvietnam.vn; hiệu lực 16/06/2025) và dự thảo đề án 4/2025 (dongnai.gov.vn: diện tích/dân số P. Trảng Dài, X. Thiện Tân).
12. NASA POWER Daily API docs (power.larc.nasa.gov/docs/services/api/temporal/daily/), phản hồi API v2.10.5 ngày 2026-11-22; Open-Meteo Historical Weather API (ERA5/ERA5-Land); ClimateSERV API (CHIRPS v2.0); OSM relation 8392665 qua Nominatim.
13. Thông tư 54/2015/TT-BYT về chế độ thông tin báo cáo bệnh truyền nhiễm (thuvienphapluat.vn) — bối cảnh "hệ thống TT54" năm 2026.

# CDC_V1_USER_GUIDE.md — Hướng dẫn sử dụng phần mềm (dành cho cán bộ CDC/trạm y tế)

Phần mềm hỗ trợ giám sát và dự báo sốt xuất huyết Dengue, phường Trảng Dài – **phiên bản thử nghiệm V1**. Phần mềm chỉ hỗ trợ theo dõi; mọi quyết định can thiệp do cán bộ chuyên môn quyết định.

## 1. Đăng nhập

Mở trình duyệt tại địa chỉ do quản trị viên cung cấp (mặc định `http://localhost:8601`). Nhập tên đăng nhập và mật khẩu. Lần đầu đăng nhập hãy đổi mật khẩu (thanh bên trái → "Đổi mật khẩu"). Ba vai trò: **Cán bộ nhập liệu** (nhập dữ liệu, phát dự báo, xuất báo cáo), **Cán bộ xem dự báo** (xem và xuất), **Quản trị viên** (thêm cấu hình, người dùng, sao lưu).

## 2. Màn hình "Tổng quan & dự báo"

- Hàng trên: địa bàn, ngày dữ liệu cập nhật, tuần dịch tễ hiện tại, số ca tuần gần nhất, tổng 4 tuần, xu hướng, **mức tín hiệu nguy cơ** (✅ Bình thường / 🟡 Theo dõi / 🟠 Cảnh báo nguy cơ / 🔴 Mức cao).
- Băng vàng: thông tin lần phát dự báo gần nhất (tuần chốt, mô hình, chế độ đầy đủ hay dự phòng).
- Biểu đồ: đường đen = số ca thực tế (chọn 26 hoặc 52 tuần); đường xanh đứt = dự báo trung tâm 8 tuần; dải đậm = khoảng 80%, dải nhạt = khoảng 95%; đường đỏ = ngưỡng theo dõi; vùng xám = phần dự báo.
- Bảng "Dự báo 8 tuần tới": số ca dự báo, khoảng 80/95%, trạng thái kiểm định, tuần vượt ngưỡng.
- "Chi tiết một tuần dự báo": chọn tuần +1…+8 để xem số ca, khoảng, tuần đích, mô hình, thời điểm phát, ghi chú độ bất định.
- **Lưu ý cố định:** dự báo tuần +5…+8 chỉ để theo dõi xu hướng mùa, không dùng để dự đoán biên độ đỉnh dịch.
- Nút xuất: Excel tổng hợp, Báo cáo tuần PDF, Biểu đồ PNG.

Cách đọc khoảng dự báo: "12 ca (khoảng 80%: 6–20)" nghĩa là theo mô hình, 8/10 khả năng số ca thực nằm trong 6–20. Khoảng càng rộng thì càng kém chắc chắn.

## 3. Màn hình "Nhập liệu & dữ liệu"

### 3.1. Tải file ca bệnh
1. Chuẩn bị file CSV/Excel mỗi dòng một ca với cột `ma_so`, `ngay_khoi_benh` (bắt buộc); nên có `ngay_bao_cao`; tùy chọn `dia_ban`, `nghi_trung`, `phan_do`, `ket_qua_xn`, `khu_vuc`, `nhom_tuoi`, `gioi`. **Không cần** và không nên có họ tên, ngày sinh, điện thoại, địa chỉ (nếu có sẽ bị loại tự động).
2. Chọn "Dữ liệu đầy đủ đến ngày" = ngày mà danh sách ca đã được cập nhật đầy đủ (thường là ngày chốt báo cáo).
3. Xem kết quả kiểm tra: ⛔ lỗi chặn (thiếu mã, ngày sai, ngày sau mốc) phải sửa file; ⚠️ cảnh báo (mã trùng, ngày báo cáo trước khởi bệnh, tuần giảm so với lần trước) cần xem lại; bảng "Bản ghi thiếu/bất thường" và "Thay đổi so với lần nhập trước".
4. Bấm **Xác nhận lưu phiên bản dữ liệu mới**. Dữ liệu cũ và dự báo cũ không bị ghi đè.

### 3.2. Nhập số ca theo tuần
Dùng khi chỉ có số tổng: tải file `week_start, cases` hoặc nhập tay từng tuần rồi "Thêm vào bảng xem trước", kiểm tra và lưu. Lưu ý: dữ liệu tổng hợp không cho biết độ trễ báo cáo của từng ca.

### 3.3. Phiên bản dữ liệu
Danh sách mọi lần nhập; chọn hai phiên bản để xem tuần nào thay đổi số ca.

### 3.4. Khí tượng & phát dự báo
- Bấm "Cập nhật khí tượng" (cần Internet) trước khi phát; phần mềm báo đủ điều kiện hay sẽ dùng mô hình dự phòng.
- Chọn phiên bản dữ liệu; tích **"Tôi xác nhận số ca tuần hoàn chỉnh gần nhất đã đầy đủ"** chỉ khi chắc chắn; nếu không, mốc dự báo lùi một tuần (an toàn hơn).
- Bấm **Phát dự báo 8 tuần** (khoảng 20–60 giây). Kết quả hiện ở Tổng quan; mỗi lần phát được lưu riêng.

Lịch khuyến nghị: sáng thứ Hai hằng tuần: nhập ca mới → kiểm tra → lưu → cập nhật khí tượng → phát dự báo → xuất báo cáo tuần.

## 4. Màn hình "Đánh giá mô hình"

- Tab "Dự báo đã phát": khi tuần đích đã có số thực tế, phần mềm tự tính sai số (MAE, RMSE, bias), bao phủ khoảng 80/95%, so với Naive và trung bình 2 tuần; chọn 13/26/52 tuần; biểu đồ thực tế–dự báo và độ chính xác theo thời gian; kết quả tín hiệu cảnh báo (độ nhạy, precision, tỷ lệ báo động giả). Các lượt gắn nhãn "MÔ PHỎNG HỒI CỨU" là dữ liệu bàn giao, không phải thử nghiệm thật.
- Tab "Kiểm định lịch sử": bảng kết quả nghiên cứu (backtest 2023–2026) để tham khảo.

## 4b. Màn hình "Mô phỏng vận hành"

Mục đích: cho Hội đồng/cán bộ **nhìn thấy phần mềm vận hành qua một mùa dịch đã qua** mà không phải chờ 26–52 tuần chạy thử. Phần mềm quay về mốc t0, chỉ nhìn dữ liệu đến t0, phát dự báo 8 tuần, rồi tiến từng tuần đến t1; cuối cùng nạp số ca đã hoàn thiện và tự chấm sai số.

- Tab **"Chạy mô phỏng mới"** (cần quyền phát dự báo): chọn mốc bắt đầu/kết thúc, kịch bản trễ báo cáo (S0 không trễ; S1 nhẹ 85 %; S2 vừa 60 %; S3 nặng 30 % số ca tuần cuối đã nhập), bấm *Bắt đầu*. Thanh tiến trình chạy theo từng lượt (≈ 5–10 giây/lượt).
- Tab **"Phát lại từng tuần"**: thanh trượt/nút ◀ ▶ đi qua từng tuần phát; biểu đồ gồm chuỗi *đã biết tại mốc phát* (đậm), *thực tế biết sau* (chấm nhạt), dự báo trung tâm và KDB 80/95 %, hình thoi xanh/đỏ = thực tế nằm trong/ngoài KDB 80 %; bảng 8 tuần dự báo–thực tế–Naive; tín hiệu phần mềm đã phát tại mốc đó. Bên dưới là bảng tổng kết MAE/bias/bao phủ theo horizon của cả mô phỏng.
- Tab **"So sánh kịch bản"**: một dòng/mô phỏng, MAE và % cải thiện so với Naive ở h = 1, 2, 4, 8 → so S1–S3 với S0 để thấy chi phí của việc tuần cuối chưa nhập đủ ca (luận cứ cho yêu cầu ghi *ngày báo cáo*).

Lưu ý bắt buộc: (1) mọi lượt phát của mô phỏng được gắn nhãn **[MÔ PHỎNG HỒI CỨU]** và cũng xuất hiện trong "Đánh giá mô hình" với cảnh báo tương ứng; (2) kịch bản trễ là **giả định** vì dữ liệu hiện chưa có ngày báo cáo; (3) trên CSDL demo, số liệu là **giả lập** – không phải kết quả nghiên cứu; (4) mô phỏng không thay thế giai đoạn chạy thử tiến cứu (shadow mode) trong GO_NO_GO_DECISION.md.

## 5. Tín hiệu nguy cơ (chế độ thử nghiệm)

| Mức | Khi nào | Ý nghĩa gợi ý |
|---|---|---|
| ✅ Bình thường | Không quy tắc nào kích hoạt | Theo dõi thường quy |
| 🟡 Theo dõi | Dự báo tuần +1/+2 ≥ ngưỡng, hoặc cận trên khoảng 80% (≤ 4 tuần) ≥ ngưỡng, hoặc 4 tuần tăng ≥ 30% | Rà soát ổ dịch, chuẩn bị vật tư |
| 🟠 Cảnh báo nguy cơ | ≥ 2 horizon (≤ 4 tuần) dự báo ≥ ngưỡng và xu hướng tăng | Họp chuyên môn, xem xét can thiệp theo quy trình CDC |
| 🔴 Mức cao | Số ca **thực tế** 2 tuần liên tiếp ≥ ngưỡng | Theo quy trình chống dịch hiện hành |

Ngưỡng mặc định 32 ca/tuần là **ngưỡng nghiên cứu** (P90 của 2020–2022); quản trị viên cập nhật theo quy định của CDC Đồng Nai. Dự báo 5–8 tuần không tham gia tạo tín hiệu.

## 6. Xuất báo cáo tuần

Nút "Báo cáo tuần (PDF)" tạo 2–3 trang: tình hình số ca, 4 tuần gần nhất, dự báo 1–8 tuần với khoảng, tín hiệu nguy cơ, giới hạn dữ liệu, ngày phát hành và mô hình. "Excel tổng hợp" gồm các sheet ThongTin, DuBao, SoCa8Tuan, CanhBao, ToanBoTuan, DanhGiaSaiSo, LichSuCanhBao.

## 7. Câu hỏi thường gặp

- *Phần mềm báo "dùng mô hình dự phòng"?* Khí tượng chưa đủ (chưa cập nhật hoặc API trễ). Dự báo vẫn hợp lệ (mô hình Negative Binomial); cập nhật khí tượng rồi phát lại nếu cần.
- *Số ca tuần gần nhất thấp bất thường?* Có thể do báo cáo trễ; không tích "xác nhận" khi phát dự báo.
- *Dự báo khác lần trước?* Mỗi lần nhập thêm dữ liệu mô hình được huấn luyện lại; các lần phát trước vẫn được lưu để đánh giá.
- *Có thể dùng dự báo 8 tuần để báo đỉnh dịch không?* Không. Kết quả kiểm định cho thấy dự báo 8 tuần dự báo thấp biên độ đỉnh.

# DATA_DICTIONARY.md — Từ điển dữ liệu

## data/processed/weekly_cases.csv (337 dòng, 1 dòng = 1 tuần ISO)

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| week_start | date | Thứ Hai của tuần ISO |
| weekly_cases_raw | int | Số ca theo ngày khởi bệnh, chưa loại nghi trùng (= sheet TheoTuan "Số ca") |
| weekly_cases_deduplicated | int | Số ca sau khi loại 13 bản ghi `nghi_trung = Có` |
| weekly_severe | int | Số ca "Có dấu hiệu cảnh báo" + "Nặng" |
| iso_year, iso_week | int | Năm/tuần ISO 8601 |
| reporting_system | str | `PhanMemSXH_2020_2025` (tuần bắt đầu < 29/12/2025) hoặc `TT54_2026` |
| week_complete | bool | Tuần kết thúc ≤ 13/06/2026 (mốc dữ liệu) |
| covid_restriction_flag | bool | 01/07–31/10/2021 (giả định giãn cách) |
| dia_ban_recorded | bool | Tuần bắt đầu trước 03/08/2025 (nguồn còn ghi địa bàn cũ) |

## data/processed/weekly_weather.csv và weekly_master.csv

Tiền tố nguồn: `pw_` NASA POWER; `e5_` ERA5 (Open-Meteo); `e5l_` ERA5-Land (Open-Meteo, chỉ nhiệt độ/RH); `ch_` CHIRPS v2.0 điểm; `chp_` CHIRPS v2.0 trung bình đa giác phường.

| Hậu tố | Đơn vị | Phép gộp từ ngày |
|---|---|---|
| _n_days | ngày | số ngày có dữ liệu trong tuần |
| _tmean | °C | mean T2M |
| _tmax / _tmax_mean | °C | max / mean của Tmax ngày |
| _tmin / _tmin_mean | °C | min / mean của Tmin ngày |
| _dtr | °C | mean(Tmax − Tmin) |
| _rh | % | mean RH2M |
| _rain_sum | mm | tổng mưa tuần |
| _rain_days | ngày | số ngày mưa ≥ 1 mm |
| _heavy_rain_days | ngày | số ngày mưa ≥ 20 mm |
| _rain_max_day | mm | mưa ngày lớn nhất |
| _wind | m/s | mean WS2M (POWER) / wind_speed_10m_mean km/h (ERA5) |
| _dew | °C | mean điểm sương (POWER) |
| _rad | MJ/m²/ngày | mean bức xạ sóng ngắn (POWER) |
| _complete | bool | đủ 7 ngày |

`weekly_master.csv` = `weekly_cases.csv` ghép trái với `weekly_weather.csv` theo `week_start`.

## Bảng đặc trưng (tạo động bởi `features.build_supervised`, một dòng = một mốc phát t)

| Nhóm cột | Định nghĩa |
|---|---|
| cases_lag_k (k=1..12) | Y_{t−k+1}; lag_1 = Y_t |
| cases_ma{w}, cases_sum{w}, cases_sd{w} | trung bình/tổng/độ lệch chuẩn trượt w tuần kết thúc tại t |
| cases_diff1, cases_ma4_diff4 | Y_t − Y_{t−1}; MA4_t − MA4_{t−4} |
| cases_logratio1, cases_logratio_ma4 | log1p(Y_t) − log1p(Y_{t−1}); log1p(MA4_t) − log1p(MA4_{t−4}) |
| cases_log_lag_1/2, cases_log_ma4/8 | log1p của các đại lượng tương ứng |
| season_sin{k}_tgt, season_cos{k}_tgt | Fourier k = 1..3 của vị trí tuần đích (chu kỳ 52,18 tuần) |
| season_woy_tgt, season_month_tgt | tuần ISO / tháng của tuần đích (chỉ để tham khảo, không dùng trong mô hình cây) |
| wx_{temp|rain|rh}_{var}_L{L} | biến khí tượng tuần t−L |
| wx_rain_rain_s{w}w[_L4/_L8] | tổng mưa w tuần kết thúc tại t (hoặc t−4, t−8) |
| wx_{temp|rh}_{var}_m{w}w[_L4] | trung bình w tuần |
| orc_*_T{L} | **oracle**: biến khí tượng tuần (t+h−L) — tương lai, chỉ thí nghiệm O |
| issue_week, target_week, y, y_last, h | mốc phát; tuần đích; Y_{t+h} (NaN nếu chưa quan sát); Y_t; horizon |

## results/forecasts/<exp>__<model>__h<h>.csv (một dòng = một mốc phát)

| Cột | Ý nghĩa |
|---|---|
| issue_week, target_week, h | như trên |
| y_true | số ca thật tuần đích (NaN nếu chưa quan sát) |
| y_pred | dự báo điểm |
| lo80, hi80, lo95, hi95 | khoảng dự báo (phương pháp ở `interval_method`) |
| conf_lo80/hi80/lo95/hi95, conf_n_resid | khoảng conformal và số sai số ngoài mẫu đã dùng |
| y_last, n_train | Y_t; số mẫu huấn luyện tại mốc |
| model, exp, config, target, weather_src | định danh thí nghiệm |

`exp`: main (baseline/GLM/SARIMA), ablation, tune, strategy, oracle, sensitivity.

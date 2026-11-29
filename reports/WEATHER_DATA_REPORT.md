# WEATHER_DATA_REPORT.md — Dữ liệu khí tượng cho phường Trảng Dài

Ngày truy xuất: 2026-11-22 (UTC, xem `data/weather/*_meta.json`). Mã: `src/download_weather.py`, `src/download_chirps.py`, `src/aggregate_weekly.py`.
Trạng thái: **[ĐÃ TẢI]** = dữ liệu thật đã tải và lưu; **[KHÔNG TẢI ĐƯỢC]** = nêu lý do, có mã thay thế; **[GIẢ ĐỊNH]**.

## 1. Vị trí lấy dữ liệu

| Mục | Giá trị | Nguồn |
|---|---|---|
| Ranh giới phường mới | OSM relation 8392665, ~37,29 km², bbox 10,9668–11,0359°N, 106,8455–106,9489°E | OpenStreetMap/Nominatim, ODbL, 2026-11-22; `data/external/osm_boundaries_trangdai.geojson` |
| Trọng tâm diện tích (dùng cho API) | **11,00288°N, 106,88292°E** | tính từ đa giác OSM (công thức shoelace trên tọa độ chiếu phẳng cục bộ) |
| Trọng tâm phường cũ (tham khảo) | 10,98694°N, 106,86750°E | Wikipedia "Trảng Dài, Biên Hòa"; bản tải đầu tiên tại điểm này được giữ ở `data/weather/old_centroid_wikipedia/` |

Độ phân giải lưới so với kích thước phường (~7 × 11 km): NASA POWER (MERRA-2) 0,5° × 0,625° (~55 × 69 km) → toàn phường nằm trong **một ô**, trung bình không gian vô nghĩa; ERA5 0,25° (~28 km) → một ô; ERA5-Land 0,1° (~11 km) → 1–2 ô; CHIRPS 0,05° (~5,5 km) → ~2–4 ô, nên **chỉ CHIRPS** được lấy cả theo điểm và theo trung bình đa giác phường. Kết quả: mưa tuần CHIRPS điểm và đa giác tương quan r = 0,995, lệch trung bình −1,4 mm/tuần → với dữ liệu lưới hiện có, lấy theo điểm và theo diện tích gần như tương đương; **không có trạm quan trắc mặt đất nào trong phường** được truy cập.

## 2. Các nguồn

| Nguồn | Trạng thái | Biến | Kỳ | Độ trễ cập nhật quan sát được | Ghi chú |
|---|---|---|---|---|---|
| NASA POWER Daily API v2.10.5, community AG, nguồn MERRA-2/SYN1DEG, time standard LST | [ĐÃ TẢI] 2.518 ngày 01/01/2020–22/11/2026 | T2M, T2M_MAX, T2M_MIN (°C), RH2M (%), PRECTOTCORR (mm/ngày), WS2M (m/s), T2MDEW (°C), ALLSKY_SFC_SW_DWN (MJ/m²/ngày) | 2020-01-01 → 2026-11-19 (3 ngày cuối fill −999 → NaN) | Tên biến/đơn vị xác nhận từ trường `parameters` của phản hồi API |
| ERA5 (ECMWF, 0,25°) qua Open-Meteo Historical Weather API `models=era5` | [ĐÃ TẢI] 2.518 ngày | temperature_2m_mean/max/min, relative_humidity_2m_mean, precipitation_sum, rain_sum, wind_speed_10m_mean, et0 | đến 2026-11-16 | Điểm lưới trả về 11,0°N 107,0°E |
| ERA5-Land (0,1°) qua Open-Meteo `models=era5_land` | [ĐÃ TẢI một phần] 2.518 ngày nhiệt độ + RH | temperature_2m_*, relative_humidity_2m_mean | đến 2026-11-16 | Open-Meteo **không cung cấp mưa** cho era5_land; điểm lưới 11,0°N 106,9°E |
| ERA5-Land tải trực tiếp từ CDS (cdsapi) | [KHÔNG TẢI ĐƯỢC] | – | – | Môi trường không có tài khoản CDS (`~/.cdsapirc`) và không có `cdsapi`/`xarray`. Mã mẫu CDS ở Phụ lục A. |
| CHIRPS v2.0 daily (UCSB CHC) qua ClimateSERV API (NASA SERVIR), datatype 0 | [ĐÃ TẢI] 2.465 ngày, theo điểm và theo đa giác | lượng mưa mm/ngày | đến 2026-09-30 (bản final có độ trễ ~1,5–2 tháng) | Đa giác đơn giản hóa còn 75 đỉnh do API dùng GET |
| CHIRPS v3.0 (data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/) | [KHÔNG TẢI] | – | – | Chỉ có GeoTIFF toàn cầu (~2.500 file); không tải vì dung lượng; ghi nhận đường dẫn |
| Trạm khí tượng Đồng Nai/Biên Hòa | [KHÔNG CÓ] | – | – | Không tìm được nguồn truy cập hợp pháp tự động |
| Dự báo thời tiết phát hành lưu trữ (archive forecast) | [KHÔNG DÙNG] | – | – | Không có kho lưu trữ dự báo theo thời điểm phát miễn phí cho 2020–2026 ở độ phân giải phù hợp; xem §5 |

## 3. Gộp tuần ISO (thứ Hai–Chủ nhật) — `data/processed/weekly_weather.csv`

| Biến tuần | Phép gộp | Cột (nguồn POWER = `pw_`, ERA5 = `e5_`, ERA5-Land = `e5l_`, CHIRPS điểm = `ch_`, CHIRPS đa giác = `chp_`) |
|---|---|---|
| Nhiệt độ TB | mean | `*_tmean` |
| Nhiệt độ cao nhất | max trong tuần (và mean của Tmax ngày) | `*_tmax`, `*_tmax_mean` |
| Nhiệt độ thấp nhất | min (và mean của Tmin ngày) | `*_tmin`, `*_tmin_mean` |
| Biên độ nhiệt ngày | mean(Tmax − Tmin) | `*_dtr` |
| Độ ẩm tương đối | mean | `*_rh` |
| Lượng mưa | sum | `*_rain_sum` |
| Số ngày mưa | đếm ngày ≥ 1,0 mm (ngưỡng "ngày mưa" WMO) | `*_rain_days` |
| Số ngày mưa lớn | đếm ngày ≥ 20 mm ([GIẢ ĐỊNH] gọn hóa từ phân cấp mưa vừa 16–50 mm/24 h của KTTV Việt Nam) | `*_heavy_rain_days` |
| Gió, điểm sương, bức xạ | mean | `pw_wind`, `pw_dew`, `pw_rad` |
| Cờ tuần đủ 7 ngày | – | `*_complete` |

Tuần đầu (30/12/2019) chỉ có 2 ngày khí tượng (dữ liệu từ 01/01/2020) → `pw_complete = False`; các đặc trưng lag ≥ 1 không bị ảnh hưởng vì 12 tuần đầu đã bị loại bởi lag số ca.

## 4. Chất lượng và đối chiếu chéo [ĐÃ CHẠY] (`data/processed/weather_quality.json`, 351–358 tuần chung)

| So sánh | r Pearson | Lệch trung bình (A − B) | MAE |
|---|---|---|---|
| POWER vs ERA5, nhiệt độ TB tuần | 0,858 | −0,09 °C | 0,96 °C |
| POWER vs ERA5-Land, nhiệt độ TB | 0,922 | +0,69 °C | 0,88 °C |
| POWER vs ERA5, RH | 0,844 | −2,2 % | 5,2 % |
| POWER vs ERA5-Land, RH | 0,877 | −1,3 % | 4,4 % |
| POWER vs ERA5, mưa tuần | 0,746 | −3,5 mm | 17,1 mm |
| POWER vs CHIRPS, mưa tuần | 0,789 | −10,4 mm | 18,4 mm |
| ERA5 vs CHIRPS, mưa tuần | 0,824 | −6,6 mm | 16,7 mm |
| CHIRPS điểm vs CHIRPS đa giác | 0,995 | −1,4 mm | 2,9 mm |

Lượng mưa năm (mm): POWER 1.510–2.000; ERA5 1.560–2.200; CHIRPS 1.960–2.540. Khí hậu tháng theo POWER: nhiệt độ TB cao nhất tháng 4 (31,0 °C), thấp nhất tháng 12 (25,4 °C); mùa mưa 5–11 (≥ 45 mm/tuần), RH 86–89% mùa mưa, 60–64% tháng 2–4.

Nhận xét: nhiệt độ và độ ẩm nhất quán giữa các nguồn (r ≥ 0,84); **lượng mưa là biến bất định nhất giữa các nguồn** (r 0,75–0,82, chênh tổng năm đến 25–40%). Vì vậy kết luận về giá trị dự báo của mưa cần được kiểm tra với ít nhất hai nguồn (POWER và CHIRPS) — đã đưa vào phân tích độ nhạy (`src_chirps_lgbm_D`, `src_era5_lgbm_F`).

## 5. Khí tượng lịch sử và khí tượng tương lai — ràng buộc vận hành

- Tại mốc phát t, mô hình vận hành **chỉ** dùng khí tượng tuần ≤ t (lag L ≥ 0 so với t, tức L + h so với tuần đích). Điều này được bảo đảm bằng cách xây đặc trưng với `shift(L)`, L ≥ 0 (`src/features.py`) và có unit test (`tests/test_pipeline.py::test_no_future_weather_in_operational_configs`).
- Phương án "khí tượng quá khứ + khí hậu mùa vụ": thành phần mùa vụ Fourier của tuần đích đóng vai trò khí hậu kỳ vọng; đặc trưng bất thường so với khí hậu các năm trước (`*_anom`, expanding) có trong mã nhưng tắt mặc định (xem EXPERIMENT_PROTOCOL.md).
- Dự báo thời tiết phát hành tại thời điểm dự báo: không có kho lưu trữ công khai phù hợp cho 2020–2026 → **không thực hiện**; ClimateSERV có các kịch bản CFSv2/CCSM4 theo mùa nhưng chưa tích hợp.
- Thí nghiệm giới hạn trên **oracle-weather** (dùng khí tượng thực đo của tuần đích và 2–4 tuần trước tuần đích): cấu hình `O`, tách riêng trong `results/forecasts/oracle__*`, không dùng để đánh giá vận hành.

## 6. Tương quan theo độ trễ (tập huấn luyện ban đầu ≤ 2022-12-31) [ĐÃ CHẠY]

Hình `results/figures/04_lag_correlation.png`. Spearman giữa khí tượng tuần t−L (POWER) và log(1 + ca tuần t):
- Mưa tuần: tăng dần từ ρ = 0,05 (L = 0) đến **cực đại 0,29 tại L = 7**, còn ≥ 0,2 đến L ≈ 12. CHIRPS tương tự, cực đại ≈ 0,25 tại L = 7.
- Độ ẩm: cực đại 0,26 tại L = 4, giảm dần sau đó.
- Nhiệt độ TB: **âm** (−0,23…−0,24) tại L = 0–5, đổi dấu sau L ≈ 10, dương yếu (0,09) tại L = 13. Dấu âm phản ánh cấu trúc mùa (mùa mưa mát hơn mùa khô ở Đông Nam Bộ) chứ không phải tác động sinh học trực tiếp → **không suy luận nhân quả**.

Các độ trễ này nhất quán với tổng quan tài liệu (mưa có tác động trễ 1–3 tháng; xem RESEARCH_REPORT.md). Trong mô hình, lag được chọn **tự động trên tập huấn luyện** cho từng horizon (`select_weather_lags`, 2 lag/biến có |ρ| lớn nhất với Y_{t+h}), lưu tại `results/metrics/lagsel__*.json`.

## Phụ lục A — Mã tải ERA5-Land trực tiếp từ CDS (chưa chạy, cần tài khoản)

```python
# pip install cdsapi xarray netCDF4 ; tạo ~/.cdsapirc với url + key từ https://cds.climate.copernicus.eu
import cdsapi
c = cdsapi.Client()
c.retrieve("reanalysis-era5-land", {
    "variable": ["2m_temperature", "2m_dewpoint_temperature", "total_precipitation"],
    "year": [str(y) for y in range(2020, 2027)], "month": [f"{m:02d}" for m in range(1, 13)],
    "day": [f"{d:02d}" for d in range(1, 32)], "time": [f"{h:02d}:00" for h in range(24)],
    "area": [11.04, 106.84, 10.96, 106.95],   # N, W, S, E – bbox phường Trảng Dài mới
    "format": "netcdf"}, "data/weather/era5land_trangdai_hourly.nc")
# Sau đó: xarray mở file, tính T2M mean/max/min theo ngày (giờ địa phương UTC+7), RH từ T và Td (Magnus),
# mưa = hiệu tích lũy cuối ngày; rồi chạy src/aggregate_weekly.py với tiền tố nguồn mới.
```

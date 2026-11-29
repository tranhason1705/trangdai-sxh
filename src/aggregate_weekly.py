"""Gộp khí tượng ngày -> tuần ISO (thứ Hai–Chủ nhật) cho từng nguồn, đối chiếu chéo các nguồn,
và ghép với chuỗi ca bệnh tuần.

Đầu ra: data/processed/weekly_weather.csv, data/processed/weekly_master.csv,
        data/processed/weather_quality.json
"""
from __future__ import annotations
import json, logging, sys
from pathlib import Path
import numpy as np, pandas as pd, yaml

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "configs/config.yaml").read_text(encoding="utf-8"))
W = ROOT / "data/weather"; P = ROOT / "data/processed"
(ROOT / "logs").mkdir(exist_ok=True)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(ROOT / "logs/aggregate_weekly.log", encoding="utf-8")])
log = logging.getLogger("agg")
RAIN_T = CFG["weather"]["rain_day_threshold_mm"]; HEAVY_T = CFG["weather"]["heavy_rain_threshold_mm"]


def week_start(s: pd.Series) -> pd.Series:
    s = pd.to_datetime(s); return (s - pd.to_timedelta(s.dt.weekday, unit="D")).dt.normalize()


def agg_source(df: pd.DataFrame, m: dict, prefix: str) -> pd.DataFrame:
    """m: ánh xạ tên chuẩn -> cột nguồn. Trả về bảng tuần với số ngày hợp lệ."""
    d = df.copy(); d["week_start"] = week_start(d["date"])
    g = d.groupby("week_start")
    out = pd.DataFrame(index=g.size().index)
    out[f"{prefix}_n_days"] = g["date"].count()
    if "tmean" in m: out[f"{prefix}_tmean"] = g[m["tmean"]].mean(); out[f"{prefix}_tmean_ndays"] = g[m["tmean"]].count()
    if "tmax" in m: out[f"{prefix}_tmax"] = g[m["tmax"]].max(); out[f"{prefix}_tmax_mean"] = g[m["tmax"]].mean()
    if "tmin" in m: out[f"{prefix}_tmin"] = g[m["tmin"]].min(); out[f"{prefix}_tmin_mean"] = g[m["tmin"]].mean()
    if "tmax" in m and "tmin" in m:
        out[f"{prefix}_dtr"] = (d[m["tmax"]] - d[m["tmin"]]).groupby(d.week_start).mean()  # biên độ nhiệt ngày, trung bình tuần
    if "rh" in m: out[f"{prefix}_rh"] = g[m["rh"]].mean()
    if "rain" in m:
        r = d[m["rain"]]
        out[f"{prefix}_rain_sum"] = g[m["rain"]].sum(min_count=1)
        out[f"{prefix}_rain_days"] = (r >= RAIN_T).groupby(d.week_start).sum().where(g[m["rain"]].count() > 0)
        out[f"{prefix}_heavy_rain_days"] = (r >= HEAVY_T).groupby(d.week_start).sum().where(g[m["rain"]].count() > 0)
        out[f"{prefix}_rain_max_day"] = g[m["rain"]].max()
    if "wind" in m: out[f"{prefix}_wind"] = g[m["wind"]].mean()
    if "dew" in m: out[f"{prefix}_dew"] = g[m["dew"]].mean()
    if "rad" in m: out[f"{prefix}_rad"] = g[m["rad"]].mean()
    # tuần không đủ 7 ngày hoặc thiếu biến chính -> đánh dấu
    key = m.get("tmean", m.get("rain"))
    out[f"{prefix}_complete"] = (g[key].count() == 7)
    return out


def main() -> None:
    power = pd.read_csv(W / "nasa_power_daily.csv", parse_dates=["date"])
    era5 = pd.read_csv(W / "openmeteo_era5_daily.csv", parse_dates=["date"])
    era5l = pd.read_csv(W / "openmeteo_era5_land_daily.csv", parse_dates=["date"])
    chirps = pd.read_csv(W / "chirps_climateserv_point_daily.csv", parse_dates=["date"])
    chirps_poly = pd.read_csv(W / "chirps_climateserv_polygon_daily.csv", parse_dates=["date"])
    wp = agg_source(power, dict(tmean="T2M", tmax="T2M_MAX", tmin="T2M_MIN", rh="RH2M", rain="PRECTOTCORR", wind="WS2M", dew="T2MDEW", rad="ALLSKY_SFC_SW_DWN"), "pw")
    we = agg_source(era5, dict(tmean="temperature_2m_mean", tmax="temperature_2m_max", tmin="temperature_2m_min", rh="relative_humidity_2m_mean", rain="precipitation_sum", wind="wind_speed_10m_mean"), "e5")
    wl = agg_source(era5l, dict(tmean="temperature_2m_mean", tmax="temperature_2m_max", tmin="temperature_2m_min", rh="relative_humidity_2m_mean"), "e5l")
    wc = agg_source(chirps, dict(rain="chirps_precip_mm"), "ch")
    wcp = agg_source(chirps_poly, dict(rain="chirps_precip_mm"), "chp")
    ww = wp.join([we, wl, wc, wcp], how="outer").reset_index()
    ww.to_csv(P / "weekly_weather.csv", index=False)

    # Đối chiếu chéo trên tuần đầy đủ chung
    q: dict = {}
    full = ww[ww.pw_complete & ww.e5_complete]
    def cmp(a, b, name):
        x = full[a]; y = full[b]; ok = x.notna() & y.notna()
        q[name] = {"n_weeks": int(ok.sum()), "pearson_r": float(np.corrcoef(x[ok], y[ok])[0, 1]), "mean_a": float(x[ok].mean()), "mean_b": float(y[ok].mean()),
                   "mean_bias_a_minus_b": float((x[ok] - y[ok]).mean()), "mae_a_vs_b": float((x[ok] - y[ok]).abs().mean())}
    cmp("pw_tmean", "e5_tmean", "POWER_vs_ERA5_tmean"); cmp("pw_tmean", "e5l_tmean", "POWER_vs_ERA5Land_tmean")
    cmp("pw_rh", "e5_rh", "POWER_vs_ERA5_rh"); cmp("pw_rh", "e5l_rh", "POWER_vs_ERA5Land_rh")
    cmp("pw_rain_sum", "e5_rain_sum", "POWER_vs_ERA5_rain"); 
    full = ww[ww.pw_complete & ww.ch_complete]; cmp("pw_rain_sum", "ch_rain_sum", "POWER_vs_CHIRPS_rain")
    full = ww[ww.e5_complete & ww.ch_complete]; cmp("e5_rain_sum", "ch_rain_sum", "ERA5_vs_CHIRPS_rain")
    full = ww[ww.ch_complete & ww.chp_complete]; cmp("ch_rain_sum", "chp_rain_sum", "CHIRPS_point_vs_CHIRPS_polygon_rain")
    cmp("pw_tmax", "e5_tmax", "POWER_vs_ERA5_tmax_weekmax")
    q["daily_rows"] = {"power": len(power), "era5": len(era5), "era5_land": len(era5l), "chirps": len(chirps)}
    q["daily_last_valid"] = {"power_T2M": str(power.loc[power.T2M.notna(), "date"].max().date()), "power_PRECTOTCORR": str(power.loc[power.PRECTOTCORR.notna(), "date"].max().date()),
                             "era5": str(era5.loc[era5.temperature_2m_mean.notna(), "date"].max().date()), "chirps": str(chirps.loc[chirps.chirps_precip_mm.notna(), "date"].max().date())}
    q["weekly_complete_weeks"] = {c: int(ww[c].sum()) for c in ww.columns if c.endswith("_complete")}
    q["annual_rain_mm"] = {src: ww.assign(y=ww.week_start.dt.year).groupby("y")[f"{src}_rain_sum"].sum().round(0).to_dict() for src in ("pw", "e5", "ch", "chp")}
    q["climatology_pw"] = ww.assign(m=ww.week_start.dt.month).groupby("m")[["pw_tmean", "pw_rh", "pw_rain_sum"]].mean().round(2).to_dict()

    # Ghép với ca bệnh
    cases = pd.read_csv(P / "weekly_cases.csv", parse_dates=["week_start"])
    master = cases.merge(ww, on="week_start", how="left")
    master.to_csv(P / "weekly_master.csv", index=False)
    q["master_rows"] = len(master); q["master_weeks_missing_power"] = int(master.pw_tmean.isna().sum())
    (P / "weather_quality.json").write_text(json.dumps(q, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(q, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()

"""Giai đoạn 2 – Tải dữ liệu khí tượng theo ngày (NASA POWER, Open-Meteo/ERA5-Land) có cache và retry.

Chạy: python src/download_weather.py [--source power|openmeteo|all] [--force]
Đầu ra: data/weather/<source>_daily.csv + <source>_meta.json (nguồn, URL, ngày truy xuất, phiên bản API).
Không gửi bất kỳ dữ liệu ca bệnh nào ra ngoài – chỉ gửi tọa độ và khoảng ngày.
"""
from __future__ import annotations
import argparse, json, logging, sys, time
from datetime import date, datetime, timezone
from pathlib import Path
import pandas as pd, requests, yaml

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "configs/config.yaml").read_text(encoding="utf-8"))
OUT = ROOT / "data/weather"; OUT.mkdir(parents=True, exist_ok=True)
(ROOT / "logs").mkdir(exist_ok=True)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(ROOT / "logs/download_weather.log", encoding="utf-8")])
log = logging.getLogger("weather")
UA = {"User-Agent": "trangdai-dengue-forecasting/0.1 (research)"}


def get_json(url: str, params: dict, retries: int = 5, backoff: float = 3.0) -> dict:
    for i in range(retries):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=120)
            if r.status_code == 429:
                raise requests.HTTPError("429 rate limit")
            r.raise_for_status()
            return r.json()
        except Exception as e:  # noqa: BLE001
            wait = backoff * (2 ** i)
            log.warning("Lỗi tải (%s/%s): %s – thử lại sau %.0fs", i + 1, retries, e, wait)
            time.sleep(wait)
    raise RuntimeError(f"Không tải được {url}")


def download_power(force: bool = False) -> pd.DataFrame:
    out = OUT / "nasa_power_daily.csv"
    if out.exists() and not force:
        log.info("Dùng cache %s", out); return pd.read_csv(out, parse_dates=["date"])
    c = CFG["weather"]["nasa_power"]; loc = CFG["location"]
    frames, meta_src = [], []
    # POWER giới hạn ~ 366 ngày/lần cho một số community; tải theo năm để an toàn
    for y in range(int(CFG["weather"]["start"][:4]), int(CFG["weather"]["end"][:4]) + 1):
        s = f"{y}0101"; e = min(date(y, 12, 31), date.fromisoformat(CFG["weather"]["end"])).strftime("%Y%m%d")
        params = dict(parameters=",".join(c["parameters"]), community=c["community"], longitude=loc["longitude"],
                      latitude=loc["latitude"], start=s, end=e, format="JSON")
        d = get_json(c["base_url"], params)
        p = d["properties"]["parameter"]
        df = pd.DataFrame(p); df.index = pd.to_datetime(df.index, format="%Y%m%d"); df.index.name = "date"
        frames.append(df); meta_src.append({"year": y, "header": d.get("header"), "messages": d.get("messages"), "units": d.get("parameters")})
        log.info("POWER %s: %s ngày", y, len(df))
    df = pd.concat(frames).sort_index().reset_index()
    fill = meta_src[0]["header"].get("fill_value", -999.0)
    n_fill = int((df.drop(columns="date") == fill).sum().sum())
    df = df.replace(fill, pd.NA)
    df.to_csv(out, index=False)
    meta = {"source": "NASA POWER Daily API (MERRA-2 / native resolution)", "url": c["base_url"], "params": c, "location": loc,
            "retrieved_utc": datetime.now(timezone.utc).isoformat(), "n_rows": len(df), "n_fill_values_replaced": n_fill,
            "date_min": str(df.date.min().date()), "date_max": str(df.date.max().date()), "per_year": meta_src}
    (OUT / "nasa_power_meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return df


def download_openmeteo(force: bool = False) -> dict[str, pd.DataFrame]:
    c = CFG["weather"]["open_meteo"]; loc = CFG["location"]; res = {}
    for model in c["models"]:
        out = OUT / f"openmeteo_{model}_daily.csv"
        if out.exists() and not force:
            log.info("Dùng cache %s", out); res[model] = pd.read_csv(out, parse_dates=["date"]); continue
        params = dict(latitude=loc["latitude"], longitude=loc["longitude"], start_date=CFG["weather"]["start"], end_date=CFG["weather"]["end"],
                      daily=",".join(c["daily"]), timezone="Asia/Bangkok", models=model)
        d = get_json(c["base_url"], params)
        df = pd.DataFrame(d["daily"]).rename(columns={"time": "date"}); df["date"] = pd.to_datetime(df.date)
        df.to_csv(out, index=False)
        meta = {"source": f"ECMWF {model.upper()} reanalysis (Copernicus C3S) truy xuất qua Open-Meteo Historical Weather API", "url": c["base_url"],
                "params": params, "grid_point_returned": {"lat": d["latitude"], "lon": d["longitude"], "elevation": d.get("elevation")},
                "units": d.get("daily_units"), "retrieved_utc": datetime.now(timezone.utc).isoformat(), "n_rows": len(df),
                "date_min": str(df.date.min().date()), "date_max": str(df.date.max().date()),
                "n_missing_by_var": df.isna().sum().to_dict(),
                "note": "Không tải trực tiếp từ CDS (không có tài khoản CDS trong môi trường này). Open-Meteo phục vụ ERA5 0.25° và ERA5-Land 0.1°; ERA5-Land qua Open-Meteo không có biến mưa."}
        (OUT / f"openmeteo_{model}_meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        log.info("Open-Meteo %s: %s ngày, thiếu: %s", model, len(df), {k: v for k, v in df.isna().sum().items() if v})
        res[model] = df
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--source", default="all"); ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.source in ("power", "all"):
        df = download_power(a.force); print(df.describe().T)
    if a.source in ("openmeteo", "all"):
        for m, df in download_openmeteo(a.force).items(): print(m); print(df.describe().T.round(2))

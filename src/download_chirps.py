"""Tải lượng mưa CHIRPS theo ngày qua ClimateSERV API (SERVIR/NASA) cho một điểm hoặc đa giác.

ClimateSERV datatype 0 = "UCSB CHIRPS Rainfall" (CHIRPS v2.0 daily, 0.05°). Không tải trực tiếp
các GeoTIFF CHIRPS v3.0 toàn cầu từ data.chc.ucsb.edu vì dung lượng (~2.500 file).
Chạy: python src/download_chirps.py [--geometry point|polygon] [--force]
"""
from __future__ import annotations
import argparse, json, logging, sys, time
from datetime import datetime, timezone, date
from pathlib import Path
import pandas as pd, requests, yaml

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "configs/config.yaml").read_text(encoding="utf-8"))
OUT = ROOT / "data/weather"; OUT.mkdir(exist_ok=True, parents=True)
(ROOT / "logs").mkdir(exist_ok=True)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(ROOT / "logs/download_weather.log", encoding="utf-8")])
log = logging.getLogger("chirps")
BASE = "https://climateserv.servirglobal.net/api/"
UA = {"User-Agent": "trangdai-dengue-forecasting/0.1 (research)"}


def _get(path: str, params: dict | None = None, retries: int = 5):
    for i in range(retries):
        try:
            r = requests.get(BASE + path, params=params, headers=UA, timeout=180); r.raise_for_status(); return r.text
        except Exception as e:  # noqa: BLE001
            log.warning("ClimateSERV lỗi (%s/%s): %s", i + 1, retries, e); time.sleep(5 * (i + 1))
    raise RuntimeError("ClimateSERV không phản hồi")


def fetch_range(geom: dict, start: date, end: date) -> pd.DataFrame:
    params = dict(datatype=0, begintime=start.strftime("%m/%d/%Y"), endtime=end.strftime("%m/%d/%Y"), intervaltype=0,
                  operationtype=5, geometry=json.dumps(geom))
    rid = json.loads(_get("submitDataRequest/", params))[0]
    for _ in range(120):
        time.sleep(3)
        prog = json.loads(_get("getDataRequestProgress/", {"id": rid}))[0]
        if prog >= 100: break
        if prog < 0: raise RuntimeError(f"ClimateSERV request {rid} thất bại")
    data = json.loads(_get("getDataFromRequest/", {"id": rid}))["data"]
    df = pd.DataFrame([{"date": pd.Timestamp(x["year"], x["month"], x["day"]), "chirps_precip_mm": x["value"].get("avg"), "nan_frac": x.get("NaN")} for x in data])
    return df


def main(geometry: str, force: bool) -> None:
    out = OUT / f"chirps_climateserv_{geometry}_daily.csv"
    if out.exists() and not force:
        log.info("Dùng cache %s", out); return
    loc = CFG["location"]
    if geometry == "point":
        geom = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}, "geometry": {"type": "Point", "coordinates": [loc["longitude"], loc["latitude"]]}}]}
    else:
        gj = json.loads((ROOT / "data/external/osm_boundaries_trangdai.geojson").read_text(encoding="utf-8"))
        feats = []
        for f in gj["features"]:
            g = f["geometry"]; rings = [g["coordinates"][0]] if g["type"] == "Polygon" else [p[0] for p in g["coordinates"]]
            for ring in rings:
                step = max(1, len(ring) // 70)          # đơn giản hóa ~70 đỉnh để URL < 8 KB (ClimateSERV dùng GET)
                simp = ring[::step]
                if simp[0] != simp[-1]: simp.append(simp[0])
                simp = [[round(x, 5), round(y, 5)] for x, y in simp]
                feats.append({"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [simp]}})
        geom = {"type": "FeatureCollection", "features": feats}
        log.info("Đa giác đơn giản hóa còn %s đỉnh", sum(len(f["geometry"]["coordinates"][0]) for f in feats))
    start = date.fromisoformat(CFG["weather"]["start"]); end = date.fromisoformat(CFG["weather"]["end"])
    frames = []
    for y in range(start.year, end.year + 1):
        s = max(start, date(y, 1, 1)); e = min(end, date(y, 12, 31))
        df = fetch_range(geom, s, e); frames.append(df); log.info("CHIRPS %s: %s ngày", y, len(df))
    df = pd.concat(frames).sort_values("date").reset_index(drop=True)
    df.to_csv(out, index=False)
    meta = {"source": "CHIRPS v2.0 daily (UCSB CHC) qua ClimateSERV API (NASA SERVIR), datatype=0, operation=avg", "url": BASE,
            "geometry": geometry, "geometry_json": geom, "retrieved_utc": datetime.now(timezone.utc).isoformat(), "n_rows": len(df),
            "date_min": str(df.date.min().date()), "date_max": str(df.date.max().date()), "n_missing": int(df.chirps_precip_mm.isna().sum()),
            "note": "CHIRPS v3.0 có trên data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/ nhưng chỉ ở dạng GeoTIFF toàn cầu; chưa tải trong nghiên cứu này."}
    (OUT / f"chirps_climateserv_{geometry}_meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(df.describe().T)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--geometry", default="point", choices=["point", "polygon"]); ap.add_argument("--force", action="store_true")
    a = ap.parse_args(); main(a.geometry, a.force)

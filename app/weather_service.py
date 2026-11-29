"""Khí tượng cho phần mềm: NASA POWER (mặc định), lưu vào CSDL kèm ngày truy xuất, kiểm tra thiếu/độ trễ, gộp tuần.
Chỉ gửi tọa độ + khoảng ngày tới API; không có dữ liệu ca bệnh nào rời máy."""
from __future__ import annotations
import json, sys
from datetime import date, timedelta
from pathlib import Path
import numpy as np, pandas as pd, requests
from app.db import now_iso

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aggregate_weekly import agg_source  # noqa: E402  (tái sử dụng phép gộp tuần đã kiểm định)

POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
POWER_VARS = ["T2M", "T2M_MAX", "T2M_MIN", "RH2M", "PRECTOTCORR", "WS2M", "T2MDEW", "ALLSKY_SFC_SW_DWN"]
POWER_MAP = dict(tmean="T2M", tmax="T2M_MAX", tmin="T2M_MIN", rh="RH2M", rain="PRECTOTCORR", wind="WS2M", dew="T2MDEW", rad="ALLSKY_SFC_SW_DWN")
UA = {"User-Agent": "cdc-sxh-trangdai/1.0 (research)"}


def load_daily(conn, area_id: int, source: str = "POWER") -> pd.DataFrame:
    rows = conn.execute("SELECT date, values_json FROM weather_daily WHERE area_id=? AND source=? ORDER BY date", (area_id, source)).fetchall()
    if not rows: return pd.DataFrame(columns=["date"] + POWER_VARS)
    df = pd.DataFrame([{"date": r[0], **json.loads(r[1])} for r in rows]); df["date"] = pd.to_datetime(df.date)
    return df


def seed_from_csv(conn, area_id: int, csv_path: Path, source: str = "POWER", retrieved_at: str | None = None) -> int:
    """Nạp dữ liệu đã tải trong giai đoạn nghiên cứu (data/weather/nasa_power_daily.csv) để không phải tải lại."""
    df = pd.read_csv(csv_path, parse_dates=["date"]); ts = retrieved_at or now_iso(); n = 0
    for r in df.itertuples(index=False):
        vals = {v: (None if pd.isna(getattr(r, v)) else float(getattr(r, v))) for v in POWER_VARS if hasattr(r, v)}
        conn.execute("INSERT OR IGNORE INTO weather_daily(area_id, source, date, values_json, retrieved_at) VALUES(?,?,?,?,?)", (area_id, source, str(r.date.date()), json.dumps(vals), ts)); n += 1
    conn.execute("INSERT INTO weather_updates(area_id, source, retrieved_at, date_min, date_max, n_rows, status, message) VALUES(?,?,?,?,?,?,?,?)",
                 (area_id, source, ts, str(df.date.min().date()), str(df.date.max().date()), n, "seeded", f"nạp từ {csv_path.name}")); conn.commit()
    return n


def update_power(conn, area_id: int, lat: float, lon: float, start: date | None = None, end: date | None = None, timeout: int = 120) -> dict:
    """Tải phần còn thiếu từ ngày cuối trong CSDL − 10 ngày (POWER có thể hiệu chỉnh lại các ngày gần) đến hôm nay."""
    have = load_daily(conn, area_id)
    start = start or ((have.date.max().date() - timedelta(days=10)) if len(have) else date(2020, 1, 1))
    end = end or date.today()
    params = dict(parameters=",".join(POWER_VARS), community="AG", longitude=lon, latitude=lat, start=start.strftime("%Y%m%d"), end=end.strftime("%Y%m%d"), format="JSON")
    ts = now_iso()
    try:
        r = requests.get(POWER_URL, params=params, headers=UA, timeout=timeout); r.raise_for_status(); d = r.json()
        p = d["properties"]["parameter"]; fill = d.get("header", {}).get("fill_value", -999.0)
        df = pd.DataFrame(p); df.index = pd.to_datetime(df.index, format="%Y%m%d"); df = df.replace(fill, np.nan)
        n = 0
        for dt, row in df.iterrows():
            vals = {v: (None if pd.isna(row.get(v)) else float(row.get(v))) for v in POWER_VARS}
            if all(x is None for x in vals.values()): continue
            conn.execute("INSERT OR REPLACE INTO weather_daily(area_id, source, date, values_json, retrieved_at) VALUES(?,?,?,?,?)", (area_id, "POWER", str(dt.date()), json.dumps(vals), ts)); n += 1
        conn.execute("INSERT INTO weather_updates(area_id, source, retrieved_at, date_min, date_max, n_rows, status, message) VALUES(?,?,?,?,?,?,?,?)",
                     (area_id, "POWER", ts, str(start), str(end), n, "ok", f"API {d.get('header', {}).get('api', {}).get('version', '')}")); conn.commit()
        return {"status": "ok", "n_rows": n, "retrieved_at": ts}
    except Exception as e:  # noqa: BLE001
        conn.execute("INSERT INTO weather_updates(area_id, source, retrieved_at, date_min, date_max, n_rows, status, message) VALUES(?,?,?,?,?,?,?,?)",
                     (area_id, "POWER", ts, str(start), str(end), 0, "error", str(e)[:300])); conn.commit()
        return {"status": "error", "message": str(e), "retrieved_at": ts}


def weekly_power(conn, area_id: int) -> pd.DataFrame:
    """Gộp tuần ISO với tiền tố pw_ (cùng hàm với giai đoạn nghiên cứu)."""
    df = load_daily(conn, area_id)
    if df.empty: return pd.DataFrame(columns=["week_start"])
    return agg_source(df, POWER_MAP, "pw").reset_index()


def weather_status(conn, area_id: int, last_complete_week: pd.Timestamp, n_weeks_required: int = 21) -> dict:
    """Điều kiện dùng thành phần RF F: mọi tuần từ t−20 đến t phải đủ 7 ngày POWER (lag tối đa 12 + cửa sổ 8).
    Trả về trạng thái + ngày dữ liệu cuối + độ trễ công bố ước tính."""
    ww = weekly_power(conn, area_id); daily = load_daily(conn, area_id)
    last_valid = daily.loc[daily.T2M.notna(), "date"].max() if len(daily) else pd.NaT
    need = pd.date_range(last_complete_week - pd.Timedelta(weeks=n_weeks_required - 1), last_complete_week, freq="7D")
    have = ww.set_index("week_start").reindex(need)
    missing = [str(d.date()) for d, ok in have.pw_complete.fillna(False).items() if not ok]
    upd = conn.execute("SELECT retrieved_at, status, message FROM weather_updates WHERE area_id=? ORDER BY id DESC LIMIT 1", (area_id,)).fetchone()
    return {"ok": len(missing) == 0, "missing_weeks": missing, "last_valid_date": str(last_valid.date()) if pd.notna(last_valid) else None,
            "publication_lag_days": int((pd.Timestamp.today().normalize() - last_valid).days) if pd.notna(last_valid) else None,
            "last_update": dict(upd) if upd else None, "source": "NASA POWER (MERRA-2)"}

"""Cơ sở dữ liệu SQLite (thiết kế có thể chuyển sang PostgreSQL: chỉ dùng SQL chuẩn, không dùng tính năng riêng).

Nguyên tắc: dự báo và snapshot dữ liệu là BẤT BIẾN (chỉ INSERT); mọi thay đổi dữ liệu tạo data_version mới.
"""
from __future__ import annotations
import json, os, shutil, sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data" / "app" / "cdc_sxh.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, pw_hash TEXT NOT NULL, salt TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('nhap_lieu','xem_du_bao','quan_tri')), full_name TEXT, active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL, must_change_pw INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL, username TEXT, action TEXT NOT NULL, detail TEXT);
CREATE TABLE IF NOT EXISTS areas (
  id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, name TEXT NOT NULL, lat REAL, lon REAL, active INTEGER NOT NULL DEFAULT 1, note TEXT);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value_json TEXT NOT NULL, updated_at TEXT NOT NULL, updated_by TEXT);
CREATE TABLE IF NOT EXISTS data_versions (
  id INTEGER PRIMARY KEY, area_id INTEGER NOT NULL REFERENCES areas(id), created_at TEXT NOT NULL, username TEXT,
  kind TEXT NOT NULL CHECK(kind IN ('cases','weekly')), source_file TEXT, n_rows INTEGER, data_through_date TEXT NOT NULL,
  checksum TEXT, note TEXT, validation_json TEXT);
CREATE TABLE IF NOT EXISTS cases (
  id INTEGER PRIMARY KEY, data_version_id INTEGER NOT NULL REFERENCES data_versions(id), area_id INTEGER NOT NULL,
  ma_so TEXT NOT NULL, onset_date TEXT NOT NULL, report_date TEXT, dia_ban TEXT, phan_do TEXT, ket_qua_xn TEXT, nghi_trung INTEGER NOT NULL DEFAULT 0,
  khu_vuc TEXT, nhom_tuoi TEXT, gioi TEXT);
CREATE INDEX IF NOT EXISTS ix_cases_version ON cases(data_version_id);
CREATE TABLE IF NOT EXISTS weekly_asof (
  id INTEGER PRIMARY KEY, data_version_id INTEGER NOT NULL REFERENCES data_versions(id), area_id INTEGER NOT NULL,
  week_start TEXT NOT NULL, cases INTEGER NOT NULL, cases_dedup INTEGER NOT NULL, is_complete INTEGER NOT NULL,
  UNIQUE(data_version_id, week_start));
CREATE TABLE IF NOT EXISTS weather_daily (
  area_id INTEGER NOT NULL, source TEXT NOT NULL, date TEXT NOT NULL, values_json TEXT NOT NULL, retrieved_at TEXT NOT NULL,
  PRIMARY KEY(area_id, source, date));
CREATE TABLE IF NOT EXISTS weather_updates (
  id INTEGER PRIMARY KEY, area_id INTEGER NOT NULL, source TEXT NOT NULL, retrieved_at TEXT NOT NULL, date_min TEXT, date_max TEXT,
  n_rows INTEGER, status TEXT NOT NULL, message TEXT);
CREATE TABLE IF NOT EXISTS forecast_runs (
  id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, username TEXT, area_id INTEGER NOT NULL, data_version_id INTEGER NOT NULL,
  issue_date TEXT NOT NULL, last_complete_week TEXT NOT NULL, last_week_confirmed INTEGER NOT NULL,
  model_version TEXT NOT NULL, mode TEXT NOT NULL, config_json TEXT NOT NULL, weather_status TEXT, warnings TEXT,
  status TEXT NOT NULL, app_version TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS forecasts (
  id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES forecast_runs(id), h INTEGER NOT NULL,
  target_week_start TEXT NOT NULL, target_week_end TEXT NOT NULL, point REAL NOT NULL, lo80 REAL, hi80 REAL, lo95 REAL, hi95 REAL,
  model_used TEXT NOT NULL, interval_method TEXT, validation_status TEXT NOT NULL, naive_point REAL, ma2_point REAL, y_last REAL,
  UNIQUE(run_id, h));
CREATE TABLE IF NOT EXISTS alerts (
  id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES forecast_runs(id), created_at TEXT NOT NULL, level TEXT NOT NULL,
  rule TEXT NOT NULL, h INTEGER, value REAL, threshold REAL, message TEXT, mode TEXT NOT NULL DEFAULT 'thu_nghiem', acknowledged_by TEXT, acknowledged_at TEXT);
CREATE TABLE IF NOT EXISTS evaluations (
  id INTEGER PRIMARY KEY, forecast_id INTEGER NOT NULL REFERENCES forecasts(id), data_version_id INTEGER NOT NULL,
  y_true REAL NOT NULL, err REAL NOT NULL, abs_err REAL NOT NULL, in80 INTEGER, in95 INTEGER, evaluated_at TEXT NOT NULL,
  UNIQUE(forecast_id, data_version_id));
CREATE TABLE IF NOT EXISTS simulations (
  id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, username TEXT, area_id INTEGER NOT NULL REFERENCES areas(id),
  t0 TEXT NOT NULL, t1 TEXT NOT NULL, scenario TEXT NOT NULL, factors_json TEXT NOT NULL, last_week_confirmed INTEGER NOT NULL,
  run_ids_json TEXT NOT NULL, n_runs INTEGER NOT NULL, metrics_json TEXT, note TEXT);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def connect(path: str | os.PathLike | None = None) -> sqlite3.Connection:
    p = Path(path or os.environ.get("CDC_SXH_DB", DEFAULT_DB)); p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p), check_same_thread=False); conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON"); conn.execute("PRAGMA journal_mode=WAL"); conn.execute("PRAGMA busy_timeout=10000")
    conn.executescript(SCHEMA); conn.commit()
    _migrate(conn)
    return conn


def _migrate(conn: sqlite3.Connection) -> None:
    """Thêm cột cho CSDL cũ (idempotent). session_version: tăng khi đổi mật khẩu/khóa tài khoản -> phiên cũ hết hiệu lực."""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "session_version" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN session_version INTEGER NOT NULL DEFAULT 1")
    if "locked_until" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN locked_until TEXT")
    conn.commit()


def db_path(conn: sqlite3.Connection) -> Path:
    return Path(conn.execute("PRAGMA database_list").fetchone()[2])


def log_action(conn, username: str | None, action: str, detail: str | dict | None = None) -> None:
    d = json.dumps(detail, ensure_ascii=False, default=str) if isinstance(detail, dict) else detail
    conn.execute("INSERT INTO audit_log(ts, username, action, detail) VALUES(?,?,?,?)", (now_iso(), username, action, d)); conn.commit()


def get_setting(conn, key: str, default=None):
    r = conn.execute("SELECT value_json FROM settings WHERE key=?", (key,)).fetchone()
    return json.loads(r[0]) if r else default


def set_setting(conn, key: str, value, username: str | None = None) -> None:
    conn.execute("INSERT INTO settings(key, value_json, updated_at, updated_by) VALUES(?,?,?,?) ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json, updated_at=excluded.updated_at, updated_by=excluded.updated_by",
                 (key, json.dumps(value, ensure_ascii=False), now_iso(), username)); conn.commit()


def ensure_area(conn, code: str, name: str, lat: float, lon: float, note: str = "") -> int:
    r = conn.execute("SELECT id FROM areas WHERE code=?", (code,)).fetchone()
    if r: return int(r[0])
    cur = conn.execute("INSERT INTO areas(code, name, lat, lon, note) VALUES(?,?,?,?,?)", (code, name, lat, lon, note)); conn.commit()
    return int(cur.lastrowid)


def backup(conn, dest_dir: str | os.PathLike | None = None) -> Path:
    """Sao lưu an toàn bằng API backup của SQLite (nhất quán kể cả khi đang ghi)."""
    src = db_path(conn); dest_dir = Path(dest_dir or src.parent / "backups"); dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{src.stem}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.sqlite"
    bck = sqlite3.connect(str(dest)); conn.backup(bck); bck.close()
    return dest


def restore(backup_file: str | os.PathLike, target: str | os.PathLike | None = None) -> Path:
    """Phục hồi: sao chép file sao lưu vào vị trí CSDL (giữ bản hiện tại thành *.before_restore)."""
    target = Path(target or os.environ.get("CDC_SXH_DB", DEFAULT_DB)); backup_file = Path(backup_file)
    if target.exists(): shutil.copy2(target, target.with_suffix(".before_restore.sqlite"))
    shutil.copy2(backup_file, target)
    for suf in ("-wal", "-shm"):
        p = Path(str(target) + suf)
        if p.exists(): p.unlink()
    return target


def integrity_check(conn) -> dict:
    ok = conn.execute("PRAGMA integrity_check").fetchone()[0]
    counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("users", "data_versions", "cases", "weekly_asof", "forecast_runs", "forecasts", "alerts", "evaluations", "audit_log")}
    orphan_fc = conn.execute("SELECT COUNT(*) FROM forecasts f LEFT JOIN forecast_runs r ON r.id=f.run_id WHERE r.id IS NULL").fetchone()[0]
    return {"integrity": ok, "counts": counts, "orphan_forecasts": orphan_fc}

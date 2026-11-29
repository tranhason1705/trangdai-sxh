"""Dòng lệnh quản trị: khởi tạo CSDL, nạp lịch sử, cập nhật khí tượng, phát dự báo, đánh giá, sao lưu, mô phỏng vận hành hồi cứu.
  python -m app.cli init [--admin-pw ...]        # tạo CSDL, địa bàn Trảng Dài, tài khoản admin, nạp khí tượng POWER đã tải, nạp lịch sử ca bệnh
  python -m app.cli forecast [--confirm-last-week] [--issue-date YYYY-MM-DD]
  python -m app.cli evaluate
  python -m app.cli weather-update
  python -m app.cli backup
  python -m app.cli simulate --t0 2025-06-29 --t1 2025-09-28   # mô phỏng hồi cứu (gắn nhãn), xem reports/INTEGRATION_TEST_RESULTS.md
"""
from __future__ import annotations
import argparse, json, os, sys
from pathlib import Path
import pandas as pd, yaml
from app import APP_VERSION
from app.db import connect, ensure_area, backup, log_action, integrity_check, set_setting
from app.auth import bootstrap_admin, create_user
from app.data_import import validate_cases, save_version, latest_weekly
from app.weather_service import seed_from_csv, update_power
from app.forecast_service import run_forecast, get_run
from app.alerts import evaluate_alerts, DEFAULT_RULES
from app.evaluation import evaluate_pending, evaluated_table, metrics_by_horizon

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "configs/config.yaml").read_text(encoding="utf-8"))
AREA = {"code": "TRANG_DAI", "name": "Phường Trảng Dài, tỉnh Đồng Nai", "lat": CFG["location"]["latitude"], "lon": CFG["location"]["longitude"]}


def load_history_from_workbook(conn, area_id: int, username: str = "system", through: str | None = None, note: str = "") -> int:
    """Nạp workbook nghiên cứu (đã ẩn danh) làm phiên bản dữ liệu. `through` cho phép cắt tại một mốc (mô phỏng hồi cứu)."""
    cb = pd.read_excel(ROOT / "data/raw/TrangDai_SXH_2020-2026.xlsx", sheet_name="CaBenh")
    df = pd.DataFrame({"ma_so": cb.ma_so, "ngay_khoi_benh": pd.to_datetime(cb.ngay_khoi_benh).dt.normalize(), "dia_ban": cb.dia_ban_cu, "nghi_trung": cb.nghi_trung,
                       "phan_do": cb.phan_do, "ket_qua_xn": cb.ket_qua_xn, "khu_vuc": cb.khu_vuc, "nhom_tuoi": cb.nhom_tuoi, "gioi": cb.gioi})
    through_ts = pd.Timestamp(through or CFG["cases"]["data_cutoff"])
    df = df[df.ngay_khoi_benh <= through_ts]
    _, prev = latest_weekly(conn, area_id)
    clean, v = validate_cases(df, through_ts, prev if len(prev) else None)
    if not v.ok: raise RuntimeError(v.errors)
    from app.data_import import aggregate_weekly
    wk = aggregate_weekly(clean, through_ts)
    return save_version(conn, area_id, "cases", wk, through_ts, username, "TrangDai_SXH_2020-2026.xlsx", cases=clean, validation=v, note=note or f"Nạp lịch sử đến {through_ts.date()}")


def load_history_from_demo(conn, area_id: int, username: str = "demo", through: str | None = None, note: str = "") -> int:
    """Nạp DỮ LIỆU GIẢ LẬP (data/demo/demo_cases_synthetic.csv) – chỉ cho demo/review, không phải ca thật."""
    f = ROOT / "data/demo/demo_cases_synthetic.csv"
    if not f.exists():
        from app.demo_data import main as gen; gen()
    df = pd.read_csv(f); df["ngay_khoi_benh"] = pd.to_datetime(df.ngay_khoi_benh)
    through_ts = pd.Timestamp(through or str(df.ngay_khoi_benh.max().date()))
    df = df[df.ngay_khoi_benh <= through_ts]
    _, prev = latest_weekly(conn, area_id)
    clean, v = validate_cases(df, through_ts, prev if len(prev) else None)
    if not v.ok: raise RuntimeError(v.errors)
    from app.data_import import aggregate_weekly
    wk = aggregate_weekly(clean, through_ts)
    return save_version(conn, area_id, "cases", wk, through_ts, username, "demo_cases_synthetic.csv [GIA LAP]", cases=clean, validation=v, note=note or f"[DEMO – DỮ LIỆU GIẢ LẬP] đến {through_ts.date()}")


def cmd_init(a):
    conn = connect(a.db)
    area_id = ensure_area(conn, **AREA, note="Ranh giới OSM relation 8392665; trọng tâm diện tích")
    if a.admin_pw: os.environ["CDC_SXH_ADMIN_PW"] = a.admin_pw
    pw = bootstrap_admin(conn)
    if pw:
        f = Path(conn.execute("PRAGMA database_list").fetchone()[2]).parent / "ADMIN_FIRST_PASSWORD.txt"
        f.write_text(f"Tài khoản: admin\nMật khẩu lần đầu: {pw}\nĐổi mật khẩu ngay sau khi đăng nhập và XÓA file này.\n", encoding="utf-8"); print("Đã tạo admin; mật khẩu lần đầu ghi tại", f)
    set_setting(conn, "alert_rules", DEFAULT_RULES, "system"); set_setting(conn, "area_default", AREA["code"], "system")
    wx = ROOT / "data/weather/nasa_power_daily.csv"
    if wx.exists() and not conn.execute("SELECT 1 FROM weather_daily WHERE area_id=? LIMIT 1", (area_id,)).fetchone():
        meta = json.loads((ROOT / "data/weather/nasa_power_meta.json").read_text(encoding="utf-8")); n = seed_from_csv(conn, area_id, wx, retrieved_at=meta.get("retrieved_utc")); print("Khí tượng POWER nạp", n, "ngày")
    if not a.no_history and not conn.execute("SELECT 1 FROM data_versions WHERE area_id=? LIMIT 1", (area_id,)).fetchone():
        if a.demo or not (ROOT / "data/raw/TrangDai_SXH_2020-2026.xlsx").exists():
            vid = load_history_from_demo(conn, area_id); set_setting(conn, "demo_mode", True, "system"); print("[DEMO] Phiên bản dữ liệu giả lập", vid)
        else:
            vid = load_history_from_workbook(conn, area_id, note="Nạp lịch sử nghiên cứu 2020–13/06/2026"); print("Phiên bản dữ liệu", vid)
    print(json.dumps(integrity_check(conn), ensure_ascii=False)); log_action(conn, "system", "init", {"app": APP_VERSION})


def cmd_forecast(a):
    conn = connect(a.db); area_id = ensure_area(conn, **AREA)
    r = run_forecast(conn, area_id, a.user, data_version_id=a.data_version, issue_date=a.issue_date, last_week_confirmed=a.confirm_last_week, force_fallback=a.fallback, note=a.note or "")
    _, wk = latest_weekly(conn, area_id, r["data_version_id"]); al = evaluate_alerts(conn, r, wk, a.user)
    print(json.dumps({k: v for k, v in r.items() if k != "forecasts"}, ensure_ascii=False, indent=1, default=str))
    print(pd.DataFrame(r["forecasts"])[["h", "target_week_start", "point", "lo80", "hi80", "lo95", "hi95", "validation_status"]].to_string(index=False))
    print("Cảnh báo:", [(x["level"], x["message"]) for x in al])


def cmd_evaluate(a):
    conn = connect(a.db); area_id = ensure_area(conn, **AREA); evaluate_pending(conn, area_id)
    d = evaluated_table(conn, area_id); print(metrics_by_horizon(d).round(2).to_string(index=False) if len(d) else "Chưa có dự báo nào có số thực tế")


def cmd_weather(a):
    conn = connect(a.db); area_id = ensure_area(conn, **AREA); print(update_power(conn, area_id, AREA["lat"], AREA["lon"]))


def cmd_backup(a):
    conn = connect(a.db); print("Sao lưu:", backup(conn))


def cmd_simulate(a):
    """Mô phỏng vận hành HỒI CỨU (app/simulation.py): nạp dữ liệu chỉ đến t0 (dữ liệu đã hoàn thiện), phát dự báo hằng tuần đến t1
    theo kịch bản trễ báo cáo đã chọn, rồi nạp số thực tế đầy đủ và đối chiếu. Kết quả lưu bảng `simulations`."""
    from app.simulation import simulate_operations, SCENARIOS
    conn = connect(a.db); area_id = ensure_area(conn, **AREA)
    res = simulate_operations(conn, area_id, a.user, a.t0, a.t1, scenario=a.scenario, last_week_confirmed=not a.unconfirmed_last_week,
                              progress=lambda i, n, msg: print(msg, flush=True), note=a.note or "")
    print(f"Mô phỏng #{res['sim_id']} – {SCENARIOS[a.scenario]['label']} – {len(res['run_ids'])} lượt, {res['n_evaluated']} dự báo đã đối chiếu")
    print(res["metrics"].round(2).to_string(index=False) if len(res["metrics"]) else "Chưa có dự báo nào có số thực tế")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--db", default=None); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init"); s.add_argument("--admin-pw"); s.add_argument("--no-history", action="store_true"); s.add_argument("--demo", action="store_true", help="nạp dữ liệu GIẢ LẬP thay vì workbook thật")
    s = sub.add_parser("forecast"); s.add_argument("--user", default="cli"); s.add_argument("--data-version", type=int); s.add_argument("--issue-date"); s.add_argument("--confirm-last-week", action="store_true"); s.add_argument("--fallback", action="store_true"); s.add_argument("--note")
    sub.add_parser("evaluate"); sub.add_parser("weather-update"); sub.add_parser("backup")
    s = sub.add_parser("simulate"); s.add_argument("--t0", required=True); s.add_argument("--t1", required=True)
    s.add_argument("--scenario", default="S0_none", choices=["S0_none", "S1_mild", "S2_moderate", "S3_severe"], help="kịch bản trễ báo cáo (giả định)")
    s.add_argument("--unconfirmed-last-week", action="store_true", help="coi tuần cuối chưa chốt (mốc dự báo lùi 1 tuần)"); s.add_argument("--user", default="mophong"); s.add_argument("--note")
    a = ap.parse_args(); {"init": cmd_init, "forecast": cmd_forecast, "evaluate": cmd_evaluate, "weather-update": cmd_weather, "backup": cmd_backup, "simulate": cmd_simulate}[a.cmd](a)

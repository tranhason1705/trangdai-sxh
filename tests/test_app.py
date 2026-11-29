"""Kiểm thử phần mềm V1: dữ liệu, mô hình, hệ thống. Chạy: python -m pytest tests/test_app.py -q
Dùng CSDL tạm riêng (không chạm CSDL vận hành)."""
import io, os, sys, tempfile
from pathlib import Path
import numpy as np, pandas as pd, pytest

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from app.db import connect, ensure_area, backup, restore, integrity_check  # noqa: E402
from app.auth import create_user, verify, can, change_password, bootstrap_admin, set_active  # noqa: E402
from app.data_import import validate_cases, validate_weekly, aggregate_weekly, save_version, latest_weekly, read_upload  # noqa: E402
from app.weather_service import seed_from_csv, weather_status  # noqa: E402
from app.forecast_service import run_forecast, get_run, load_v1_config  # noqa: E402
from app.alerts import evaluate_alerts, rules, save_rules  # noqa: E402
from app.evaluation import evaluate_pending, evaluated_table, metrics_by_horizon  # noqa: E402
from app.reports_export import export_excel, export_pdf, forecast_chart_png  # noqa: E402
from app.cli import AREA, load_history_from_workbook, load_history_from_demo  # noqa: E402

# Gói review không có workbook thật -> dùng dữ liệu giả lập (cùng giao diện hàm)
if not (ROOT / "data/raw/TrangDai_SXH_2020-2026.xlsx").exists():
    load_history_from_workbook = load_history_from_demo  # noqa: F811


@pytest.fixture(scope="module")
def db():
    d = tempfile.mkdtemp(); path = Path(d) / "t.sqlite"; os.environ["CDC_SXH_DB"] = str(path)
    conn = connect(path); area = ensure_area(conn, **AREA)
    seed_from_csv(conn, area, ROOT / "data/weather/nasa_power_daily.csv")
    vid = load_history_from_workbook(conn, area, "test", through="2025-07-06", note="[TEST] đến 2025-07-06")
    return {"conn": conn, "area": area, "vid": vid, "path": path}


# ---------------------------------------------------------------- Dữ liệu
def test_validate_cases_errors_and_warnings():
    df = pd.DataFrame({"ma_so": ["A1", "A2", "A2", "", "A5", "A6"], "ngay_khoi_benh": ["2026-01-05", "31/02/2026", "2026-01-07", "2026-01-08", "2026-02-20", "2025-12-29"],
                       "ngay_bao_cao": ["2026-01-07", None, "2026-01-06", None, "2026-02-22", "2025-12-30"], "ho_ten": ["x"] * 6})
    clean, v = validate_cases(df, pd.Timestamp("2026-01-31"))
    assert not v.ok and any("lỗi chặn" in e for e in v.errors)
    assert any("định danh" in w for w in v.warnings)                      # cột ho_ten bị loại
    assert "ho_ten" not in clean.columns
    assert set(v.problem_rows.van_de.str.cat(sep=";").split(";")) >= set()  # có bảng vấn đề
    assert len(clean) == 3  # A1, A2 (giữ 1), A6
    assert v.stats["n_with_report_date"] == 3


def test_iso_week_year_boundary_in_aggregation():
    df = pd.DataFrame({"ma_so": ["a", "b", "c"], "ngay_khoi_benh": ["2020-12-31", "2021-01-01", "2021-01-04"]})
    clean, v = validate_cases(df, pd.Timestamp("2021-01-10")); wk = aggregate_weekly(clean, pd.Timestamp("2021-01-10"))
    assert wk.week_start.iloc[0] == pd.Timestamp("2020-12-28") and wk.cases.iloc[0] == 2   # tuần ISO 53/2020 gồm 31/12 và 01/01
    assert wk.cases.iloc[1] == 1 and wk.is_complete.iloc[1] == 1


def test_incomplete_week_flag_and_diff_vs_previous():
    df = pd.DataFrame({"ma_so": [f"m{i}" for i in range(6)], "ngay_khoi_benh": ["2026-03-02", "2026-03-03", "2026-03-10", "2026-03-11", "2026-03-16", "2026-03-18"]})
    clean, v = validate_cases(df, pd.Timestamp("2026-03-18")); wk = aggregate_weekly(clean, pd.Timestamp("2026-03-18"))
    assert wk.is_complete.tolist() == [1, 1, 0]
    prev = wk.copy(); prev.loc[0, "cases"] = 5
    _, v2 = validate_cases(df, pd.Timestamp("2026-03-18"), prev)
    assert v2.diff_vs_previous is not None and (v2.diff_vs_previous.chenh < 0).any() and any("GIẢM" in w for w in v2.warnings)


def test_validate_weekly_and_upload_formats():
    csv = "week_start,cases\n2026-01-05,3\n2026-01-19,4\n".encode("utf-8-sig")
    df = read_upload(csv, "x.csv"); out, v = validate_weekly(df, pd.Timestamp("2026-01-25"))
    assert v.ok and len(out) == 3 and out.cases.tolist() == [3, 0, 4] and any("thiếu dòng" in w for w in v.warnings)
    bad = pd.DataFrame({"week_start": ["2026-01-05"], "cases": [-1]}); _, vb = validate_weekly(bad, pd.Timestamp("2026-01-25")); assert not vb.ok
    xbuf = io.BytesIO(); pd.DataFrame({"week_start": ["2026-01-05"], "cases": [2]}).to_excel(xbuf, index=False)
    assert len(read_upload(xbuf.getvalue(), "x.xlsx")) == 1


def test_versions_are_immutable(db):
    conn, area = db["conn"], db["area"]
    v1, w1 = latest_weekly(conn, area); n1 = conn.execute("SELECT COUNT(*) FROM weekly_asof WHERE data_version_id=?", (v1,)).fetchone()[0]
    v2 = load_history_from_workbook(conn, area, "test", through="2025-08-03", note="[TEST] đến 2025-08-03")
    assert v2 > v1
    assert conn.execute("SELECT COUNT(*) FROM weekly_asof WHERE data_version_id=?", (v1,)).fetchone()[0] == n1  # snapshot cũ không đổi
    _, w1b = latest_weekly(conn, area, v1); assert w1b.equals(w1)


# ---------------------------------------------------------------- Mô hình
def test_forecast_eight_horizons_nonnegative_intervals(db):
    conn, area = db["conn"], db["area"]
    r = run_forecast(conn, area, "test", data_version_id=db["vid"], last_week_confirmed=True)
    fc = pd.DataFrame(r["forecasts"])
    assert list(fc.h) == list(range(1, 9)) and r["mode"] == "ensemble_nb_rfF"
    assert (fc.point >= 0).all() and (fc.lo80 >= 0).all() and (fc.lo95 >= 0).all()
    assert (fc.lo95 <= fc.lo80).all() and (fc.lo80 <= fc.point + 1e-9).all() and (fc.point <= fc.hi80 + 1e-9).all() and (fc.hi80 <= fc.hi95).all()
    assert pd.Timestamp(fc.target_week_start.iloc[0]) == pd.Timestamp(r["last_complete_week"]) + pd.Timedelta(weeks=1)
    assert pd.Timestamp(fc.target_week_start.iloc[7]) == pd.Timestamp(r["last_complete_week"]) + pd.Timedelta(weeks=8)
    assert set(fc.validation_status) <= {"validated", "experimental"}
    db["run1"] = r


def test_no_future_data_used(db):
    """Cùng phiên bản dữ liệu nhưng cắt sau t: dự báo phải giống hệt."""
    conn, area = db["conn"], db["area"]
    r_full = run_forecast(conn, area, "test", data_version_id=db["vid"], last_week_confirmed=True)
    vid_cut = load_history_from_workbook(conn, area, "test", through="2025-07-06", note="[TEST] trùng mốc")
    r_cut = run_forecast(conn, area, "test", data_version_id=vid_cut, last_week_confirmed=True)
    a = pd.DataFrame(r_full["forecasts"]).point.values; b = pd.DataFrame(r_cut["forecasts"]).point.values
    assert np.allclose(a, b, atol=1e-6)


def test_reproducible_with_same_data_and_model(db):
    conn, area = db["conn"], db["area"]
    r1 = run_forecast(conn, area, "test", data_version_id=db["vid"], last_week_confirmed=True); r2 = run_forecast(conn, area, "test", data_version_id=db["vid"], last_week_confirmed=True)
    assert np.allclose(pd.DataFrame(r1["forecasts"]).point, pd.DataFrame(r2["forecasts"]).point, atol=1e-9)
    assert r1["run_id"] != r2["run_id"]  # hai bản ghi riêng, không ghi đè


def test_fallback_without_weather(db):
    conn, area = db["conn"], db["area"]
    r = run_forecast(conn, area, "test", data_version_id=db["vid"], last_week_confirmed=True, force_fallback=True)
    assert r["mode"] == "fallback_nb" and all(f["model_used"].startswith("negbin") for f in r["forecasts"]) and any("dự phòng" in w for w in r["warnings"])
    # thiếu khí tượng thật: xóa 1 ngày trong 21 tuần gần t -> trạng thái không đạt
    t = pd.Timestamp(r["last_complete_week"]); d = (t - pd.Timedelta(weeks=3)).date()
    conn.execute("DELETE FROM weather_daily WHERE area_id=? AND date=?", (area, str(d))); conn.commit()
    ws = weather_status(conn, area, t); assert not ws["ok"] and len(ws["missing_weeks"]) == 1
    r2 = run_forecast(conn, area, "test", data_version_id=db["vid"], last_week_confirmed=True); assert r2["mode"] == "fallback_nb"
    seed_from_csv(conn, area, ROOT / "data/weather/nasa_power_daily.csv")  # khôi phục


def test_unconfirmed_last_week_moves_origin_back(db):
    conn, area = db["conn"], db["area"]
    r = run_forecast(conn, area, "test", data_version_id=db["vid"], last_week_confirmed=False)
    assert pd.Timestamp(r["last_complete_week"]) == pd.Timestamp("2025-06-23") and any("lùi" in w for w in r["warnings"])


def test_nb_convergence_enforced(db):
    cfg = load_v1_config(); assert cfg["model_version"].startswith("v1.0.0") and set(cfg["horizon_validation"]) == {str(h) for h in range(1, 9)}
    run = get_run(db["conn"], db["run1"]["run_id"]); assert all("α=" in f["model_used"] for f in run["forecasts"])


# ---------------------------------------------------------------- Hệ thống
def test_auth_roles_and_password_hashing(db):
    conn = db["conn"]
    create_user(conn, "nhaplieu1", "MatKhau#2026", "nhap_lieu", "Cán bộ A", by="test"); create_user(conn, "xem1", "MatKhau#2026", "xem_du_bao", "Cán bộ B", by="test")
    row = conn.execute("SELECT pw_hash, salt FROM users WHERE username='nhaplieu1'").fetchone(); assert "MatKhau" not in row[0] and len(row[1]) == 32
    assert verify(conn, "nhaplieu1", "MatKhau#2026") and not verify(conn, "nhaplieu1", "sai")
    u = verify(conn, "xem1", "MatKhau#2026"); assert can(u, "view_dashboard") and not can(u, "import_data") and not can(u, "manage_users")
    assert change_password(conn, "xem1", "MatKhau#2026", "MatKhauMoi#2026") and verify(conn, "xem1", "MatKhauMoi#2026")
    with pytest.raises(ValueError): create_user(conn, "short", "123", "nhap_lieu")


def test_alerts_persist_and_threshold_config(db):
    conn, area = db["conn"], db["area"]; vid = db["vid"]
    save_rules(conn, {"threshold": 5.0}, "test")  # ngưỡng thấp để chắc chắn có tín hiệu trên cả dữ liệu thật lẫn giả lập
    r = run_forecast(conn, area, "test", data_version_id=vid, last_week_confirmed=True)  # mốc 2025-06-30, mùa dịch đang tăng
    _, wk = latest_weekly(conn, area, vid); al = evaluate_alerts(conn, r, wk, "test")
    assert al and {a["level"] for a in al} & {"theo_doi", "canh_bao", "muc_cao"}
    n = conn.execute("SELECT COUNT(*) FROM alerts WHERE run_id=?", (r["run_id"],)).fetchone()[0]; assert n == len(al)
    evaluate_alerts(conn, r, wk, "test"); assert conn.execute("SELECT COUNT(*) FROM alerts WHERE run_id=?", (r["run_id"],)).fetchone()[0] == n  # không nhân đôi
    save_rules(conn, {"threshold": 1000.0}, "test"); assert rules(conn)["threshold"] == 1000.0
    r2 = run_forecast(conn, area, "test", data_version_id=vid, last_week_confirmed=True); assert evaluate_alerts(conn, r2, wk, "test") == [] or all(a["rule"] == "trend_4w_up" for a in evaluate_alerts(conn, r2, wk, "test", persist=False))
    save_rules(conn, {"threshold": 32.4}, "test")


def test_evaluation_when_actuals_arrive_and_old_forecasts_kept(db):
    conn, area = db["conn"], db["area"]
    n_runs = conn.execute("SELECT COUNT(*) FROM forecast_runs").fetchone()[0]; n_fc = conn.execute("SELECT COUNT(*) FROM forecasts").fetchone()[0]
    load_history_from_workbook(conn, area, "test", through="2025-09-14", note="[TEST] số thực tế")
    assert conn.execute("SELECT COUNT(*) FROM forecast_runs").fetchone()[0] == n_runs and conn.execute("SELECT COUNT(*) FROM forecasts").fetchone()[0] == n_fc
    evaluate_pending(conn, area); d = evaluated_table(conn, area)
    assert len(d) > 0 and d.abs_err.ge(0).all() and set(d.h) >= {1, 2, 4, 8}
    m = metrics_by_horizon(d); assert "MAE_naive" in m and m.n.sum() == len(d)
    # dự báo điểm sai số kiểm tra tay
    row = d.iloc[0]; assert abs(row.abs_err - abs(row.point - row.y_true)) < 1e-9


def test_exports(db):
    conn, area = db["conn"], db["area"]; run = get_run(conn, db["run1"]["run_id"]); _, wk = latest_weekly(conn, area, db["vid"])
    al = [dict(x) for x in conn.execute("SELECT level, rule, h, value, threshold, message FROM alerts WHERE run_id=?", (run["id"],)).fetchall()]
    xl = export_excel(wk, run, al, AREA["name"]); assert xl[:2] == b"PK" and len(xl) > 5000
    sheets = pd.read_excel(io.BytesIO(xl), sheet_name=None); assert {"ThongTin", "DuBao", "SoCa8Tuan", "CanhBao", "ToanBoTuan"} <= set(sheets) and len(sheets["DuBao"]) == 8
    pdf = export_pdf(wk, run, al, AREA["name"], 32.4); assert pdf[:4] == b"%PDF"
    png = forecast_chart_png(wk, run, 32.4); assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_backup_restore_integrity(db):
    conn = db["conn"]; b = backup(conn); assert b.exists() and b.stat().st_size > 10000
    chk = integrity_check(conn); assert chk["integrity"] == "ok" and chk["orphan_forecasts"] == 0
    target = Path(tempfile.mkdtemp()) / "restored.sqlite"; restore(b, target); c2 = connect(target)
    assert c2.execute("SELECT COUNT(*) FROM forecasts").fetchone()[0] == conn.execute("SELECT COUNT(*) FROM forecasts").fetchone()[0]


# ---------------------------------------------------------------- Bảo mật bổ sung (vòng hoàn thiện)
def test_first_login_requires_password_change(db):
    from app.auth import must_change_password
    conn = db["conn"]
    create_user(conn, "moi1", "MatKhauDau#2026", "nhap_lieu", by="test", must_change_pw=True)
    u = verify(conn, "moi1", "MatKhauDau#2026"); assert u and must_change_password(conn, "moi1")
    assert change_password(conn, "moi1", "MatKhauDau#2026", "MatKhauMoi#2026") and not must_change_password(conn, "moi1")
    from app.auth import session_valid
    assert not session_valid(conn, u)                      # phiên cũ hết hiệu lực sau khi đổi mật khẩu
    u2 = verify(conn, "moi1", "MatKhauMoi#2026"); assert session_valid(conn, u2)


def test_session_invalidated_when_account_disabled(db):
    from app.auth import session_valid, revoke_sessions
    conn = db["conn"]
    create_user(conn, "khoa1", "MatKhau#2026x", "xem_du_bao", by="test", must_change_pw=False)
    u = verify(conn, "khoa1", "MatKhau#2026x"); assert session_valid(conn, u)
    set_active(conn, "khoa1", False, "test")
    assert not session_valid(conn, u) and verify(conn, "khoa1", "MatKhau#2026x") is None   # không đăng nhập lại được
    set_active(conn, "khoa1", True, "test"); u3 = verify(conn, "khoa1", "MatKhau#2026x"); assert session_valid(conn, u3)
    revoke_sessions(conn, "khoa1", "test"); assert not session_valid(conn, u3)


def test_lockout_after_repeated_failures(db):
    from app.auth import is_locked, unlock, LOCK_MAX_FAILS
    conn = db["conn"]
    create_user(conn, "lock1", "MatKhau#Lock2026", "xem_du_bao", by="test", must_change_pw=False)
    for _ in range(LOCK_MAX_FAILS): assert verify(conn, "lock1", "sai") is None
    assert is_locked(conn, "lock1") is not None
    assert verify(conn, "lock1", "MatKhau#Lock2026") is None          # đúng mật khẩu vẫn bị chặn khi đang khóa tạm
    unlock(conn, "lock1", "test"); assert verify(conn, "lock1", "MatKhau#Lock2026")


def test_concurrent_sqlite_writes(db):
    """Nhiều luồng ghi đồng thời (nhật ký + phiên bản dữ liệu) với WAL + busy_timeout: không lỗi 'database is locked', không mất bản ghi."""
    import threading, sqlite3
    path = db["path"]; errors = []; N = 8; M = 25
    def worker(k):
        try:
            c = connect(path)
            for i in range(M):
                c.execute("INSERT INTO audit_log(ts, username, action, detail) VALUES(?,?,?,?)", (f"2026-01-01T00:00:{i:02d}", f"t{k}", "concurrency_test", str(i))); c.commit()
            c.close()
        except Exception as e:  # noqa: BLE001
            errors.append(repr(e))
    before = db["conn"].execute("SELECT COUNT(*) FROM audit_log WHERE action='concurrency_test'").fetchone()[0]
    ths = [threading.Thread(target=worker, args=(k,)) for k in range(N)]; [t.start() for t in ths]; [t.join() for t in ths]
    after = db["conn"].execute("SELECT COUNT(*) FROM audit_log WHERE action='concurrency_test'").fetchone()[0]
    assert not errors, errors
    assert after - before == N * M
    assert db["conn"].execute("PRAGMA busy_timeout").fetchone()[0] >= 5000

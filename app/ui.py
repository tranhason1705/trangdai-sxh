"""Giao diện Streamlit – Phần mềm hỗ trợ giám sát và dự báo SXHD (V1 thử nghiệm).
Chạy: streamlit run app/ui.py
Lý do chọn Streamlit: ứng dụng nội bộ, một máy chủ Python, không cần đội front-end; mọi logic nghiệp vụ nằm trong app/*.py
(không phụ thuộc Streamlit) nên có thể thay giao diện bằng web app/REST sau này mà không viết lại lõi."""
from __future__ import annotations
import io, json, sys
from datetime import date
from pathlib import Path
import pandas as pd, numpy as np
import streamlit as st
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from app import APP_VERSION
from app.db import connect, ensure_area, log_action, backup, integrity_check, get_setting, set_setting, now_iso
from app.auth import verify, can, ROLES, create_user, change_password, set_active, bootstrap_admin, session_valid, must_change_password, is_locked, unlock, revoke_sessions
from app.data_import import read_upload, validate_cases, validate_weekly, aggregate_weekly, save_version, latest_weekly
from app.weather_service import weather_status, update_power
from app.forecast_service import run_forecast, latest_run, get_run, load_v1_config
from app.alerts import evaluate_alerts, rules, save_rules, LEVELS, overall_level, alert_history, trend, alert_performance
from app.evaluation import evaluate_pending, evaluated_table, metrics_by_horizon, accuracy_over_time
from app.reports_export import export_excel, export_pdf, forecast_chart_png
from app.simulation import SCENARIOS, simulate_operations, list_simulations, get_simulation, simulation_runs, playback_frame, compare_simulations
from app.cli import AREA

st.set_page_config(page_title="Giám sát & dự báo SXHD – Trảng Dài", page_icon="🦟", layout="wide")
CSS = """<style>
:root{--c1:#1f6f8b;--c2:#e8f1f5;--ok:#2e7d32;--warn:#b26a00;--danger:#c62828}
.block-container{padding-top:1.2rem;max-width:1400px}
.kpi{border:1px solid #dde5ea;border-radius:12px;padding:12px 16px;background:#fff;min-height:96px}
.kpi .t{color:#55636b;font-size:13px}.kpi .v{font-size:26px;font-weight:700;color:#1f2d35;white-space:nowrap}.kpi .s{font-size:12px;color:#6b7a83}
.badge{display:inline-block;padding:4px 10px;border-radius:999px;font-weight:600;font-size:13px}
.b-ok{background:#e6f4ea;color:#1e6b2e}.b-warn{background:#fff4e0;color:#8a5200}.b-danger{background:#fdecea;color:#9b1c1c}.b-info{background:#e8f1f5;color:#1f4f66}
.note{background:#f6f8fa;border-left:4px solid #1f6f8b;padding:8px 12px;border-radius:6px;font-size:13px}
.trial{background:#fff8e1;border-left:4px solid #b26a00;padding:8px 12px;border-radius:6px;font-size:13px}
h1,h2,h3{color:#1f2d35}
</style>"""
st.markdown(CSS, unsafe_allow_html=True)


@st.cache_resource
def get_conn():
    conn = connect(); bootstrap_admin(conn); return conn


conn = get_conn(); AREA_ID = ensure_area(conn, **AREA)


def user():
    """Người dùng hiện tại; mỗi lần tương tác kiểm tra lại tài khoản còn active và phiên chưa bị thu hồi."""
    u = st.session_state.get("user")
    if u and not session_valid(conn, u):
        st.session_state.pop("user", None); st.session_state["session_ended"] = "Phiên đăng nhập đã kết thúc (tài khoản bị khóa, đổi mật khẩu hoặc quản trị viên thu hồi). Vui lòng đăng nhập lại."
        return None
    return u


def login_box():
    st.markdown("## 🦟 Phần mềm hỗ trợ giám sát và dự báo sốt xuất huyết")
    st.caption(f"Phường Trảng Dài, tỉnh Đồng Nai · Phiên bản thử nghiệm {APP_VERSION} · Dùng nội bộ, không tự động ra quyết định can thiệp")
    if get_setting(conn, "demo_mode", False): st.warning("🧪 BẢN DEMO – dữ liệu trong hệ thống này là DỮ LIỆU GIẢ LẬP (sinh ngẫu nhiên), không phải ca bệnh thật.")
    if st.session_state.get("session_ended"): st.warning(st.session_state.pop("session_ended"))
    with st.form("login"):
        u = st.text_input("Tên đăng nhập"); p = st.text_input("Mật khẩu", type="password"); ok = st.form_submit_button("Đăng nhập", type="primary")
    if ok:
        rec = verify(conn, u, p)
        if rec: st.session_state["user"] = rec; st.rerun()
        else:
            lk = is_locked(conn, u.strip().lower())
            st.error("Tài khoản đang bị khóa tạm sau nhiều lần đăng nhập sai. Thử lại sau 15 phút hoặc liên hệ quản trị viên." if lk else "Sai tên đăng nhập hoặc mật khẩu.")
    st.markdown('<div class="note">Tài khoản do quản trị viên cấp. Dữ liệu ca bệnh được lưu ẩn danh trên máy chủ nội bộ; không gửi ra dịch vụ bên ngoài.</div>', unsafe_allow_html=True)


def badge(level: str) -> str:
    cls = {"binh_thuong": "b-ok", "theo_doi": "b-warn", "canh_bao": "b-danger", "muc_cao": "b-danger"}[level]
    return f'<span class="badge {cls}">{LEVELS[level][1]} {LEVELS[level][0]}</span>'


def kpi(col, title, value, sub=""):
    col.markdown(f'<div class="kpi"><div class="t">{title}</div><div class="v">{value}</div><div class="s">{sub}</div></div>', unsafe_allow_html=True)


def forecast_figure(weekly: pd.DataFrame, run: dict, thr: float, n_hist: int) -> go.Figure:
    t = pd.Timestamp(run["last_complete_week"]); hist = weekly[(weekly.week_start <= t) & (weekly.is_complete == 1)].tail(n_hist)
    fc = pd.DataFrame(run["forecasts"]); fc["tw"] = pd.to_datetime(fc.target_week_start)
    fig = go.Figure()
    x_band = pd.concat([fc.tw, fc.tw[::-1]])
    fig.add_trace(go.Scatter(x=x_band, y=pd.concat([fc.hi95, fc.lo95[::-1]]), fill="toself", fillcolor="rgba(31,111,139,0.12)", line=dict(width=0), mode="lines", name="Khoảng dự báo 95%", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x_band, y=pd.concat([fc.hi80, fc.lo80[::-1]]), fill="toself", fillcolor="rgba(31,111,139,0.30)", line=dict(width=0), mode="lines", name="Khoảng dự báo 80%", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=hist.week_start, y=hist.cases, mode="lines+markers", name="Số ca thực tế", line=dict(color="#1f2d35", width=2.2), hovertemplate="Tuần %{x|%d/%m/%Y}: %{y} ca<extra></extra>"))
    fig.add_trace(go.Scatter(x=pd.concat([pd.Series([t]), fc.tw]), y=pd.concat([pd.Series([float(hist.cases.iloc[-1])]), fc.point]), mode="lines+markers", name="Dự báo trung tâm",
                             line=dict(color="#1f6f8b", width=2.2, dash="dash"), hovertemplate="Tuần %{x|%d/%m/%Y}: %{y:.1f} ca<extra></extra>"))
    fig.add_vrect(x0=t + pd.Timedelta(days=3.5), x1=fc.tw.max() + pd.Timedelta(days=6), fillcolor="#f3f7f9", opacity=0.5, line_width=0, annotation_text="Phần dự báo", annotation_position="top left")
    fig.add_hline(y=thr, line=dict(color="#c62828", dash="dot"), annotation_text=f"Ngưỡng theo dõi {thr:.0f} ca/tuần", annotation_position="top right")
    fig.update_layout(template="plotly_white", height=430, margin=dict(l=10, r=10, t=30, b=10), legend=dict(orientation="h", y=-0.15), yaxis_title="Số ca / tuần", xaxis_title="Tuần (thứ Hai)", hovermode="x unified")
    return fig


# ------------------------------------------------------------------ Màn hình 1
def page_dashboard():
    vid, weekly = latest_weekly(conn, AREA_ID); run = latest_run(conn, AREA_ID); R = rules(conn)
    st.markdown("## Tổng quan giám sát và dự báo")
    if get_setting(conn, "demo_mode", False): st.warning("🧪 BẢN DEMO – toàn bộ số liệu là DỮ LIỆU GIẢ LẬP sinh ngẫu nhiên, không phải ca bệnh thật của phường Trảng Dài.")
    if weekly.empty:
        st.info("Chưa có dữ liệu. Vào mục Nhập liệu để tải dữ liệu ca bệnh."); return
    dv = conn.execute("SELECT * FROM data_versions WHERE id=?", (vid,)).fetchone()
    comp = weekly[weekly.is_complete == 1]; t_last = comp.week_start.max(); iso = t_last.isocalendar()
    tr = trend(weekly, t_last)
    alerts = []
    if run:
        alerts = [dict(r) for r in conn.execute("SELECT level, rule, h, value, threshold, message FROM alerts WHERE run_id=?", (run["id"],)).fetchall()]
    lvl = overall_level(alerts)
    c = st.columns([1.6, 1, 1, 1, 1, 1.3])
    c[0].markdown(f"**📍 {AREA['name']}**<br><span style='color:#6b7a83;font-size:13px'>Dữ liệu cập nhật: {dv['data_through_date']} (phiên bản #{vid}, {dv['created_at'][:16].replace('T',' ')} UTC)</span>", unsafe_allow_html=True)
    kpi(c[1], "Tuần dịch tễ hiện tại", f"T{iso.week}·{iso.year}", f"bắt đầu {t_last.date().strftime('%d/%m/%Y')}")
    kpi(c[2], "Số ca tuần gần nhất", int(comp.cases.iloc[-1]), "theo ngày khởi bệnh")
    kpi(c[3], "Tổng 4 tuần gần nhất", tr["last4"], f"4 tuần trước: {tr['prev4']}")
    arrow = {"tăng": "📈 tăng", "giảm": "📉 giảm", "ổn định": "➡️ ổn định"}[tr["label"]]
    kpi(c[4], "Xu hướng 4 tuần", arrow, f"tỷ lệ {tr['ratio']:.2f}" if tr["ratio"] else "")
    c[5].markdown(f"<div class='kpi'><div class='t'>Mức tín hiệu nguy cơ (thử nghiệm)</div><div style='margin-top:6px'>{badge(lvl)}</div><div class='s'>ngưỡng {R['threshold']:.0f} ca – {'ngưỡng chính thức CDC' if R.get('official') else 'ngưỡng nghiên cứu, chưa chính thức'}</div></div>", unsafe_allow_html=True)
    st.write("")
    if not run:
        st.warning("Chưa có dự báo nào. Vào mục Nhập liệu → Phát dự báo mới."); return
    # trạng thái dữ liệu
    w = run["warnings"]; mode_txt = "Ensemble NB + RF F (đầy đủ)" if run["mode"].startswith("ensemble") else "Dự phòng Negative Binomial (thiếu khí tượng)"
    st.markdown(f"<div class='trial'>⚠️ <b>Chế độ thử nghiệm.</b> Dự báo phát {run['issue_date']} từ tuần chốt <b>{run['last_complete_week']}</b> · mô hình {run['model_version']} · {mode_txt}. "
                + ("Tuần cuối đã được xác nhận đầy đủ." if run["last_week_confirmed"] else "Tuần vừa kết thúc chưa xác nhận nên mốc dự báo lùi một tuần.") + "</div>", unsafe_allow_html=True)
    n_hist = st.radio("Số tuần lịch sử hiển thị", [26, 52], horizontal=True, index=0, label_visibility="collapsed")
    st.plotly_chart(forecast_figure(weekly, run, float(R["threshold"]), n_hist), use_container_width=True)
    left, right = st.columns([1.3, 1])
    with left:
        st.markdown("#### Dự báo 8 tuần tới")
        fc = pd.DataFrame(run["forecasts"])
        tb = pd.DataFrame({"Tuần": [f"+{h}" for h in fc.h], "Tuần đích": [f"{pd.Timestamp(a).strftime('%d/%m')}–{pd.Timestamp(b).strftime('%d/%m/%Y')}" for a, b in zip(fc.target_week_start, fc.target_week_end)],
                           "Dự báo (ca)": fc.point.round(0).astype(int), "Khoảng 80%": [f"{a:.0f} – {b:.0f}" for a, b in zip(fc.lo80, fc.hi80)], "Khoảng 95%": [f"{a:.0f} – {b:.0f}" for a, b in zip(fc.lo95, fc.hi95)],
                           "Kiểm định": fc.validation_status.map({"validated": "✔ hồi cứu", "experimental": "thử nghiệm"}), "Vượt ngưỡng?": ["⚠ có" if p >= R["threshold"] else "" for p in fc.point]})
        st.dataframe(tb, hide_index=True, use_container_width=True)
        st.markdown("<div class='note'>ℹ️ Dự báo từ tuần +5 đến +8 hiện chủ yếu phục vụ theo dõi <b>xu hướng mùa</b>; chưa đủ tin cậy để dự đoán <b>biên độ đỉnh dịch</b> (kết quả kiểm định hồi cứu 2025). Số ca các tuần gần nhất có thể còn tăng do báo cáo trễ.</div>", unsafe_allow_html=True)
    with right:
        st.markdown("#### Chi tiết một tuần dự báo")
        h = st.selectbox("Chọn tuần", list(range(1, 9)), format_func=lambda x: f"Tuần +{x}")
        r = fc[fc.h == h].iloc[0]
        st.markdown(f"""<div class='kpi'><div class='t'>Tuần đích {r.target_week_start} → {r.target_week_end}</div><div class='v'>{r.point:.0f} ca</div>
        <div class='s'>Khoảng 80%: {r.lo80:.0f} – {r.hi80:.0f} · Khoảng 95%: {r.lo95:.0f} – {r.hi95:.0f}</div>
        <div class='s'>Mô hình: {r.model_used}</div><div class='s'>Phát lúc: {run['created_at'][:16].replace('T',' ')} UTC · Phiên bản dữ liệu #{run['data_version_id']}</div>
        <div class='s'>Độ bất định: khoảng 80% rộng {r.hi80 - r.lo80:.0f} ca{' – cao, dùng để tham khảo xu hướng' if h >= 5 else ''}</div></div>""", unsafe_allow_html=True)
        st.markdown("#### Tín hiệu nguy cơ (thử nghiệm)")
        if alerts:
            for a in alerts: st.markdown(f"{badge(a['level'])} {a['message']}", unsafe_allow_html=True)
        else: st.markdown(badge("binh_thuong") + " Không có tín hiệu vượt ngưỡng ở 1–4 tuần tới.", unsafe_allow_html=True)
        st.caption("Tín hiệu chỉ để ghi nhận và đánh giá trong giai đoạn thử nghiệm, không tự động kích hoạt can thiệp.")
        if w:
            with st.expander("Cảnh báo về dữ liệu và độ tin cậy"):
                for x in w: st.write("• " + x)
    if can(user(), "export"):
        st.markdown("#### Xuất báo cáo")
        ev = evaluated_table(conn, AREA_ID, 26); em = metrics_by_horizon(ev) if len(ev) else None; ah = alert_history(conn, AREA_ID, 100)
        cx = st.columns(3)
        cx[0].download_button("⬇ Excel tổng hợp", export_excel(weekly, run, alerts, AREA["name"], em, ah), file_name=f"SXH_TrangDai_duabao_{run['issue_date']}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        cx[1].download_button("⬇ Báo cáo tuần (PDF)", export_pdf(weekly, run, alerts, AREA["name"], float(R["threshold"]), em), file_name=f"SXH_TrangDai_baocao_{run['issue_date']}.pdf", mime="application/pdf")
        cx[2].download_button("⬇ Biểu đồ (PNG)", forecast_chart_png(weekly, run, float(R["threshold"])), file_name=f"SXH_TrangDai_bieudo_{run['issue_date']}.png", mime="image/png")


# ------------------------------------------------------------------ Màn hình 2
def page_import():
    st.markdown("## Nhập liệu và quản lý dữ liệu")
    if not can(user(), "import_data"): st.warning("Tài khoản của bạn chỉ có quyền xem."); return
    vid, prev = latest_weekly(conn, AREA_ID)
    tab1, tab2, tab3, tab4 = st.tabs(["📄 Tải file ca bệnh", "🧮 Nhập số ca theo tuần", "🗂 Phiên bản dữ liệu", "🌦 Khí tượng & phát dự báo"])
    with tab1:
        st.markdown("<div class='note'>File CSV/Excel mỗi dòng một ca, cột bắt buộc <b>ma_so</b>, <b>ngay_khoi_benh</b>; tùy chọn <b>ngay_bao_cao</b> (ngày nhập hệ thống), dia_ban, nghi_trung, phan_do, ket_qua_xn, khu_vuc, nhom_tuoi, gioi. Các cột định danh cá nhân (họ tên, ngày sinh, điện thoại, địa chỉ, CCCD) sẽ bị loại bỏ tự động.</div>", unsafe_allow_html=True)
        up = st.file_uploader("Chọn file", type=["csv", "xlsx", "xls"], key="up_cases")
        through = st.date_input("Dữ liệu đầy đủ đến ngày (mốc chốt)", value=date.today(), key="thr_cases", help="Các tuần kết thúc sau ngày này được coi là chưa hoàn chỉnh")
        if up is not None:
            try:
                raw = read_upload(up.getvalue(), up.name); clean, v = validate_cases(raw, pd.Timestamp(through), prev if len(prev) else None)
            except Exception as e:  # noqa: BLE001
                st.error(f"Không đọc được file: {e}"); return
            st.session_state["pending_import"] = ("cases", clean, v, up.name, pd.Timestamp(through))
            show_validation(v, prev)
    with tab2:
        st.markdown("<div class='note'>Dùng khi chỉ có số tổng theo tuần. Cột: <b>week_start</b> (thứ Hai), <b>cases</b>; tùy chọn cases_dedup, is_complete. Lưu ý: dữ liệu tổng hợp không khôi phục được độ trễ báo cáo từng ca.</div>", unsafe_allow_html=True)
        c = st.columns(2)
        with c[0]:
            up2 = st.file_uploader("Tải file tổng hợp tuần", type=["csv", "xlsx"], key="up_weekly")
        with c[1]:
            st.markdown("**Hoặc nhập nhanh một tuần**")
            ws = st.date_input("Tuần bắt đầu (thứ Hai)", key="ws_manual"); n = st.number_input("Số ca", min_value=0, step=1, key="n_manual"); nd = st.number_input("Số ca trừ nghi trùng", min_value=0, step=1, value=0, key="nd_manual")
            if st.button("Thêm vào bảng xem trước"):
                base = prev.copy() if len(prev) else pd.DataFrame(columns=["week_start", "cases", "cases_dedup", "is_complete"])
                wsm = pd.Timestamp(ws) - pd.Timedelta(days=pd.Timestamp(ws).weekday())
                base = base[base.week_start != wsm]; base = pd.concat([base, pd.DataFrame([{"week_start": wsm, "cases": int(n), "cases_dedup": int(nd or n), "is_complete": 1}])]).sort_values("week_start")
                st.session_state["manual_weekly"] = base
        through2 = st.date_input("Dữ liệu đầy đủ đến ngày", value=date.today(), key="thr_weekly")
        src = None
        if up2 is not None:
            try: src = (read_upload(up2.getvalue(), up2.name), up2.name)
            except Exception as e: st.error(f"Không đọc được file: {e}")  # noqa: BLE001
        elif "manual_weekly" in st.session_state: src = (st.session_state["manual_weekly"], "nhap_tay")
        if src is not None:
            out, v = validate_weekly(src[0], pd.Timestamp(through2), prev if len(prev) else None)
            st.session_state["pending_import"] = ("weekly", out, v, src[1], pd.Timestamp(through2)); show_validation(v, prev)
    if "pending_import" in st.session_state:
        kind, data, v, fname, thr_ts = st.session_state["pending_import"]
        st.markdown("---")
        if v.ok:
            note = st.text_input("Ghi chú phiên bản (tùy chọn)")
            if st.button("✅ Xác nhận lưu phiên bản dữ liệu mới", type="primary"):
                if kind == "cases":
                    wk = aggregate_weekly(data, thr_ts); new_vid = save_version(conn, AREA_ID, "cases", wk, thr_ts, user()["username"], fname, cases=data, validation=v, note=note)
                else:
                    new_vid = save_version(conn, AREA_ID, "weekly", data, thr_ts, user()["username"], fname, validation=v, note=note)
                evaluate_pending(conn, AREA_ID); del st.session_state["pending_import"]; st.session_state.pop("manual_weekly", None)
                st.success(f"Đã lưu phiên bản dữ liệu #{new_vid}. Dự báo cũ được giữ nguyên; vào tab 'Khí tượng & phát dự báo' để phát dự báo mới."); st.rerun()
        else:
            st.error("Dữ liệu có lỗi chặn, không thể lưu. Sửa file rồi tải lại.")
    with tab3:
        dvs = pd.read_sql_query("SELECT id, created_at, username, kind, source_file, n_rows, data_through_date, note FROM data_versions WHERE area_id=? ORDER BY id DESC", conn, params=(AREA_ID,))
        st.dataframe(dvs.rename(columns={"id": "#", "created_at": "Thời điểm", "username": "Người nhập", "kind": "Loại", "source_file": "Nguồn", "n_rows": "Số dòng", "data_through_date": "Dữ liệu đến", "note": "Ghi chú"}), hide_index=True, use_container_width=True)
        if len(dvs) >= 2:
            a, b = st.columns(2); v1 = a.selectbox("So sánh phiên bản", dvs["id"], index=1); v2 = b.selectbox("với phiên bản", dvs["id"], index=0)
            _, w1 = latest_weekly(conn, AREA_ID, int(v1)); _, w2 = latest_weekly(conn, AREA_ID, int(v2))
            d = w1[["week_start", "cases"]].merge(w2[["week_start", "cases"]], on="week_start", how="outer", suffixes=(f"_#{v1}", f"_#{v2}")).fillna(0); d["chênh"] = d.iloc[:, 2] - d.iloc[:, 1]
            st.dataframe(d[d["chênh"] != 0].assign(week_start=lambda x: x.week_start.dt.date), hide_index=True, use_container_width=True)
        if len(prev):
            inc = prev[prev.is_complete == 0]
            if len(inc): st.warning(f"Tuần chưa hoàn chỉnh trong phiên bản hiện tại: {', '.join(str(d.date()) for d in inc.week_start)}")
    with tab4:
        ws = weather_status(conn, AREA_ID, prev[prev.is_complete == 1].week_start.max() if len(prev) else pd.Timestamp.today())
        c = st.columns([2, 1])
        with c[0]:
            st.markdown(f"**Khí tượng NASA POWER** · dữ liệu đến {ws['last_valid_date']} · độ trễ công bố ~{ws['publication_lag_days']} ngày · lần cập nhật cuối: {ws['last_update']['retrieved_at'][:16] if ws['last_update'] else '—'} ({ws['last_update']['status'] if ws['last_update'] else '—'})")
            st.markdown(("✅ Đủ điều kiện chạy ensemble đầy đủ." if ws["ok"] else f"⚠️ Thiếu khí tượng các tuần: {', '.join(ws['missing_weeks'][:5])} → sẽ dùng mô hình dự phòng Negative Binomial."))
        with c[1]:
            if st.button("🔄 Cập nhật khí tượng (NASA POWER)"):
                with st.spinner("Đang tải…"): res = update_power(conn, AREA_ID, AREA["lat"], AREA["lon"])
                st.write(res); st.rerun()
        st.markdown("---"); st.markdown("#### Phát dự báo mới")
        if not can(user(), "run_forecast"): st.info("Không có quyền phát dự báo."); return
        dv_opts = pd.read_sql_query("SELECT id, data_through_date, note FROM data_versions WHERE area_id=? ORDER BY id DESC", conn, params=(AREA_ID,))
        sel = st.selectbox("Phiên bản dữ liệu", dv_opts["id"], format_func=lambda i: f"#{i} – đến {dv_opts.set_index('id').loc[i,'data_through_date']} – {dv_opts.set_index('id').loc[i,'note'] or ''}")
        confirm = st.checkbox("Tôi xác nhận số ca của tuần hoàn chỉnh gần nhất đã được cập nhật đầy đủ (nếu không chọn, mốc dự báo lùi một tuần)")
        force = st.checkbox("Buộc dùng mô hình dự phòng Negative Binomial (không dùng khí tượng)")
        note = st.text_input("Ghi chú lần phát (tùy chọn)", key="run_note")
        if st.button("🚀 Phát dự báo 8 tuần", type="primary"):
            try:
                with st.spinner("Đang huấn luyện lại mô hình và phát dự báo…"):
                    r = run_forecast(conn, AREA_ID, user()["username"], data_version_id=int(sel), last_week_confirmed=confirm, force_fallback=force, note=note)
                    _, wk = latest_weekly(conn, AREA_ID, int(sel)); al = evaluate_alerts(conn, r, wk, user()["username"]); evaluate_pending(conn, AREA_ID)
                st.success(f"Đã phát dự báo #{r['run_id']} (mốc {r['last_complete_week']}, chế độ {r['mode']}). Mức tín hiệu: {LEVELS[overall_level(al)][0]}.")
            except Exception as e:  # noqa: BLE001
                st.error(f"Không phát được dự báo: {e}")


def show_validation(v, prev):
    st.markdown("#### Kết quả kiểm tra")
    for e in v.errors: st.error("⛔ " + e)
    for w in v.warnings: st.warning("⚠️ " + w)
    if v.ok and not v.errors: st.success("✅ Không có lỗi chặn.")
    st.json(v.stats, expanded=False)
    if v.problem_rows is not None and len(v.problem_rows):
        st.markdown("**Bản ghi thiếu / bất thường**"); st.dataframe(v.problem_rows.head(200), hide_index=True, use_container_width=True)
    if v.diff_vs_previous is not None and len(v.diff_vs_previous):
        st.markdown("**Thay đổi so với lần nhập trước (theo tuần)**"); st.dataframe(v.diff_vs_previous.assign(week_start=lambda x: pd.to_datetime(x.week_start).dt.date), hide_index=True, use_container_width=True)
    elif prev is not None and len(prev): st.info("Không có tuần nào thay đổi số ca so với phiên bản hiện tại.")


# ------------------------------------------------------------------ Màn hình 3
def page_eval():
    st.markdown("## Đánh giá chất lượng mô hình")
    evaluate_pending(conn, AREA_ID)
    tabA, tabH, tabB = st.tabs(["📌 Dự báo đã phát (tiến cứu / mô phỏng)", "🕘 Lịch sử dự báo đã phát", "📚 Kiểm định lịch sử (backtest nghiên cứu)"])
    with tabH:
        runs = pd.read_sql_query("SELECT id, created_at, username, issue_date, last_complete_week, last_week_confirmed, mode, model_version, data_version_id, note FROM forecast_runs WHERE area_id=? ORDER BY id DESC", conn, params=(AREA_ID,))
        if runs.empty: st.info("Chưa có lượt phát nào.")
        else:
            st.dataframe(runs.rename(columns={"id": "#", "created_at": "Thời điểm phát", "username": "Người phát", "issue_date": "Ngày phát", "last_complete_week": "Tuần chốt", "last_week_confirmed": "Xác nhận tuần cuối", "mode": "Chế độ", "model_version": "Mô hình", "data_version_id": "Phiên bản DL", "note": "Ghi chú"}), hide_index=True, use_container_width=True)
            rid = st.selectbox("Xem chi tiết lượt phát", runs["id"], format_func=lambda i: f"#{i} – phát {runs.set_index('id').loc[i,'issue_date']} (tuần chốt {runs.set_index('id').loc[i,'last_complete_week']})")
            rr = get_run(conn, int(rid)); fcr = pd.DataFrame(rr["forecasts"])
            ids = ",".join(str(i) for i in fcr.id)
            ev = pd.read_sql_query(f"SELECT forecast_id, y_true, abs_err, in80, in95 FROM evaluations WHERE forecast_id IN ({ids})", conn) if len(fcr) else pd.DataFrame()
            if len(ev): fcr = fcr.merge(ev.drop_duplicates("forecast_id", keep="last"), left_on="id", right_on="forecast_id", how="left")
            cols = ["h", "target_week_start", "point", "lo80", "hi80", "lo95", "hi95", "model_used", "validation_status"] + (["y_true", "abs_err", "in80", "in95"] if len(ev) else [])
            st.dataframe(fcr[cols].rename(columns={"h": "Tuần", "target_week_start": "Tuần đích", "point": "Dự báo", "model_used": "Mô hình", "validation_status": "Kiểm định", "y_true": "Thực tế", "abs_err": "Sai số tuyệt đối", "in80": "Trong KDB80", "in95": "Trong KDB95"}).round(2), hide_index=True, use_container_width=True)
            al = pd.read_sql_query("SELECT level, h, value, threshold, message FROM alerts WHERE run_id=?", conn, params=(int(rid),))
            st.markdown("**Tín hiệu đã phát (thử nghiệm):** " + ("; ".join(f"{LEVELS[l][1]} {m}" for l, m in zip(al.level, al.message)) if len(al) else "không có"))
            with st.expander("Cấu hình mô hình lưu kèm lượt phát (để tái lập)"): st.json(json.loads(rr["config_json"]), expanded=False)
    with tabA:
        wk = st.radio("Khoảng đánh giá", [13, 26, 52, 0], format_func=lambda x: f"{x} tuần gần nhất" if x else "Toàn bộ", horizontal=True, index=3)
        d = evaluated_table(conn, AREA_ID, wk or None)
        if d.empty:
            st.info("Chưa có dự báo nào có số ca thực tế để đối chiếu. Khi tuần đích đã hoàn chỉnh trong phiên bản dữ liệu mới, phần mềm tự tính sai số.");
        else:
            sim = d.run_note.fillna("").str.contains("MÔ PHỎNG");
            if sim.any(): st.markdown(f"<div class='trial'>⚠️ {int(sim.sum())}/{len(d)} dự báo được đánh dấu <b>MÔ PHỎNG HỒI CỨU</b> (phát lại từ dữ liệu đã hoàn thiện), không phải thử nghiệm tiến cứu thực.</div>", unsafe_allow_html=True)
            m = metrics_by_horizon(d)
            st.dataframe(m.rename(columns={"h": "Tuần (h)", "n": "Số dự báo", "bias": "Bias", "MAE_naive": "MAE Naive", "MAE_ma2": "MAE MA2", "cai_thien_vs_naive_%": "Cải thiện vs Naive (%)", "bao_phu_80": "Bao phủ 80%", "bao_phu_95": "Bao phủ 95%"}).round(2), hide_index=True, use_container_width=True)
            c1, c2 = st.columns(2)
            with c1:
                h = st.selectbox("Horizon biểu đồ", sorted(d.h.unique()), key="h_eval"); g = d[d.h == h].sort_values("target_week_start")
                fig = go.Figure(); fig.add_trace(go.Scatter(x=pd.concat([g.target_week_start, g.target_week_start[::-1]]), y=pd.concat([g.hi80, g.lo80[::-1]]), fill="toself", fillcolor="rgba(31,111,139,0.2)", line=dict(width=0), mode="lines", name="KDB 80%"))
                fig.add_trace(go.Scatter(x=g.target_week_start, y=g.y_true, name="Thực tế", line=dict(color="#1f2d35"))); fig.add_trace(go.Scatter(x=g.target_week_start, y=g.point, name=f"Dự báo h={h}", line=dict(color="#1f6f8b", dash="dash")))
                fig.add_trace(go.Scatter(x=g.target_week_start, y=g.naive_point, name="Naive", line=dict(color="#999", dash="dot")))
                fig.update_layout(template="plotly_white", height=360, margin=dict(l=10, r=10, t=30, b=10), title="Thực tế và dự báo các tuần đã qua"); st.plotly_chart(fig, use_container_width=True)
            with c2:
                a = accuracy_over_time(d, h)
                if len(a):
                    fig2 = go.Figure(); fig2.add_trace(go.Scatter(x=a.target_week_start, y=a.MAE_truot, name="MAE trượt 8 tuần – mô hình", line=dict(color="#1f6f8b"))); fig2.add_trace(go.Scatter(x=a.target_week_start, y=a.MAE_naive_truot, name="MAE trượt 8 tuần – Naive", line=dict(color="#999", dash="dot")))
                    fig2.update_layout(template="plotly_white", height=360, margin=dict(l=10, r=10, t=30, b=10), title="Độ chính xác theo thời gian"); st.plotly_chart(fig2, use_container_width=True)
            st.markdown("#### Kết quả tín hiệu cảnh báo (h ≤ 4, so với thực tế ≥ ngưỡng)"); st.json(alert_performance(conn, AREA_ID), expanded=False)
            st.download_button("⬇ Tải bảng đánh giá (CSV)", d.to_csv(index=False).encode("utf-8-sig"), "danh_gia_du_bao.csv", "text/csv")
    with tabB:
        st.markdown("<div class='note'>Kết quả <b>kiểm định hồi cứu rolling-origin</b> giai đoạn nghiên cứu (dữ liệu đã hoàn thiện, không có trễ báo cáo). Chi tiết: reports/FINAL_BACKTEST_RESULTS.md, HORIZON_1_TO_8_VALIDATION.md.</div>", unsafe_allow_html=True)
        f = ROOT / "results/metrics/horizon_1_to_8_validation.csv"
        if f.exists():
            hv = pd.read_csv(f); win = st.selectbox("Cửa sổ", ["test", "dev", "extra"], format_func=lambda x: {"test": "Test 2025 (năm dịch)", "dev": "Dev 2023–2024 (năm lặng)", "extra": "2026 (đến 07/06)"}[x])
            st.dataframe(hv[hv.window == win].pivot_table(index="model", columns="h", values="MAE").round(2), use_container_width=True)
            st.dataframe(hv[(hv.window == win) & (hv.model == "ens_nb_rfF")][["h", "MAE", "RMSE", "bias", "impr_vs_naive_%", "ci90_lo", "ci90_hi", "cov80", "cov95", "width80"]].round(2).rename(columns={"impr_vs_naive_%": "Cải thiện vs Naive (%)", "ci90_lo": "KTC90 dưới", "ci90_hi": "KTC90 trên", "cov80": "Bao phủ 80%", "cov95": "Bao phủ 95%", "width80": "Độ rộng KDB80"}), hide_index=True, use_container_width=True)
        for img in ("05_forecast_h1.png", "07_forecast_h4.png", "08_forecast_h8.png", "10_intervals_alerts.png"):
            p = ROOT / "results/figures" / img
            if p.exists(): st.image(str(p), use_container_width=True)


# ------------------------------------------------------------------ Mô phỏng vận hành
def playback_figure(fr: dict, thr: float, n_hist: int = 26) -> go.Figure:
    """Một khung hình phát lại: chuỗi đã biết tại mốc phát (đậm), số thực tế biết sau (nhạt), dự báo và KDB."""
    t = fr["t"]; fc = fr["forecasts"]; known = fr["known"]; actual = fr["actual"]
    hist = known[(known.week_start <= t) & (known.is_complete == 1)].tail(n_hist)
    act = actual[(actual.is_complete == 1) & (actual.week_start >= hist.week_start.min()) & (actual.week_start <= fc.target_week_start.max())]
    fig = go.Figure(); xb = pd.concat([fc.target_week_start, fc.target_week_start[::-1]])
    fig.add_trace(go.Scatter(x=xb, y=pd.concat([fc.hi95, fc.lo95[::-1]]), fill="toself", fillcolor="rgba(31,111,139,0.12)", line=dict(width=0), mode="lines", name="KDB 95%", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=xb, y=pd.concat([fc.hi80, fc.lo80[::-1]]), fill="toself", fillcolor="rgba(31,111,139,0.30)", line=dict(width=0), mode="lines", name="KDB 80%", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=act.week_start, y=act.cases, mode="lines", name="Thực tế (biết sau, đã hoàn thiện)", line=dict(color="#9aa5ab", width=1.5, dash="dot"), hovertemplate="Tuần %{x|%d/%m/%Y}: %{y} ca (thực tế)<extra></extra>"))
    fig.add_trace(go.Scatter(x=hist.week_start, y=hist.cases, mode="lines+markers", name="Số ca đã biết tại mốc phát", line=dict(color="#1f2d35", width=2.2), hovertemplate="Tuần %{x|%d/%m/%Y}: %{y} ca (đã biết)<extra></extra>"))
    fig.add_trace(go.Scatter(x=pd.concat([pd.Series([t]), fc.target_week_start]), y=pd.concat([pd.Series([float(hist.cases.iloc[-1])]), fc.point]), mode="lines+markers", name="Dự báo trung tâm",
                             line=dict(color="#1f6f8b", width=2.2, dash="dash"), hovertemplate="Tuần %{x|%d/%m/%Y}: %{y:.1f} ca (dự báo)<extra></extra>"))
    got = fc[fc.y_true.notna()]
    if len(got): fig.add_trace(go.Scatter(x=got.target_week_start, y=got.y_true, mode="markers", name="Thực tế tuần đích", marker=dict(color=np.where(got.in80, "#2e7d32", "#c62828"), size=10, symbol="diamond"), hovertemplate="Tuần %{x|%d/%m/%Y}: %{y} ca thực tế<extra></extra>"))
    fig.add_vline(x=t + pd.Timedelta(days=3.5), line=dict(color="#555", dash="dash"), annotation_text=f"Mốc phát (tuần chốt {t:%d/%m/%Y})", annotation_position="top left")
    fig.add_hline(y=thr, line=dict(color="#c62828", dash="dot"), annotation_text=f"Ngưỡng {thr:.0f} ca/tuần", annotation_position="top right")
    fig.update_layout(template="plotly_white", height=460, margin=dict(l=10, r=10, t=40, b=10), legend=dict(orientation="h", y=1.1, x=0), yaxis_title="Số ca / tuần", xaxis_title="Tuần (thứ Hai)", hovermode="x unified")
    return fig


def page_simulation():
    st.markdown("## Mô phỏng vận hành hồi cứu")
    st.markdown("<div class='note'>Phần mềm <b>quay ngược thời gian</b> về một mốc, chỉ nhìn dữ liệu đến mốc đó, phát dự báo 8 tuần như một buổi sáng thứ Hai thật, rồi tiến từng tuần. "
                "Cuối cùng nạp số ca đã hoàn thiện để tự chấm sai số. Mọi lượt phát được gắn nhãn <b>[MÔ PHỎNG HỒI CỨU]</b> và lưu bất biến. "
                "Kịch bản trễ báo cáo S1–S3 là <b>giả định</b> (chưa có ngày báo cáo thật) – dùng để đo độ nhạy của phần mềm với dữ liệu tuần cuối chưa nhập đủ.</div>", unsafe_allow_html=True)
    R = rules(conn); thr = float(R["threshold"])
    tabRun, tabPlay, tabCmp = st.tabs(["▶️ Chạy mô phỏng mới", "🎞 Phát lại từng tuần", "⚖️ So sánh kịch bản"])
    with tabRun:
        if not can(user(), "run_forecast"): st.info("Vai trò hiện tại chỉ được xem kết quả mô phỏng; chạy mô phỏng cần quyền phát dự báo.")
        else:
            vid, weekly = latest_weekly(conn, AREA_ID)
            if weekly.empty: st.warning("Chưa có dữ liệu ca bệnh."); return
            wmax = weekly[weekly.is_complete == 1].week_start.max(); wmin = weekly.week_start.min() + pd.Timedelta(weeks=80)
            c1, c2, c3 = st.columns(3)
            default_t0 = min(max(pd.Timestamp("2025-06-29"), wmin), wmax - pd.Timedelta(weeks=9))
            t0 = c1.date_input("Mốc bắt đầu (Chủ nhật/ngày phát đầu)", value=default_t0.date(), min_value=wmin.date(), max_value=(wmax - pd.Timedelta(weeks=1)).date())
            t1 = c2.date_input("Mốc kết thúc", value=min(default_t0 + pd.Timedelta(weeks=13), wmax - pd.Timedelta(weeks=1)).date(), min_value=wmin.date(), max_value=wmax.date())
            sc = c3.selectbox("Kịch bản trễ báo cáo", list(SCENARIOS), format_func=lambda k: SCENARIOS[k]["label"])
            confirm = st.checkbox("Coi tuần cuối tại mỗi mốc là đã chốt (dữ liệu hoàn thiện)", value=True)
            n_weeks = int((pd.Timestamp(t1) - pd.Timestamp(t0)).days // 7) + 1 if t1 >= t0 else 0
            st.caption(f"Sẽ phát {n_weeks} lượt dự báo (mỗi lượt ≈ 5–10 giây). Thời gian ước tính ≈ {max(1, n_weeks * 8 // 60)} phút.")
            if st.button("▶️ Bắt đầu mô phỏng", type="primary", disabled=n_weeks <= 0 or n_weeks > 60):
                bar = st.progress(0.0, text="Chuẩn bị…"); box = st.empty()
                def prog(i, n, msg): bar.progress(i / n, text=msg)
                try:
                    res = simulate_operations(conn, AREA_ID, user()["username"], str(t0), str(t1), scenario=sc, last_week_confirmed=confirm, progress=prog)
                    bar.progress(1.0, text="Hoàn tất – đã nạp số thực tế và đối chiếu.")
                    st.session_state["sim_focus"] = res["sim_id"]
                    box.success(f"Mô phỏng #{res['sim_id']} xong: {len(res['run_ids'])} lượt phát, {res['n_evaluated']} dự báo đã đối chiếu. Mở tab “Phát lại từng tuần” để xem.")
                    if len(res["metrics"]): st.dataframe(res["metrics"].rename(columns={"h": "Tuần (h)", "n": "Số dự báo", "bias": "Bias", "MAE_naive": "MAE Naive", "MAE_ma2": "MAE MA2", "cai_thien_vs_naive_%": "Cải thiện vs Naive (%)", "bao_phu_80": "Bao phủ 80%", "bao_phu_95": "Bao phủ 95%"}).round(2), hide_index=True, use_container_width=True)
                except Exception as e:  # noqa: BLE001
                    box.error(f"Mô phỏng dừng: {e}")
    with tabPlay:
        sims = list_simulations(conn, AREA_ID)
        if sims.empty: st.info("Chưa có mô phỏng nào. Chạy ở tab “Chạy mô phỏng mới” hoặc dòng lệnh `python -m app.cli simulate`.");
        else:
            labels = {int(r.id): f"#{r.id} · {SCENARIOS.get(r.scenario, {}).get('label', r.scenario)} · {r.t0} → {r.t1} ({r.n_runs} lượt)" for r in sims.itertuples()}
            ids = list(labels); focus = st.session_state.get("sim_focus"); idx = ids.index(focus) if focus in ids else 0
            sid = st.selectbox("Mô phỏng", ids, index=idx, format_func=labels.get)
            runs = simulation_runs(conn, int(sid))
            if runs.empty: st.warning("Mô phỏng này không có lượt phát.")
            else:
                slkey = f"sim_slider_{sid}"; st.session_state.setdefault(slkey, 0)   # nút ◀ ▶ ghi thẳng vào trạng thái của slider (trước khi slider được vẽ)
                cprev, cslider, cnext = st.columns([1, 8, 1])
                if cprev.button("◀", key=f"prev{sid}", help="Lùi một tuần phát"): st.session_state[slkey] = max(0, st.session_state[slkey] - 1)
                if cnext.button("▶", key=f"next{sid}", help="Tiến một tuần phát"): st.session_state[slkey] = min(len(runs) - 1, st.session_state[slkey] + 1)
                st.session_state[slkey] = min(st.session_state[slkey], len(runs) - 1)
                pos = cslider.slider("Tuần phát", 0, len(runs) - 1, key=slkey, format="", label_visibility="collapsed") if len(runs) > 1 else 0
                row = runs.iloc[pos]
                fr = playback_frame(conn, AREA_ID, int(row.run_id)); fc = fr["forecasts"]
                k1, k2, k3, k4 = st.columns(4)
                kpi(k1, "Lượt phát", f"{pos + 1}/{len(runs)}", f"ngày phát {row.issue_date:%d/%m/%Y}")
                kpi(k2, "Tuần chốt (t)", f"{fr['t']:%d/%m/%Y}", "ensemble NB + RF" if row["mode"] == "ensemble_nb_rfF" else "dự phòng NB")
                got = fc[fc.y_true.notna()]
                kpi(k3, "MAE 8 tuần (lượt này)", f"{got.abs_err.mean():.1f}" if len(got) else "–", f"Naive {got.naive_abs_err.mean():.1f}" if len(got) else "chưa có thực tế")
                kpi(k4, "Trong KDB 80%", f"{int(got.in80.sum())}/{len(got)}" if len(got) else "–", f"tín hiệu đã phát: {len(fr['alerts'])}")
                st.plotly_chart(playback_figure(fr, thr), use_container_width=True)
                show = fc[["h", "target_week_start", "point", "lo80", "hi80", "y_true", "abs_err", "naive_point", "in80", "validation_status"]].copy()
                show["target_week_start"] = show.target_week_start.dt.strftime("%d/%m/%Y")
                st.dataframe(show.rename(columns={"h": "h", "target_week_start": "Tuần đích", "point": "Dự báo", "lo80": "KDB80 dưới", "hi80": "KDB80 trên", "y_true": "Thực tế", "abs_err": "Sai số", "naive_point": "Naive", "in80": "Trong KDB80", "validation_status": "Kiểm định"}).round(2), hide_index=True, use_container_width=True)
                al = fr["alerts"]
                st.markdown("**Tín hiệu phần mềm đã phát tại mốc này (thử nghiệm):** " + ("; ".join(f"{LEVELS[l][1]} {m}" for l, m in zip(al.level, al.message)) if len(al) else "không có"))
                with st.expander("Cảnh báo/ghi chú của lượt phát"):
                    for w in fr["run"]["warnings"]: st.write("• " + w)
            s = get_simulation(conn, int(sid)); m = s["metrics"]
            st.markdown(f"#### Tổng kết mô phỏng #{sid}")
            if len(m):
                st.dataframe(m.rename(columns={"h": "Tuần (h)", "n": "Số dự báo", "bias": "Bias", "MAE_naive": "MAE Naive", "MAE_ma2": "MAE MA2", "cai_thien_vs_naive_%": "Cải thiện vs Naive (%)", "bao_phu_80": "Bao phủ 80%", "bao_phu_95": "Bao phủ 95%"}).round(2), hide_index=True, use_container_width=True)
                figm = go.Figure(); figm.add_trace(go.Bar(x=m.h, y=m.MAE, name="MAE mô hình", marker_color="#1f6f8b")); figm.add_trace(go.Bar(x=m.h, y=m.MAE_naive, name="MAE Naive", marker_color="#b0b8bd"))
                figm.update_layout(template="plotly_white", barmode="group", height=300, margin=dict(l=10, r=10, t=30, b=10), xaxis_title="Horizon (tuần)", yaxis_title="MAE (ca/tuần)"); st.plotly_chart(figm, use_container_width=True)
            else: st.info("Chưa có dự báo nào trong mô phỏng này có số thực tế để đối chiếu.")
    with tabCmp:
        cmp_ = compare_simulations(conn, AREA_ID)
        if cmp_.empty: st.info("Chưa có mô phỏng.")
        else:
            cmp_["Kịch bản"] = cmp_["Kịch bản"].map(lambda k: SCENARIOS.get(k, {}).get("label", k))
            st.dataframe(cmp_, hide_index=True, use_container_width=True)
            st.markdown("<div class='note'>Đọc bảng: cùng một giai đoạn, so S1–S3 với S0 cho biết sai số tăng thêm bao nhiêu khi tuần cuối chưa nhập đủ ca → luận cứ cho yêu cầu <b>ghi ngày báo cáo</b> và chốt số liệu trước khi phát dự báo. Dữ liệu demo là giả lập; số liệu nghiên cứu thật xem reports/FINAL_BACKTEST_RESULTS.md.</div>", unsafe_allow_html=True)
            st.download_button("⬇ Tải bảng so sánh (CSV)", cmp_.to_csv(index=False).encode("utf-8-sig"), "so_sanh_mo_phong.csv", "text/csv")


# ------------------------------------------------------------------ Quản trị
def page_admin():
    st.markdown("## Quản trị hệ thống")
    if not can(user(), "manage_settings"): st.warning("Chỉ quản trị viên."); return
    t1, t2, t3, t4 = st.tabs(["👥 Người dùng", "⚙️ Ngưỡng cảnh báo", "💾 Sao lưu & toàn vẹn", "📜 Nhật ký"])
    with t1:
        us = pd.read_sql_query("SELECT username, role, full_name, active, created_at FROM users ORDER BY id", conn); us["role"] = us.role.map(ROLES); st.dataframe(us, hide_index=True, use_container_width=True)
        with st.form("new_user"):
            c = st.columns(4); u = c[0].text_input("Tên đăng nhập"); p = c[1].text_input("Mật khẩu (≥ 8 ký tự)", type="password"); r = c[2].selectbox("Vai trò", list(ROLES), format_func=ROLES.get); fn = c[3].text_input("Họ tên hiển thị")
            if st.form_submit_button("Tạo tài khoản"):
                try: create_user(conn, u, p, r, fn, by=user()["username"]); st.success("Đã tạo."); st.rerun()
                except Exception as e: st.error(str(e))  # noqa: BLE001
        c = st.columns(4); du = c[0].selectbox("Tài khoản", us.username); act = c[1].selectbox("Thao tác", ["mở", "khóa", "thu hồi phiên", "mở khóa tạm"])
        if c[2].button("Áp dụng"):
            if act in ("mở", "khóa"): set_active(conn, du, act == "mở", user()["username"])
            elif act == "thu hồi phiên": revoke_sessions(conn, du, user()["username"])
            else: unlock(conn, du, user()["username"])
            st.rerun()
        lk = conn.execute("SELECT username, locked_until FROM users WHERE locked_until IS NOT NULL AND locked_until > ?", (now_iso(),)).fetchall()
        if lk: c[3].warning("Đang khóa tạm: " + ", ".join(f"{r[0]} (đến {r[1][11:16]} UTC)" for r in lk))
        st.caption("Khóa tài khoản hoặc thu hồi phiên sẽ kết thúc ngay mọi phiên đang đăng nhập của tài khoản đó. Tài khoản bị khóa tạm 15 phút sau 5 lần sai mật khẩu.")
    with t2:
        R = rules(conn)
        with st.form("rules"):
            thr = st.number_input("Ngưỡng theo dõi (ca/tuần)", value=float(R["threshold"]), step=1.0); src = st.text_input("Nguồn/căn cứ ngưỡng", value=R["threshold_source"])
            off = st.checkbox("Đây là ngưỡng CHÍNH THỨC do CDC xác nhận", value=bool(R.get("official"))); ratio = st.number_input("Tỷ lệ tăng 4 tuần để xem là 'tăng'", value=float(R["trend_up_ratio"]), step=0.1)
            if st.form_submit_button("Lưu"):
                save_rules(conn, {"threshold": thr, "threshold_source": src, "official": off, "trend_up_ratio": ratio}, user()["username"]); st.success("Đã lưu (áp dụng cho các lần phát dự báo sau).")
        st.caption("Ngưỡng mặc định 32,4 ca = P90 số ca tuần 2020–2022 (ngưỡng nghiên cứu). Lịch sử cảnh báo đã phát không bị thay đổi khi đổi ngưỡng.")
    with t3:
        c = st.columns(2)
        if c[0].button("💾 Sao lưu ngay"): st.success(f"Đã sao lưu: {backup(conn)}"); log_action(conn, user()["username"], "backup")
        if c[1].button("🔍 Kiểm tra toàn vẹn"): st.json(integrity_check(conn))
        st.caption("Phục hồi: dùng lệnh `python -m app.cli` theo hướng dẫn CDC_V1_DEPLOYMENT_GUIDE.md (yêu cầu dừng ứng dụng).")
    with t4:
        st.dataframe(pd.read_sql_query("SELECT ts, username, action, detail FROM audit_log ORDER BY id DESC LIMIT 300", conn), hide_index=True, use_container_width=True)


# ------------------------------------------------------------------ Khung
def force_password_change(u):
    st.markdown("## 🔐 Bắt buộc đổi mật khẩu khi đăng nhập lần đầu")
    st.info("Tài khoản của bạn đang dùng mật khẩu do quản trị viên cấp. Hãy đặt mật khẩu mới (≥ 8 ký tự) trước khi sử dụng phần mềm.")
    with st.form("force_pw"):
        o = st.text_input("Mật khẩu hiện tại", type="password"); n1 = st.text_input("Mật khẩu mới", type="password"); n2 = st.text_input("Nhập lại mật khẩu mới", type="password")
        ok = st.form_submit_button("Đổi mật khẩu", type="primary")
    if ok:
        if n1 != n2: st.error("Mật khẩu mới nhập lại không khớp."); return
        try:
            if change_password(conn, u["username"], o, n1):
                st.session_state.pop("user", None); st.session_state["session_ended"] = "Đã đổi mật khẩu. Vui lòng đăng nhập lại bằng mật khẩu mới."; st.rerun()
            else: st.error("Mật khẩu hiện tại không đúng.")
        except Exception as e: st.error(str(e))  # noqa: BLE001
    if st.button("Đăng xuất"): st.session_state.pop("user", None); st.rerun()


if not user():
    login_box()
elif must_change_password(conn, user()["username"]):
    force_password_change(user())
else:
    u = user()
    with st.sidebar:
        st.markdown(f"### 🦟 SXHD Trảng Dài\n**{u.get('full_name') or u['username']}** · {ROLES[u['role']]}")
        pages = ["📊 Tổng quan & dự báo", "📥 Nhập liệu & dữ liệu", "📈 Đánh giá mô hình", "🧪 Mô phỏng vận hành"] + (["🛠 Quản trị"] if can(u, "manage_settings") else [])
        page = st.radio("Chức năng", pages, label_visibility="collapsed")
        st.markdown("---")
        with st.expander("Đổi mật khẩu"):
            o = st.text_input("Mật khẩu cũ", type="password"); n1 = st.text_input("Mật khẩu mới", type="password")
            if st.button("Cập nhật mật khẩu"):
                try: st.success("Đã đổi.") if change_password(conn, u["username"], o, n1) else st.error("Mật khẩu cũ sai.")
                except Exception as e: st.error(str(e))  # noqa: BLE001
        if st.button("Đăng xuất"): log_action(conn, u["username"], "logout"); st.session_state.pop("user"); st.rerun()
        st.caption(f"Phiên bản {APP_VERSION} · mô hình {load_v1_config()['model_version']}\nPhần mềm thử nghiệm – không thay thế quyết định chuyên môn.")
    {"📊 Tổng quan & dự báo": page_dashboard, "📥 Nhập liệu & dữ liệu": page_import, "📈 Đánh giá mô hình": page_eval, "🧪 Mô phỏng vận hành": page_simulation, "🛠 Quản trị": page_admin}[page]()

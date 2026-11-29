"""Xuất báo cáo: Excel (openpyxl), PDF in được (matplotlib PdfPages), PNG biểu đồ, bảng sai số, lịch sử cảnh báo."""
from __future__ import annotations
import io, json
from datetime import datetime
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from app import APP_VERSION
from app.alerts import LEVELS, rules, overall_level

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.grid": True, "grid.alpha": 0.3})


def forecast_chart_png(weekly: pd.DataFrame, run: dict, thr: float | None, n_hist: int = 26, title: str = "") -> bytes:
    t = pd.Timestamp(run["last_complete_week"]); hist = weekly[(weekly.week_start <= t) & (weekly.is_complete == 1)].tail(n_hist)
    fc = pd.DataFrame(run["forecasts"]); fc["tw"] = pd.to_datetime(fc.target_week_start)
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.fill_between(fc.tw, fc.lo95, fc.hi95, color="#1f6f8b", alpha=0.12, label="Khoảng dự báo 95%")
    ax.fill_between(fc.tw, fc.lo80, fc.hi80, color="#1f6f8b", alpha=0.28, label="Khoảng dự báo 80%")
    ax.plot(hist.week_start, hist.cases, color="#222", lw=1.8, marker="o", ms=3, label="Số ca thực tế")
    ax.plot(pd.concat([pd.Series([t]), fc.tw]), pd.concat([pd.Series([float(hist.cases.iloc[-1])]), fc.point]), color="#1f6f8b", lw=1.8, ls="--", marker="o", ms=3, label="Dự báo trung tâm")
    ax.axvline(t + pd.Timedelta(days=3.5), color="grey", ls=":", lw=1); ax.text(t + pd.Timedelta(days=4), ax.get_ylim()[1] * 0.95, "dự báo →", color="grey", fontsize=8)
    if thr: ax.axhline(thr, color="#c0392b", ls="--", lw=1, label=f"Ngưỡng theo dõi ({thr:.0f} ca)")
    ax.set_ylabel("Số ca / tuần"); ax.set_title(title or f"Dự báo SXHD – phát {run['issue_date']} (tuần chốt {t.date()})"); ax.legend(fontsize=8, ncol=3, loc="upper left")
    fig.tight_layout(); buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=150); plt.close(fig); return buf.getvalue()


def weekly_report_tables(weekly: pd.DataFrame, run: dict, alerts: list[dict], area_name: str) -> dict[str, pd.DataFrame]:
    t = pd.Timestamp(run["last_complete_week"]); w = weekly[(weekly.week_start <= t) & (weekly.is_complete == 1)].tail(8)
    fc = pd.DataFrame(run["forecasts"])
    tb_fc = pd.DataFrame({"Tuần (h)": fc.h, "Tuần đích": [f"{a} → {b}" for a, b in zip(fc.target_week_start, fc.target_week_end)], "Dự báo (ca)": fc.point.round(0).astype(int),
                          "KDB 80%": [f"{a:.0f} – {b:.0f}" for a, b in zip(fc.lo80, fc.hi80)], "KDB 95%": [f"{a:.0f} – {b:.0f}" for a, b in zip(fc.lo95, fc.hi95)],
                          "Mô hình": fc.model_used, "Trạng thái kiểm định": fc.validation_status.map({"validated": "đã kiểm định hồi cứu", "experimental": "thử nghiệm"})})
    tb_hist = pd.DataFrame({"Tuần bắt đầu": w.week_start.dt.date, "Số ca": w.cases, "Trừ nghi trùng": w.cases_dedup})
    tb_alert = pd.DataFrame([{"Mức": LEVELS[a["level"]][0], "Quy tắc": a["rule"], "h": a["h"], "Giá trị": a["value"], "Ngưỡng": a["threshold"], "Nội dung": a["message"]} for a in alerts]) if alerts else pd.DataFrame([{"Mức": "Bình thường", "Nội dung": "Không có tín hiệu vượt ngưỡng"}])
    meta = pd.DataFrame({"Mục": ["Địa bàn", "Ngày phát hành", "Tuần dữ liệu chốt", "Phiên bản dữ liệu", "Phiên bản mô hình", "Chế độ", "Phiên bản phần mềm", "Cảnh báo dữ liệu"],
                         "Giá trị": [area_name, run["issue_date"], str(t.date()), run.get("data_version_id"), run.get("model_version"), run.get("mode"), APP_VERSION, " | ".join(run.get("warnings", []))]})
    return {"ThongTin": meta, "DuBao": tb_fc, "SoCa8Tuan": tb_hist, "CanhBao": tb_alert}


def export_excel(weekly: pd.DataFrame, run: dict, alerts: list[dict], area_name: str, eval_table: pd.DataFrame | None = None, alert_hist: pd.DataFrame | None = None) -> bytes:
    tabs = weekly_report_tables(weekly, run, alerts, area_name); buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for name, df in tabs.items(): df.to_excel(xw, sheet_name=name, index=False)
        weekly.assign(week_start=weekly.week_start.dt.date).rename(columns={"week_start": "Tuần bắt đầu", "cases": "Số ca", "cases_dedup": "Trừ nghi trùng", "is_complete": "Hoàn chỉnh"}).to_excel(xw, sheet_name="ToanBoTuan", index=False)
        if eval_table is not None and len(eval_table): eval_table.to_excel(xw, sheet_name="DanhGiaSaiSo", index=False)
        if alert_hist is not None and len(alert_hist): alert_hist.to_excel(xw, sheet_name="LichSuCanhBao", index=False)
    return buf.getvalue()


def export_pdf(weekly: pd.DataFrame, run: dict, alerts: list[dict], area_name: str, thr: float | None, eval_metrics: pd.DataFrame | None = None) -> bytes:
    """Báo cáo tuần in được (A4), 2–3 trang: thông tin + biểu đồ; bảng dự báo + cảnh báo; (tùy chọn) đánh giá sai số."""
    tabs = weekly_report_tables(weekly, run, alerts, area_name); buf = io.BytesIO(); png = forecast_chart_png(weekly, run, thr)
    t = pd.Timestamp(run["last_complete_week"]); w = weekly[(weekly.week_start <= t) & (weekly.is_complete == 1)]
    last4 = int(w.cases.tail(4).sum()); prev4 = int(w.cases.tail(8).head(4).sum()); lvl = overall_level(alerts)
    with PdfPages(buf) as pdf:
        fig = plt.figure(figsize=(8.27, 11.69)); fig.text(0.5, 0.96, "BÁO CÁO TUẦN – DỰ BÁO VÀ HỖ TRỢ CẢNH BÁO SỐT XUẤT HUYẾT", ha="center", fontsize=13, weight="bold")
        fig.text(0.5, 0.935, f"{area_name} · Phát hành {run['issue_date']} · Tuần dữ liệu chốt {t.date()} · Phần mềm thử nghiệm {APP_VERSION}", ha="center", fontsize=9, color="#444")
        lines = [f"1. Số ca tuần chốt gần nhất ({t.date()}): {int(w.cases.iloc[-1])} ca. Tổng 4 tuần gần nhất: {last4} ca (4 tuần trước đó: {prev4} ca).",
                 f"2. Mức tín hiệu nguy cơ (chế độ thử nghiệm): {LEVELS[lvl][0]}.",
                 f"3. Mô hình: {run.get('model_version')} – chế độ {run.get('mode')}. Dự báo tuần +1: {tabs['DuBao']['Dự báo (ca)'].iloc[0]} ca (KDB 80%: {tabs['DuBao']['KDB 80%'].iloc[0]}); tuần +4: {tabs['DuBao']['Dự báo (ca)'].iloc[3]} ca; tuần +8: {tabs['DuBao']['Dự báo (ca)'].iloc[7]} ca.",
                 "4. Giới hạn: dự báo 5–8 tuần chỉ phản ánh xu hướng mùa, chưa đủ tin cậy về biên độ đỉnh dịch; số ca các tuần gần nhất có thể còn tăng do báo cáo trễ."]
        y = 0.9
        for ln in lines:
            import textwrap
            for sub in textwrap.wrap(ln, 110): fig.text(0.06, y, sub, fontsize=9); y -= 0.018
            y -= 0.006
        ax = fig.add_axes([0.06, 0.38, 0.88, 0.42]); import matplotlib.image as mpimg; ax.imshow(mpimg.imread(io.BytesIO(png))); ax.axis("off")
        ax2 = fig.add_axes([0.06, 0.06, 0.88, 0.30]); ax2.axis("off")
        tb = tabs["DuBao"][["Tuần (h)", "Tuần đích", "Dự báo (ca)", "KDB 80%", "KDB 95%", "Trạng thái kiểm định"]]
        tbl = ax2.table(cellText=tb.values, colLabels=tb.columns, loc="center", cellLoc="center"); tbl.auto_set_font_size(False); tbl.set_fontsize(7.5); tbl.scale(1, 1.3)
        pdf.savefig(fig); plt.close(fig)
        fig = plt.figure(figsize=(8.27, 11.69)); fig.text(0.5, 0.96, "Cảnh báo (thử nghiệm) · Số ca 8 tuần · Thông tin phát hành", ha="center", fontsize=12, weight="bold")
        ax = fig.add_axes([0.06, 0.62, 0.88, 0.30]); ax.axis("off"); ca = tabs["CanhBao"]; cols = [c for c in ("Mức", "h", "Giá trị", "Ngưỡng", "Nội dung") if c in ca.columns]
        tbl = ax.table(cellText=[[str(x)[:70] for x in r] for r in ca[cols].values], colLabels=cols, loc="center", cellLoc="left"); tbl.auto_set_font_size(False); tbl.set_fontsize(7); tbl.scale(1, 1.3)
        ax = fig.add_axes([0.06, 0.34, 0.5, 0.25]); ax.axis("off"); hs = tabs["SoCa8Tuan"]
        tbl = ax.table(cellText=hs.values, colLabels=hs.columns, loc="center", cellLoc="center"); tbl.auto_set_font_size(False); tbl.set_fontsize(7.5); tbl.scale(1, 1.2)
        ax = fig.add_axes([0.06, 0.05, 0.88, 0.26]); ax.axis("off"); mt = tabs["ThongTin"]
        tbl = ax.table(cellText=[[str(a), str(b)[:95]] for a, b in mt.values], colLabels=list(mt.columns), loc="center", cellLoc="left", colWidths=[0.25, 0.75]); tbl.auto_set_font_size(False); tbl.set_fontsize(7); tbl.scale(1, 1.3)
        pdf.savefig(fig); plt.close(fig)
        if eval_metrics is not None and len(eval_metrics):
            fig = plt.figure(figsize=(8.27, 11.69)); fig.text(0.5, 0.96, "Đánh giá sai số các dự báo đã phát (khi đã có số thực tế)", ha="center", fontsize=12, weight="bold")
            ax = fig.add_axes([0.06, 0.55, 0.88, 0.35]); ax.axis("off"); em = eval_metrics.round(2)
            tbl = ax.table(cellText=em.values, colLabels=em.columns, loc="center", cellLoc="center"); tbl.auto_set_font_size(False); tbl.set_fontsize(7); tbl.scale(1, 1.3)
            pdf.savefig(fig); plt.close(fig)
    return buf.getvalue()

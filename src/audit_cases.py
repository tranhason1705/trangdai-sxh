"""Giai đoạn 1 – Kiểm tra dữ liệu ca bệnh và tạo chuỗi tuần ISO.

Đầu vào : data/raw/TrangDai_SXH_2020-2026.xlsx (không bị ghi đè)
Đầu ra  : data/processed/weekly_cases.csv, data/processed/audit_summary.json
Chạy    : python src/audit_cases.py
"""
from __future__ import annotations
import json, logging, sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/TrangDai_SXH_2020-2026.xlsx"
OUT = ROOT / "data/processed"
OUT.mkdir(parents=True, exist_ok=True)
(ROOT / "logs").mkdir(exist_ok=True)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(ROOT/"logs/audit_cases.log", encoding="utf-8")])
log = logging.getLogger("audit")
DATA_CUTOFF = pd.Timestamp("2026-06-13")  # ngày khởi bệnh cuối trong nguồn


def main() -> None:
    cb = pd.read_excel(RAW, sheet_name="CaBenh")
    tw = pd.read_excel(RAW, sheet_name="TheoTuan")
    s: dict = {}
    s["n_records"] = int(len(cb))
    cb["ngay_khoi_benh"] = pd.to_datetime(cb["ngay_khoi_benh"]).dt.normalize()  # 4 bản ghi 2026 có giờ phút
    s["onset_min"] = str(cb.ngay_khoi_benh.min().date()); s["onset_max"] = str(cb.ngay_khoi_benh.max().date())
    s["missing_onset"] = int(cb.ngay_khoi_benh.isna().sum())
    s["n_nghi_trung"] = int((cb.nghi_trung == "Có").sum())
    s["he_thong"] = cb.he_thong.value_counts().to_dict()
    s["dia_ban_cu_by_year"] = cb.pivot_table(index="nam", columns=cb.dia_ban_cu.fillna("Không ghi"), values="ma_so", aggfunc="count", fill_value=0).to_dict()
    # Mốc mất thông tin địa bàn cũ
    noinfo = cb[cb.dia_ban_cu.astype(str).str.startswith("Không ghi") & (cb.he_thong.str.contains("2020"))]
    s["first_onset_without_dia_ban_cu_2025"] = str(noinfo.ngay_khoi_benh.min().date()) if len(noinfo) else None
    s["last_onset_with_dia_ban_cu"] = str(cb[cb.dia_ban_cu.isin(["P. Trảng Dài (cũ)", "Xã Thiện Tân (cũ)"])].ngay_khoi_benh.max().date())
    s["n_cases_2025_overlap_period_with_and_without_label"] = cb[(cb.nam == 2025)].groupby([cb.ngay_khoi_benh.dt.month, cb.dia_ban_cu]).size().unstack(fill_value=0).to_dict()
    # Ngày báo cáo / nhập hệ thống có không?
    s["has_report_date_column"] = any(c for c in cb.columns if "bao_cao" in c and "ngay" in c)
    s["delay_onset_to_admission_median_by_year"] = cb.groupby("nam").so_ngay_kb_den_nv.median().to_dict()
    s["delay_onset_to_admission_p90_by_year"] = cb.groupby("nam").so_ngay_kb_den_nv.quantile(.9).to_dict()
    # Kiểm tra lại tuần ISO từ ngày khởi bệnh
    iso = cb.ngay_khoi_benh.dt.isocalendar()
    mism = ((iso.year != cb.nam_iso) | (iso.week != cb.tuan_iso)).sum()
    s["iso_week_mismatch_vs_sheet"] = int(mism)
    cb["week_start"] = cb.ngay_khoi_benh - pd.to_timedelta(cb.ngay_khoi_benh.dt.weekday, unit="D")
    assert (cb.week_start == pd.to_datetime(cb.tuan_bat_dau)).all()
    # Chuỗi tuần liên tục
    weeks = pd.date_range(cb.week_start.min(), cb.week_start.max(), freq="7D")
    raw = cb.groupby("week_start").size().reindex(weeks, fill_value=0)
    dedup = cb[cb.nghi_trung != "Có"].groupby("week_start").size().reindex(weeks, fill_value=0)
    severe = cb[cb.phan_do.isin(["Có dấu hiệu cảnh báo", "Nặng"])].groupby("week_start").size().reindex(weeks, fill_value=0)
    wk = pd.DataFrame({"week_start": weeks, "weekly_cases_raw": raw.values, "weekly_cases_deduplicated": dedup.values,
                       "weekly_severe": severe.values})
    ic = wk.week_start.dt.isocalendar(); wk["iso_year"] = ic.year.values; wk["iso_week"] = ic.week.values
    wk["reporting_system"] = np.where(wk.week_start >= "2025-12-29", "TT54_2026", "PhanMemSXH_2020_2025")
    wk["week_complete"] = (wk.week_start + pd.Timedelta(days=6)) <= DATA_CUTOFF
    wk["covid_restriction_flag"] = wk.week_start.between("2021-07-01", "2021-10-31")  # giãn cách Đồng Nai, giả định theo HuongDan + mốc Chỉ thị 16
    wk["dia_ban_recorded"] = wk.week_start < pd.Timestamp(s["first_onset_without_dia_ban_cu_2025"] or "2100-01-01")
    # đối chiếu với sheet TheoTuan
    tw2 = tw.dropna(subset=["Số ca"]).copy(); tw2["Tuần bắt đầu (thứ Hai)"] = pd.to_datetime(tw2["Tuần bắt đầu (thứ Hai)"])
    m = wk.merge(tw2, left_on="week_start", right_on="Tuần bắt đầu (thứ Hai)", how="left")
    s["theo_tuan_rows"] = int(len(tw2)); s["weeks_in_series"] = int(len(wk))
    s["mismatch_raw_vs_TheoTuan"] = int((m.weekly_cases_raw != m["Số ca"]).sum())
    s["mismatch_dedup_vs_TheoTuan"] = int((m.weekly_cases_deduplicated != m["Số ca (trừ nghi trùng)"]).sum())
    s["zero_case_weeks"] = int((wk.weekly_cases_raw == 0).sum())
    s["zero_case_weeks_list"] = [str(d.date()) for d in wk.week_start[wk.weekly_cases_raw == 0]]
    s["incomplete_weeks"] = int((~wk.week_complete).sum())
    s["yearly_raw"] = wk.groupby("iso_year").weekly_cases_raw.sum().to_dict()
    s["yearly_peak_week"] = {int(y): {"week_start": str(g.loc[g.weekly_cases_raw.idxmax(), "week_start"].date()), "cases": int(g.weekly_cases_raw.max())} for y, g in wk.groupby("iso_year")}
    s["weekly_stats"] = wk.weekly_cases_raw.describe().to_dict()
    s["var_mean_ratio_overall"] = float(wk.weekly_cases_raw.var() / wk.weekly_cases_raw.mean())
    s["weeks_after_cutoff_possible_delay_note"] = "Không có cột ngày báo cáo/ngày nhập hệ thống -> backtest dùng chuỗi đã hoàn thiện."
    s["age_u15_share_by_year"] = cb.groupby("nam").apply(lambda g: float((g.tuoi < 15).mean())).to_dict()
    s["khu_vuc_unknown"] = int((cb.khu_vuc == "Không rõ").sum())
    s["xn_by_year"] = cb.pivot_table(index="nam", columns="ket_qua_xn", values="ma_so", aggfunc="count", fill_value=0).to_dict()
    def clean(o):
        if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)): return [clean(v) for v in o]
        if hasattr(o, "item"): return o.item()
        return o
    s = clean(s)
    wk.to_csv(OUT / "weekly_cases.csv", index=False)
    (OUT / "audit_summary.json").write_text(json.dumps(s, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    log.info("weeks=%s raw_total=%s dedup_total=%s", len(wk), wk.weekly_cases_raw.sum(), wk.weekly_cases_deduplicated.sum())
    print(json.dumps(s, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()

"""Nhập liệu ca bệnh (ẩn danh) hoặc số tổng theo tuần; kiểm tra; tạo phiên bản dữ liệu và snapshot tuần as-of.

Định dạng ca bệnh (CSV/XLSX; tên cột không phân biệt hoa thường, chấp nhận các tên tương đương):
  ma_so | ngay_khoi_benh | ngay_bao_cao (tùy chọn) | dia_ban (tùy chọn) | nghi_trung (tùy chọn) | phan_do | ket_qua_xn | khu_vuc | nhom_tuoi | gioi
Định dạng tổng hợp tuần: week_start | cases | cases_dedup (tùy chọn) | is_complete (tùy chọn)
Cột định danh (ho_ten, ngay_sinh, dien_thoai, cccd, dia_chi) nếu có sẽ bị LOẠI BỎ trước khi lưu.
"""
from __future__ import annotations
import hashlib, io, json
from dataclasses import dataclass, field
import numpy as np, pandas as pd
from app.db import now_iso, log_action

CASE_ALIASES = {"ma_so": ["ma_so", "maso", "mã số", "ma so", "case_id", "id"], "ngay_khoi_benh": ["ngay_khoi_benh", "ngày khởi bệnh", "ngay khoi benh", "onset", "onset_date", "ngaykb", "ngày khởi phát"],
                "ngay_bao_cao": ["ngay_bao_cao", "ngày báo cáo", "report_date", "ngay_nhap", "ngày nhập"], "dia_ban": ["dia_ban", "địa bàn", "xa", "phuong", "area"],
                "nghi_trung": ["nghi_trung", "nghi trùng", "duplicate"], "phan_do": ["phan_do", "phân độ"], "ket_qua_xn": ["ket_qua_xn", "kết quả xn", "xn"],
                "khu_vuc": ["khu_vuc", "khu phố", "khu_pho"], "nhom_tuoi": ["nhom_tuoi", "nhóm tuổi"], "gioi": ["gioi", "giới", "gioi_tinh"]}
PII_COLS = {"ho_ten", "họ tên", "hoten", "ten", "ngay_sinh", "ngày sinh", "dien_thoai", "sđt", "sdt", "cccd", "cmnd", "dia_chi", "địa chỉ", "dia_chi_goc", "nguoi_bao_cao"}
WEEKLY_ALIASES = {"week_start": ["week_start", "tuan_bat_dau", "tuần bắt đầu", "tuan"], "cases": ["cases", "so_ca", "số ca", "weekly_cases_raw"],
                  "cases_dedup": ["cases_dedup", "weekly_cases_deduplicated", "so_ca_tru_trung"], "is_complete": ["is_complete", "week_complete", "hoan_chinh"]}


@dataclass
class ValidationResult:
    ok: bool = True
    errors: list = field(default_factory=list)      # chặn lưu
    warnings: list = field(default_factory=list)    # cho phép lưu nhưng hiển thị
    stats: dict = field(default_factory=dict)
    problem_rows: pd.DataFrame | None = None
    diff_vs_previous: pd.DataFrame | None = None


def _norm_cols(df: pd.DataFrame, aliases: dict) -> pd.DataFrame:
    cols = {c: str(c).strip().lower() for c in df.columns}; df = df.rename(columns=cols)
    out = {}
    for std, al in aliases.items():
        for a in al:
            if a in df.columns: out[std] = df[a]; break
    res = pd.DataFrame(out)
    dropped = [c for c in df.columns if c in PII_COLS]
    res.attrs["dropped_pii"] = dropped
    return res


def read_upload(file_bytes: bytes, filename: str) -> pd.DataFrame:
    if filename.lower().endswith((".xlsx", ".xlsm", ".xls")):
        return pd.read_excel(io.BytesIO(file_bytes))
    for enc in ("utf-8-sig", "utf-8", "cp1258", "latin-1"):
        try: return pd.read_csv(io.BytesIO(file_bytes), encoding=enc)
        except UnicodeDecodeError: continue
    raise ValueError("Không đọc được file CSV (mã hóa không hỗ trợ)")


def parse_dates(s: pd.Series) -> pd.Series:
    """ISO (yyyy-mm-dd) hoặc kiểu Việt Nam (dd/mm/yyyy): thử ISO/mixed trước, phần còn lại thử dayfirst."""
    s = s.astype("string").str.strip()
    a = pd.to_datetime(s, errors="coerce", format="mixed", dayfirst=False)
    slash = s.str.contains("/", na=False)
    b = pd.to_datetime(s.where(slash), errors="coerce", format="mixed", dayfirst=True)
    out = a.where(~slash, b)
    return pd.to_datetime(out, errors="coerce")


def week_start(s: pd.Series) -> pd.Series:
    s = pd.to_datetime(s, errors="coerce"); return (s - pd.to_timedelta(s.dt.weekday, unit="D")).dt.normalize()


def validate_cases(df_raw: pd.DataFrame, data_through_date: pd.Timestamp, previous_weekly: pd.DataFrame | None = None) -> tuple[pd.DataFrame, ValidationResult]:
    v = ValidationResult(); df = _norm_cols(df_raw, CASE_ALIASES)
    if df.attrs.get("dropped_pii"): v.warnings.append(f"Đã loại bỏ cột định danh cá nhân: {df.attrs['dropped_pii']}")
    for c in ("ma_so", "ngay_khoi_benh"):
        if c not in df.columns: v.errors.append(f"Thiếu cột bắt buộc: {c}"); v.ok = False
    if not v.ok: return df, v
    df["ma_so"] = df.ma_so.astype(str).str.strip()
    df["onset"] = parse_dates(df.ngay_khoi_benh)
    df["report"] = parse_dates(df.ngay_bao_cao) if "ngay_bao_cao" in df.columns else pd.NaT
    prob = []
    miss = df[df.ma_so.isin(["", "nan", "None"])]; prob += [(i, "Thiếu mã ca") for i in miss.index]
    bad_date = df[df.onset.isna()]; prob += [(i, "Ngày khởi bệnh thiếu/không hợp lệ") for i in bad_date.index]
    fut = df[df.onset > data_through_date]; prob += [(i, f"Ngày khởi bệnh sau mốc dữ liệu {data_through_date.date()}") for i in fut.index]
    old = df[df.onset < pd.Timestamp("2015-01-01")]; prob += [(i, "Ngày khởi bệnh quá xa (trước 2015)") for i in old.index]
    dup = df[df.duplicated("ma_so", keep=False) & ~df.ma_so.isin(["", "nan"])]; prob += [(i, "Mã ca trùng trong file") for i in dup.index]
    rep_bad = df[df.report.notna() & (df.report < df.onset)]; prob += [(i, "Ngày báo cáo trước ngày khởi bệnh") for i in rep_bad.index]
    if "nghi_trung" in df.columns:
        df["nghi_trung"] = df.nghi_trung.astype(str).str.strip().str.lower().isin(["có", "co", "1", "true", "yes", "x"]).astype(int)
    else:
        df["nghi_trung"] = 0
    if prob:
        pr = pd.DataFrame(prob, columns=["row", "van_de"]).groupby("row").van_de.apply("; ".join)
        v.problem_rows = df.loc[pr.index].assign(van_de=pr.values)
        n_block = int(df.loc[pr.index].pipe(lambda d: d.onset.isna() | d.ma_so.isin(["", "nan"]) | (d.onset > data_through_date)).sum())
        if n_block: v.errors.append(f"{n_block} dòng lỗi chặn (thiếu mã/ngày, hoặc ngày sau mốc dữ liệu) – cần sửa trước khi lưu"); v.ok = False
        if len(dup): v.warnings.append(f"{len(dup)} dòng có mã ca trùng – chỉ giữ dòng đầu tiên khi lưu")
        if len(rep_bad): v.warnings.append(f"{len(rep_bad)} dòng ngày báo cáo trước ngày khởi bệnh (giữ nhưng không dùng cho nowcast)")
    clean = df[df.onset.notna() & ~df.ma_so.isin(["", "nan"]) & (df.onset <= data_through_date)].drop_duplicates("ma_so")
    v.stats = {"n_input": int(len(df_raw)), "n_valid": int(len(clean)), "onset_min": str(clean.onset.min().date()) if len(clean) else None, "onset_max": str(clean.onset.max().date()) if len(clean) else None,
               "n_with_report_date": int(clean.report.notna().sum()), "n_nghi_trung": int(clean.nghi_trung.sum()),
               "report_delay_median_days": float((clean.report - clean.onset).dt.days.median()) if clean.report.notna().any() else None}
    wk = aggregate_weekly(clean, data_through_date)
    v.stats["n_weeks"] = int(len(wk)); v.stats["incomplete_weeks"] = [str(d.date()) for d in wk.loc[wk.is_complete == 0, "week_start"]]
    if previous_weekly is not None and len(previous_weekly):
        d = wk.merge(previous_weekly[["week_start", "cases"]].rename(columns={"cases": "cases_truoc"}), on="week_start", how="outer").fillna({"cases": 0, "cases_truoc": 0})
        d["chenh"] = d.cases - d.cases_truoc; d = d[d.chenh != 0].sort_values("week_start"); v.diff_vs_previous = d[["week_start", "cases_truoc", "cases", "chenh"]]
        dec = d[d.chenh < 0]
        if len(dec): v.warnings.append(f"{len(dec)} tuần có số ca GIẢM so với lần nhập trước (tuần {dec.week_start.min().date()} … {dec.week_start.max().date()}) – kiểm tra có phải xóa/sửa ca")
    return clean, v


def aggregate_weekly(clean: pd.DataFrame, data_through_date: pd.Timestamp) -> pd.DataFrame:
    if clean.empty: return pd.DataFrame(columns=["week_start", "cases", "cases_dedup", "is_complete"])
    ws = week_start(clean.onset)
    first = ws.min(); last = week_start(pd.Series([data_through_date])).iloc[0]
    idx = pd.date_range(first, last, freq="7D")
    cases = ws.value_counts().reindex(idx, fill_value=0); dedup = ws[clean.nghi_trung == 0].value_counts().reindex(idx, fill_value=0)
    out = pd.DataFrame({"week_start": idx, "cases": cases.values.astype(int), "cases_dedup": dedup.values.astype(int)})
    out["is_complete"] = ((out.week_start + pd.Timedelta(days=6)) <= data_through_date).astype(int)
    return out


def validate_weekly(df_raw: pd.DataFrame, data_through_date: pd.Timestamp, previous_weekly: pd.DataFrame | None = None) -> tuple[pd.DataFrame, ValidationResult]:
    v = ValidationResult(); df = _norm_cols(df_raw, WEEKLY_ALIASES)
    for c in ("week_start", "cases"):
        if c not in df.columns: v.errors.append(f"Thiếu cột bắt buộc: {c}"); v.ok = False
    if not v.ok: return df, v
    df["week_start"] = parse_dates(df.week_start)
    bad = df[df.week_start.isna() | pd.to_numeric(df.cases, errors="coerce").isna()]
    if len(bad): v.errors.append(f"{len(bad)} dòng thiếu tuần hoặc số ca không hợp lệ"); v.ok = False; v.problem_rows = bad
    df = df[~df.index.isin(bad.index)].copy(); df["cases"] = pd.to_numeric(df.cases).astype(int)
    if (df.cases < 0).any(): v.errors.append("Có số ca âm"); v.ok = False
    notmon = df[df.week_start.dt.weekday != 0]
    if len(notmon): v.warnings.append(f"{len(notmon)} dòng tuần không bắt đầu thứ Hai – đã quy về thứ Hai của tuần ISO")
    df["week_start"] = week_start(df.week_start)
    if df.week_start.duplicated().any(): v.errors.append("Tuần bị lặp trong file"); v.ok = False
    df = df.sort_values("week_start")
    full = pd.date_range(df.week_start.min(), df.week_start.max(), freq="7D"); missing = full.difference(df.week_start)
    if len(missing): v.warnings.append(f"{len(missing)} tuần thiếu dòng trong file sẽ được điền 0 ca – xác nhận đúng là không có ca")
    out = pd.DataFrame({"week_start": full}).merge(df, on="week_start", how="left")
    out["cases"] = out.cases.fillna(0).astype(int)
    out["cases_dedup"] = pd.to_numeric(out.get("cases_dedup", out.cases), errors="coerce").fillna(out.cases).astype(int)
    comp = ((out.week_start + pd.Timedelta(days=6)) <= data_through_date).astype(int)
    if "is_complete" in out.columns: comp = comp & out.is_complete.fillna(1).astype(int)
    out["is_complete"] = comp.astype(int)
    v.stats = {"n_weeks": int(len(out)), "week_min": str(out.week_start.min().date()), "week_max": str(out.week_start.max().date()), "incomplete_weeks": [str(d.date()) for d in out.loc[out.is_complete == 0, "week_start"]],
               "note": "Dữ liệu tổng hợp tuần: không khôi phục được độ trễ báo cáo từng ca"}
    if previous_weekly is not None and len(previous_weekly):
        d = out.merge(previous_weekly[["week_start", "cases"]].rename(columns={"cases": "cases_truoc"}), on="week_start", how="outer").fillna({"cases": 0, "cases_truoc": 0})
        d["chenh"] = d.cases - d.cases_truoc; v.diff_vs_previous = d[d.chenh != 0][["week_start", "cases_truoc", "cases", "chenh"]]
    return out[["week_start", "cases", "cases_dedup", "is_complete"]], v


def latest_weekly(conn, area_id: int, data_version_id: int | None = None) -> tuple[int | None, pd.DataFrame]:
    if data_version_id is None:
        r = conn.execute("SELECT id FROM data_versions WHERE area_id=? ORDER BY id DESC LIMIT 1", (area_id,)).fetchone()
        if not r: return None, pd.DataFrame(columns=["week_start", "cases", "cases_dedup", "is_complete"])
        data_version_id = int(r[0])
    df = pd.read_sql_query("SELECT week_start, cases, cases_dedup, is_complete FROM weekly_asof WHERE data_version_id=? ORDER BY week_start", conn, params=(data_version_id,), parse_dates=["week_start"])
    return data_version_id, df


def save_version(conn, area_id: int, kind: str, weekly: pd.DataFrame, data_through_date: pd.Timestamp, username: str, source_file: str,
                 cases: pd.DataFrame | None = None, validation: ValidationResult | None = None, note: str = "") -> int:
    """Tạo data_version mới + snapshot tuần (bất biến). Không ghi đè phiên bản cũ."""
    payload = weekly.to_csv(index=False).encode(); checksum = hashlib.sha256(payload).hexdigest()
    cur = conn.execute("INSERT INTO data_versions(area_id, created_at, username, kind, source_file, n_rows, data_through_date, checksum, note, validation_json) VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (area_id, now_iso(), username, kind, source_file, int(len(cases)) if cases is not None else int(len(weekly)), str(pd.Timestamp(data_through_date).date()), checksum, note,
                        json.dumps({"stats": validation.stats, "warnings": validation.warnings} if validation else {}, ensure_ascii=False, default=str)))
    vid = int(cur.lastrowid)
    conn.executemany("INSERT INTO weekly_asof(data_version_id, area_id, week_start, cases, cases_dedup, is_complete) VALUES(?,?,?,?,?,?)",
                     [(vid, area_id, str(r.week_start.date()), int(r.cases), int(r.cases_dedup), int(r.is_complete)) for r in weekly.itertuples()])
    if cases is not None and len(cases):
        conn.executemany("INSERT INTO cases(data_version_id, area_id, ma_so, onset_date, report_date, dia_ban, phan_do, ket_qua_xn, nghi_trung, khu_vuc, nhom_tuoi, gioi) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                         [(vid, area_id, str(r.ma_so), str(r.onset.date()), str(r.report.date()) if pd.notna(r.report) else None,
                           str(getattr(r, "dia_ban", "") or ""), str(getattr(r, "phan_do", "") or ""), str(getattr(r, "ket_qua_xn", "") or ""), int(r.nghi_trung),
                           str(getattr(r, "khu_vuc", "") or ""), str(getattr(r, "nhom_tuoi", "") or ""), str(getattr(r, "gioi", "") or "")) for r in cases.itertuples()])
    conn.commit(); log_action(conn, username, "save_data_version", {"version": vid, "kind": kind, "n_weeks": int(len(weekly)), "through": str(pd.Timestamp(data_through_date).date())})
    return vid

"""Sinh DỮ LIỆU GIẢ LẬP an toàn cho demo/review (KHÔNG phải ca bệnh thật, không suy ra từ bản ghi cá nhân).

Chuỗi tuần được mô phỏng từ phân phối Negative Binomial với mùa vụ Fourier và hai "mùa dịch" nhân tạo (2022, 2025) có
biên độ ngẫu nhiên; chỉ tham số khí hậu mùa vụ chung của Đông Nam Bộ được dùng làm hình dạng. Mỗi tuần được "tách" thành
bản ghi ca giả với mã DEMO-xxxxxx, ngày khởi bệnh ngẫu nhiên trong tuần, ngày báo cáo = khởi bệnh + trễ ngẫu nhiên (0–10 ngày),
nhóm tuổi/giới ngẫu nhiên theo tỷ lệ cố định. Dùng seed cố định để tái lập.
Chạy: python -m app.demo_data  -> data/demo/demo_cases_synthetic.csv, demo_weekly_synthetic.csv
"""
from __future__ import annotations
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]; OUT = ROOT / "data" / "demo"


def make_weekly(seed: int = 2026, start: str = "2019-12-30", n_weeks: int = 337) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    weeks = pd.date_range(start, periods=n_weeks, freq="7D"); pos = np.arange(n_weeks)
    season = 1.0 + 0.9 * np.sin(2 * np.pi * (pos - 30) / 52.18) + 0.25 * np.sin(4 * np.pi * (pos - 10) / 52.18)
    base = 4.0 * np.clip(season, 0.15, None)
    years = weeks.year; amp = np.ones(n_weeks)
    for yr, a in ((2022, rng.uniform(4.5, 6.0)), (2025, rng.uniform(2.5, 3.5))):
        m = (years == yr); amp[m] = 1 + (a - 1) * np.clip(np.sin(np.pi * (pos[m] - pos[m].min()) / m.sum()), 0, None) ** 1.5
    mu = base * amp
    # tự tương quan nhẹ qua bộ lọc AR(1) trên log
    z = np.zeros(n_weeks)
    for i in range(1, n_weeks): z[i] = 0.6 * z[i - 1] + rng.normal(0, 0.25)
    mu = mu * np.exp(z - z.var() / 2)
    alpha = 0.25; y = rng.negative_binomial(1 / alpha, 1 / (1 + alpha * mu))
    df = pd.DataFrame({"week_start": weeks, "cases": y.astype(int)})
    df["cases_dedup"] = (df.cases - (rng.random(n_weeks) < 0.02)).clip(lower=0).astype(int)
    return df


def make_cases(weekly: pd.DataFrame, seed: int = 2026) -> pd.DataFrame:
    rng = np.random.default_rng(seed + 1); rows = []; k = 0
    age_groups = ["Dưới 1", "1–4", "5–9", "10–14", "15–24", "25–44", "45–64", "≥65"]; p_age = [0.01, 0.12, 0.26, 0.25, 0.10, 0.18, 0.06, 0.02]
    kp = [f"KP{i}" for i in range(1, 8)]
    for r in weekly.itertuples():
        for j in range(int(r.cases)):
            k += 1; onset = r.week_start + pd.Timedelta(days=int(rng.integers(0, 7)))
            delay = int(rng.choice([0, 1, 2, 3, 4, 5, 7, 10], p=[0.15, 0.25, 0.2, 0.15, 0.1, 0.07, 0.05, 0.03]))
            rows.append({"ma_so": f"DEMO-{k:06d}", "ngay_khoi_benh": onset.date(), "ngay_bao_cao": (onset + pd.Timedelta(days=delay)).date(), "dia_ban": "DEMO-PHUONG",
                         "nghi_trung": "Có" if (j < r.cases - r.cases_dedup) else "Không", "phan_do": rng.choice(["SXHD", "Có dấu hiệu cảnh báo", "Nặng"], p=[0.92, 0.06, 0.02]),
                         "ket_qua_xn": rng.choice(["Dương tính", "Không có kết quả"], p=[0.4, 0.6]), "khu_vuc": rng.choice(kp), "nhom_tuoi": rng.choice(age_groups, p=p_age), "gioi": rng.choice(["Nam", "Nữ"])})
    return pd.DataFrame(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    wk = make_weekly(); cs = make_cases(wk)
    wk.assign(week_start=wk.week_start.dt.date).to_csv(OUT / "demo_weekly_synthetic.csv", index=False)
    cs.to_csv(OUT / "demo_cases_synthetic.csv", index=False)
    (OUT / "README_DEMO_DATA.md").write_text("# Dữ liệu giả lập (synthetic) cho demo/review\n\nCác file trong thư mục này được SINH NGẪU NHIÊN bằng `app/demo_data.py` (seed cố định), KHÔNG phải ca bệnh thật của phường Trảng Dài, không suy ra từ bất kỳ bản ghi cá nhân nào. Chỉ dùng để chạy thử phần mềm; mọi số liệu dự báo/đánh giá trên dữ liệu này KHÔNG phải kết quả nghiên cứu. Kết quả nghiên cứu thật nằm trong gói RESEARCH_EVIDENCE (dữ liệu tổng hợp theo tuần).\n\n- demo_cases_synthetic.csv: bản ghi ca giả (mã DEMO-xxxxxx), có ngày báo cáo giả để thử chức năng.\n- demo_weekly_synthetic.csv: tổng hợp tuần tương ứng.\n", encoding="utf-8")
    print(len(wk), "tuần,", len(cs), "ca giả; tổng theo năm:", wk.groupby(wk.week_start.dt.year).cases.sum().to_dict())


if __name__ == "__main__":
    main()

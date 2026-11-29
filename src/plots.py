"""Biểu đồ nghiên cứu (matplotlib, PNG) -> results/figures/. Chạy: python src/plots.py"""
from __future__ import annotations
import json
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from common import RES, PROC, load_master, HORIZONS
from evaluate import load_forecasts, eval_window

FIG = RES / "figures"
plt.rcParams.update({"figure.dpi": 130, "font.size": 9, "axes.grid": True, "grid.alpha": 0.3})
C = {"actual": "#222222", "pred": "#1f77b4", "band80": "#1f77b4", "band95": "#1f77b4", "naive": "#999999", "temp": "#d62728", "rain": "#2ca02c", "rh": "#9467bd"}


def fig_cases(m):
    fig, ax = plt.subplots(figsize=(11, 3.6))
    ax.plot(m.week_start, m.weekly_cases_raw, color=C["actual"], lw=1.2, label="Số ca/tuần (gốc)")
    ax.plot(m.week_start, m.weekly_cases_deduplicated, color="#ff7f0e", lw=0.8, ls="--", label="Trừ nghi trùng")
    ax.axvspan(pd.Timestamp("2021-07-01"), pd.Timestamp("2021-12-31"), color="grey", alpha=0.15, label="Giãn cách COVID-19 / báo cáo thấp")
    ax.axvline(pd.Timestamp("2025-08-03"), color="purple", ls=":", lw=1, label="03/08/2025: nguồn ngừng ghi địa bàn cũ")
    ax.axvline(pd.Timestamp("2025-12-29"), color="brown", ls=":", lw=1, label="2026: hệ thống TT54")
    ax.set_title("Số ca SXHD theo tuần ISO – phường Trảng Dài (mới), 2020–06/2026"); ax.set_ylabel("ca/tuần"); ax.legend(fontsize=7, ncol=3)
    fig.tight_layout(); fig.savefig(FIG / "01_weekly_cases.png"); plt.close(fig)


def fig_weather(m):
    fig, axs = plt.subplots(4, 1, figsize=(11, 8), sharex=True)
    axs[0].plot(m.week_start, m.weekly_cases_raw, color=C["actual"]); axs[0].set_ylabel("ca/tuần")
    axs[1].plot(m.week_start, m.pw_tmean, color=C["temp"], label="POWER"); axs[1].plot(m.week_start, m.e5_tmean, color=C["temp"], alpha=0.4, label="ERA5"); axs[1].set_ylabel("T2M (°C)"); axs[1].legend(fontsize=7)
    axs[2].bar(m.week_start, m.pw_rain_sum, width=6, color=C["rain"], label="POWER"); axs[2].plot(m.week_start, m.chp_rain_sum, color="k", lw=0.6, alpha=0.6, label="CHIRPS (đa giác)"); axs[2].set_ylabel("mưa (mm/tuần)"); axs[2].legend(fontsize=7)
    axs[3].plot(m.week_start, m.pw_rh, color=C["rh"]); axs[3].set_ylabel("RH2M (%)")
    axs[0].set_title("Ca bệnh và khí tượng tuần tại trọng tâm phường Trảng Dài (NASA POWER, ERA5, CHIRPS)")
    fig.tight_layout(); fig.savefig(FIG / "02_weather_series.png"); plt.close(fig)


def fig_seasonality(m):
    d = m.copy(); d["iw"] = d.week_start.dt.isocalendar().week.values; d["yr"] = d.week_start.dt.isocalendar().year.values
    fig, ax = plt.subplots(figsize=(10, 3.8))
    for yr, g in d.groupby("yr"):
        ax.plot(g.iw, g.weekly_cases_raw, lw=0.8, alpha=0.6, label=str(yr))
    mean = d[d.yr <= 2025].groupby("iw").weekly_cases_raw.mean(); med = d[d.yr <= 2025].groupby("iw").weekly_cases_raw.median()
    ax.plot(mean.index, mean.values, color="k", lw=2.2, label="Trung bình 2020–2025"); ax.plot(med.index, med.values, color="k", lw=1.5, ls="--", label="Trung vị")
    ax.set_xlabel("Tuần ISO"); ax.set_ylabel("ca/tuần"); ax.set_title("Mùa vụ: số ca theo tuần trong năm"); ax.legend(fontsize=7, ncol=4)
    fig.tight_layout(); fig.savefig(FIG / "03_seasonality.png"); plt.close(fig)


def fig_lag_correlation(m, train_end="2022-12-31"):
    d = m[m.week_start <= pd.Timestamp(train_end)]
    ly = np.log1p(d.weekly_cases_raw)
    lags = range(0, 17)
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for col, lab, c in [("pw_tmean", "Nhiệt độ TB", C["temp"]), ("pw_rain_sum", "Mưa tuần", C["rain"]), ("pw_rh", "Độ ẩm", C["rh"]), ("chp_rain_sum", "Mưa CHIRPS", "#8c564b")]:
        r = [ly.corr(d[col].shift(L), method="spearman") for L in lags]
        ax.plot(list(lags), r, marker="o", ms=3, label=lab, color=c)
    ax.axhline(0, color="k", lw=0.7); ax.set_xlabel("Độ trễ (tuần, khí tượng trước số ca)"); ax.set_ylabel("Spearman ρ với log(1+ca)")
    ax.set_title(f"Tương quan chéo theo độ trễ – chỉ dùng tập huấn luyện ban đầu (đến {train_end})"); ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(FIG / "04_lag_correlation.png"); plt.close(fig)


def fig_forecast_vs_actual(fc, model_names: dict[int, str], start="2023-01-01", end="2026-06-07"):
    """model_names: {h: (exp, model)} mô hình được chọn cho mỗi h."""
    for h in HORIZONS:
        exp, name = model_names[h]
        d = fc[(fc.exp == exp) & (fc.model == name) & (fc.h == h)].sort_values("target_week")
        d = d[d.target_week.between(pd.Timestamp(start), pd.Timestamp(end))]
        nv = fc[(fc.exp == "main") & (fc.model == "naive") & (fc.h == h)].sort_values("target_week")
        fig, ax = plt.subplots(figsize=(11, 3.8))
        if "lo95" in d and d.lo95.notna().any():
            ax.fill_between(d.target_week, d.lo95, d.hi95, color=C["band95"], alpha=0.12, label="KDB 95%")
            ax.fill_between(d.target_week, d.lo80, d.hi80, color=C["band80"], alpha=0.25, label="KDB 80%")
        ax.plot(d.target_week, d.y_true, color=C["actual"], lw=1.3, label="Thực tế")
        ax.plot(d.target_week, d.y_pred, color=C["pred"], lw=1.2, label=f"Dự báo {name} (h={h})")
        ax.plot(nv.target_week, nv.y_pred, color=C["naive"], lw=0.8, ls="--", label="Naive")
        ax.axvspan(pd.Timestamp("2025-01-01"), pd.Timestamp("2025-12-31"), color="orange", alpha=0.06); ax.text(pd.Timestamp("2025-02-01"), ax.get_ylim()[1] * 0.92, "TEST 2025", fontsize=8, color="darkorange")
        ax.axvspan(pd.Timestamp("2026-01-01"), pd.Timestamp(end), color="brown", alpha=0.06); ax.text(pd.Timestamp("2026-01-15"), ax.get_ylim()[1] * 0.92, "2026 (TT54)", fontsize=8, color="brown")
        ax.set_title(f"Dự báo trước {h} tuần so với thực tế (rolling-origin, huấn luyện lại hằng tuần)"); ax.set_ylabel("ca/tuần"); ax.legend(fontsize=7, ncol=5, loc="upper left")
        fig.tight_layout(); fig.savefig(FIG / f"0{4 + HORIZONS.index(h) + 1}_forecast_h{h}.png"); plt.close(fig)


def fig_metrics_by_horizon(summary: pd.DataFrame, window="test_2025", models=None):
    s = summary[summary.window == window]
    if models: s = s[s.model.isin(models)]
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.8))
    for metric, ax in zip(("MAE", "RMSE"), axs):
        p = s.pivot_table(index="h", columns="model", values=metric)
        p.plot(ax=ax, marker="o", ms=3); ax.set_title(f"{metric} theo thời hạn – {window}"); ax.set_xlabel("h (tuần)"); ax.set_xticks(HORIZONS); ax.legend(fontsize=6, ncol=2)
    fig.tight_layout(); fig.savefig(FIG / f"09_metrics_by_horizon_{window}.png"); plt.close(fig)


def fig_intervals_and_alerts(fc, model_names, thr: float, start="2025-01-01", end="2026-06-07"):
    fig, axs = plt.subplots(len(HORIZONS), 1, figsize=(11, 10), sharex=True)
    for ax, h in zip(axs, HORIZONS):
        exp, name = model_names[h]
        d = fc[(fc.exp == exp) & (fc.model == name) & (fc.h == h)].sort_values("target_week"); d = d[d.target_week.between(pd.Timestamp(start), pd.Timestamp(end))]
        if "lo95" in d: ax.fill_between(d.target_week, d.lo95, d.hi95, color=C["band95"], alpha=0.12); ax.fill_between(d.target_week, d.lo80, d.hi80, color=C["band80"], alpha=0.25)
        ax.plot(d.target_week, d.y_true, color=C["actual"], lw=1.2); ax.plot(d.target_week, d.y_pred, color=C["pred"], lw=1.1)
        ax.axhline(thr, color="red", ls="--", lw=0.9); ax.text(d.target_week.min(), thr * 1.05, f"ngưỡng cảnh báo = {thr:.0f} ca (P90 tập huấn luyện)", color="red", fontsize=7)
        miss = d[(d.y_true < d.lo95) | (d.y_true > d.hi95)]; ax.scatter(miss.target_week, miss.y_true, color="red", s=14, zorder=5, label="ngoài KDB 95%")
        ax.set_ylabel(f"h={h}"); ax.legend(fontsize=7, loc="upper left")
    axs[0].set_title("Khoảng dự báo 80/95% và ngưỡng cảnh báo – tập kiểm tra 2025 và 2026")
    fig.tight_layout(); fig.savefig(FIG / "10_intervals_alerts.png"); plt.close(fig)


def fig_ablation(abl: pd.DataFrame, window="dev_2023_2024"):
    s = abl[abl.window == window]
    fig, axs = plt.subplots(1, 3, figsize=(12, 3.6), sharey=False)
    for ax, kind in zip(axs, ("lgbm", "xgb", "rf")):
        p = s[s.model.str.startswith(kind + "_")].pivot_table(index="config", columns="h", values="MAE").reindex(["A", "B", "C", "D", "E", "F", "F_all"])
        p.plot(kind="bar", ax=ax, width=0.8); ax.set_title(f"{kind}: MAE theo cấu hình ablation ({window})"); ax.set_xlabel("cấu hình"); ax.legend(title="h", fontsize=6)
    fig.tight_layout(); fig.savefig(FIG / f"11_ablation_{window}.png"); plt.close(fig)


if __name__ == "__main__":
    m = load_master()
    fig_cases(m); fig_weather(m); fig_seasonality(m); fig_lag_correlation(m)
    print("Đã vẽ 01–04. Các hình dự báo được vẽ bởi src/make_results.py sau khi có kết quả.")

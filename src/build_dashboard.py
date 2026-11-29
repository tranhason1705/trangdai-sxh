"""Dashboard nguyên mẫu (HTML tĩnh, Plotly) cho CDC: số ca gần nhất, dự báo 8 tuần, KDB 80/95%,
xu hướng, ngày cập nhật dữ liệu, ngày phát hành, mô hình/phiên bản, cảnh báo dữ liệu.
Chạy: python src/build_dashboard.py --issue-date 2026-06-13  (sau khi đã có results/metrics/model_choice_by_horizon.json)
Đầu ra: results/dashboard.html
"""
from __future__ import annotations
import argparse, json
import numpy as np, pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from common import RES, CFG, load_master
from forecast import forecast_dengue, VERSION


def build(issue_date: str) -> str:
    m = load_master()
    fc = forecast_dengue(issue_date, list(range(1, 9)), save_models=False)
    choice = json.loads((RES / "metrics" / "model_choice_by_horizon.json").read_text(encoding="utf-8"))
    t = pd.Timestamp(fc.issue_week_start.iloc[0])
    hist = m[(m.week_start <= t) & (m.week_start > t - pd.Timedelta(weeks=26))]
    fc["tw"] = pd.to_datetime(fc.target_week_start)
    thr = float(m.loc[m.week_start <= pd.Timestamp(CFG["backtest"]["initial_train_end"]), "weekly_cases_raw"].quantile(0.9))

    fig = make_subplots(rows=1, cols=1)
    fig.add_trace(go.Scatter(x=hist.week_start, y=hist.weekly_cases_raw, mode="lines+markers", name="Số ca thực tế (26 tuần gần nhất)", line=dict(color="#222", width=2)))
    x_band = pd.concat([fc.tw, fc.tw[::-1]]);
    fig.add_trace(go.Scatter(x=x_band, y=pd.concat([fc.hi95, fc.lo95[::-1]]), fill="toself", fillcolor="rgba(31,119,180,0.12)", line=dict(width=0), name="Khoảng dự báo 95%", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x_band, y=pd.concat([fc.hi80, fc.lo80[::-1]]), fill="toself", fillcolor="rgba(31,119,180,0.28)", line=dict(width=0), name="Khoảng dự báo 80%", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=pd.concat([pd.Series([t]), fc.tw]), y=pd.concat([pd.Series([float(hist.weekly_cases_raw.iloc[-1])]), fc.point]), mode="lines+markers",
                             name="Dự báo trung tâm", line=dict(color="#1f77b4", width=2, dash="dash"),
                             hovertemplate="Tuần %{x|%d/%m/%Y}: %{y:.1f} ca<extra></extra>"))
    fig.add_hline(y=thr, line=dict(color="red", dash="dot"), annotation_text=f"Ngưỡng cảnh báo P90 (2020–2022) = {thr:.0f} ca/tuần", annotation_position="top left")
    fig.add_vline(x=t + pd.Timedelta(days=3.5), line=dict(color="grey", dash="dot"))
    fig.update_layout(title=f"Dự báo SXHD phường Trảng Dài – phát {issue_date}, tuần quan sát cuối bắt đầu {t.date()}", yaxis_title="ca/tuần",
                      xaxis_title="Tuần (thứ Hai)", template="plotly_white", height=460, legend=dict(orientation="h", y=-0.2))
    chart = fig.to_html(full_html=False, include_plotlyjs="https://cdnjs.cloudflare.com/ajax/libs/plotly.js/2.35.2/plotly.min.js")

    last4 = m[(m.week_start <= t)].tail(4).weekly_cases_raw.values
    prev4 = m[(m.week_start <= t)].tail(8).head(4).weekly_cases_raw.values
    trend_now = "tăng" if last4.sum() > prev4.sum() else ("giảm" if last4.sum() < prev4.sum() else "ổn định")
    f8 = fc.point.values; trend_fc = "tăng" if f8[-1] > last4[-1] * 1.1 else ("giảm" if f8[-1] < last4[-1] * 0.9 else "đi ngang")
    rows = "".join(f"<tr><td>{r.h}</td><td>{pd.Timestamp(r.target_week_start).strftime('%d/%m')}–{pd.Timestamp(r.target_week_end).strftime('%d/%m/%Y')}</td>"
                   f"<td><b>{r.point:.1f}</b></td><td>{r.lo80:.0f} – {r.hi80:.0f}</td><td>{r.lo95:.0f} – {r.hi95:.0f}</td><td>{r.model}</td><td>{'⚠ ≥ ngưỡng' if r.point >= thr else ''}</td></tr>"
                   for r in fc.itertuples())
    warn = fc.warnings.iloc[0] or "Không có cảnh báo dữ liệu."
    tested = {int(h): v for h, v in choice.items()}
    perf = "".join(f"<li>h={h}: {v['label']} — MAE dev 2023–24 = {v['dev_MAE']:.2f}, MAE test 2025 = {v['test_MAE']:.2f} (naive: {v['naive_test_MAE']:.2f})</li>" for h, v in sorted(tested.items()))
    html = f"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>Dashboard dự báo SXHD Trảng Dài</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#222;max-width:1200px}} .kpi{{display:flex;gap:16px;flex-wrap:wrap}}
.card{{border:1px solid #ddd;border-radius:8px;padding:12px 16px;min-width:180px;background:#fafafa}} .card .v{{font-size:26px;font-weight:600}}
table{{border-collapse:collapse;width:100%;margin-top:8px}} th,td{{border:1px solid #ddd;padding:6px 8px;text-align:center}} th{{background:#f0f0f0}}
.warn{{background:#fff4e5;border-left:4px solid #ff9800;padding:8px 12px;margin:12px 0}} .meta{{color:#555;font-size:13px}}</style></head><body>
<h1>Dự báo số ca sốt xuất huyết Dengue – phường Trảng Dài (mới), Đồng Nai</h1>
<p class="meta">Nguyên mẫu nghiên cứu, không phải sản phẩm vận hành chính thức. Phiên bản pipeline {VERSION}. Ngày phát hành dự báo: {fc.forecast_issued_utc.iloc[0][:19]} UTC. Dữ liệu ca bệnh cập nhật đến: {fc.data_last_updated.iloc[0]} (tuần hoàn chỉnh cuối: {t.date()}). Khí tượng: NASA POWER đến {m.week_start.max().date()} (tuần).</p>
<div class="kpi">
<div class="card"><div>Ca tuần gần nhất ({t.strftime('%d/%m')})</div><div class="v">{int(last4[-1])}</div></div>
<div class="card"><div>Tổng 4 tuần gần nhất</div><div class="v">{int(last4.sum())}</div><div>4 tuần trước đó: {int(prev4.sum())} → xu hướng {trend_now}</div></div>
<div class="card"><div>Dự báo tuần +1</div><div class="v">{fc.point.iloc[0]:.1f}</div><div>80%: {fc.lo80.iloc[0]:.0f}–{fc.hi80.iloc[0]:.0f}</div></div>
<div class="card"><div>Dự báo tuần +4</div><div class="v">{fc.point.iloc[3]:.1f}</div><div>80%: {fc.lo80.iloc[3]:.0f}–{fc.hi80.iloc[3]:.0f}</div></div>
<div class="card"><div>Dự báo tuần +8</div><div class="v">{fc.point.iloc[7]:.1f}</div><div>80%: {fc.lo80.iloc[7]:.0f}–{fc.hi80.iloc[7]:.0f}</div></div>
<div class="card"><div>Xu hướng dự báo 8 tuần</div><div class="v">{trend_fc}</div></div>
</div>
<div class="warn"><b>Cảnh báo dữ liệu:</b> {warn} Chuỗi lịch sử là chuỗi đã hoàn thiện theo ngày khởi bệnh; số ca các tuần gần nhất trong vận hành thực tế có thể còn tăng do báo cáo trễ.</div>
{chart}
<h2>Bảng dự báo 8 tuần tới</h2>
<table><tr><th>h</th><th>Tuần đích</th><th>Dự báo điểm</th><th>KDB 80%</th><th>KDB 95%</th><th>Mô hình</th><th>Cảnh báo</th></tr>{rows}</table>
<h2>Mô hình và hiệu năng kiểm định (rolling-origin, huấn luyện lại hằng tuần)</h2><ul>{perf}</ul>
<p class="meta">Mô hình cho h = 3, 5, 6, 7 dùng mô hình của horizon gần nhất trong {{1,2,4,8}}. Khoảng dự báo: phân phối Negative Binomial (mô hình negbin) hoặc conformal trên sai số ngoài mẫu (mô hình cây/baseline). Xem reports/FORECASTING_RESULTS.md và MODEL_RECOMMENDATION.md.</p>
</body></html>"""
    out = RES / "dashboard.html"; out.write_text(html, encoding="utf-8")
    return str(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--issue-date", default=CFG["cases"]["data_cutoff"]); a = ap.parse_args()
    print("->", build(a.issue_date))

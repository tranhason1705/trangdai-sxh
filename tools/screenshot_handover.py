"""Chụp 14 ảnh giao diện THẬT (Playwright/Chromium) từ ứng dụng đang chạy trên CSDL DEMO giả lập.
python tools/screenshot_handover.py --url http://localhost:8602 --user admin --password ... --out handover/02_SOFTWARE_SCREENSHOTS
Ảnh 1440×900 (trình chiếu) và full-page khi cần; ghi SCREENSHOT_INDEX.md kèm thời điểm chụp."""
import argparse, time
from datetime import datetime
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DEMO_CSV = ROOT / "data/demo/demo_cases_synthetic.csv"


def shot(pg, path, full=False, clip=None):
    time.sleep(1.5); pg.screenshot(path=str(path), full_page=full, clip=clip)


def main(url, user, pw, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True); idx = []
    def rec(name, desc, func): idx.append((name, desc, func, datetime.now().strftime("%Y-%m-%d %H:%M")))
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=2)
        pg.goto(url, wait_until="networkidle"); time.sleep(2); shot(pg, out / "01_Login.png"); rec("01_Login.png", "Màn hình đăng nhập (có nhãn BẢN DEMO – dữ liệu giả lập)", "Đăng nhập / xác thực")
        pg.get_by_label("Tên đăng nhập").fill(user); pg.get_by_label("Mật khẩu").fill(pw); pg.get_by_role("button", name="Đăng nhập").click(); time.sleep(7)
        shot(pg, out / "02_Dashboard_Overview.png"); rec("02_Dashboard_Overview.png", "Tổng quan: địa bàn, ngày cập nhật, tuần dịch tễ, số ca tuần gần nhất, tổng 4 tuần, xu hướng, mức tín hiệu; băng chế độ thử nghiệm", "Màn hình 1 – Tổng quan")
        pg.get_by_text("52", exact=True).first.click(); time.sleep(3); shot(pg, out / "03_Weekly_Cases.png"); rec("03_Weekly_Cases.png", "Biểu đồ số ca theo tuần (52 tuần lịch sử) + phần dự báo", "Biểu đồ số ca theo tuần")
        pg.get_by_text("26", exact=True).first.click(); time.sleep(3)
        ch = pg.locator(".js-plotly-plot").first; ch.scroll_into_view_if_needed(); time.sleep(1); ch.screenshot(path=str(out / "04_Forecast_8_Weeks.png")); rec("04_Forecast_8_Weeks.png", "Biểu đồ dự báo 8 tuần: dự báo trung tâm, dải 80% và 95%, ngưỡng theo dõi, vùng dự báo", "Dự báo 8 tuần với KDB")
        tbl = pg.get_by_text("Dự báo 8 tuần tới").first; tbl.scroll_into_view_if_needed(); time.sleep(1); shot(pg, out / "05_Forecast_Details.png"); rec("05_Forecast_Details.png", "Bảng dự báo 8 tuần (điểm, KDB 80/95%, trạng thái kiểm định, vượt ngưỡng) và chi tiết một tuần dự báo", "Bảng dự báo & chi tiết tuần")
        al = pg.get_by_text("Tín hiệu nguy cơ (thử nghiệm)").first; al.scroll_into_view_if_needed(); time.sleep(1); shot(pg, out / "06_Risk_Alerts.png"); rec("06_Risk_Alerts.png", "Tín hiệu nguy cơ theo ngưỡng cấu hình (ngưỡng nghiên cứu), cảnh báo dữ liệu/độ tin cậy", "Cảnh báo nguy cơ")
        ex = pg.get_by_text("Xuất báo cáo").first; ex.scroll_into_view_if_needed(); time.sleep(1); shot(pg, out / "13_Export_Report.png"); rec("13_Export_Report.png", "Nút xuất Excel tổng hợp, Báo cáo tuần PDF, Biểu đồ PNG (tải về thật, kiểm thử test_exports)", "Xuất báo cáo")
        # Nhập liệu
        pg.get_by_text("📥 Nhập liệu & dữ liệu", exact=True).first.click(); time.sleep(6); shot(pg, out / "07_Data_Import.png"); rec("07_Data_Import.png", "Giao diện tải file CSV/Excel ca bệnh, mốc 'dữ liệu đầy đủ đến ngày'", "Nhập liệu")
        # tải file demo có lỗi để minh chứng kiểm tra
        bad = out / "_demo_upload_with_errors.csv"
        import pandas as pd
        d = pd.read_csv(DEMO_CSV).tail(60).copy(); d.loc[d.index[0], "ngay_khoi_benh"] = "31/02/2026"; d.loc[d.index[1], "ma_so"] = ""; d = pd.concat([d, d.iloc[[2]]]); d["ho_ten"] = "DEMO"
        d.to_csv(bad, index=False)
        pg.locator("input[type=file]").first.set_input_files(str(bad)); time.sleep(8); shot(pg, out / "08_Data_Validation.png", full=True); rec("08_Data_Validation.png", "Kết quả kiểm tra file demo cố ý có lỗi: ngày sai (31/02), thiếu mã, mã trùng, cột họ tên bị loại; bảng bản ghi bất thường; thay đổi so với lần trước", "Kiểm tra dữ liệu thiếu/sai/trùng")
        pg.get_by_text("Phiên bản dữ liệu", exact=False).first.click(); time.sleep(5); shot(pg, out / "09_Data_Versions.png", full=True); rec("09_Data_Versions.png", "Danh sách phiên bản dữ liệu (bất biến), so sánh hai phiên bản theo tuần, tuần chưa hoàn chỉnh", "Quản lý phiên bản dữ liệu / as-of")
        # Đánh giá
        pg.get_by_text("📈 Đánh giá mô hình", exact=True).first.click(); time.sleep(7); shot(pg, out / "10_Model_Evaluation.png"); rec("10_Model_Evaluation.png", "Chỉ tiêu MAE/RMSE/bias/bao phủ theo horizon cho các dự báo đã phát (nhãn mô phỏng hồi cứu), so với Naive/MA2", "Đánh giá hiệu năng")
        g = pg.get_by_text("Thực tế và dự báo các tuần đã qua").first; g.scroll_into_view_if_needed(); time.sleep(1); shot(pg, out / "11_Forecast_vs_Actual.png"); rec("11_Forecast_vs_Actual.png", "Đối chiếu dự báo với số thực tế các tuần đã qua và độ chính xác theo thời gian", "Dự báo vs thực tế")
        pg.get_by_text("🕘 Lịch sử dự báo đã phát", exact=True).first.click(); time.sleep(5); shot(pg, out / "12_Forecast_History.png", full=True); rec("12_Forecast_History.png", "Lịch sử mọi lượt phát (thời điểm, người phát, tuần chốt, chế độ, phiên bản dữ liệu) và chi tiết một lượt kèm sai số đã đối chiếu, cấu hình lưu kèm", "Lịch sử dự báo bất biến")
        # Quản trị
        pg.get_by_text("🛠 Quản trị", exact=True).first.click(); time.sleep(5); shot(pg, out / "14_Administration.png", full=True); rec("14_Administration.png", "Quản trị: người dùng/vai trò, ngưỡng cảnh báo, sao lưu & toàn vẹn, nhật ký", "Quản trị & phân quyền")
        b.close()
    lines = ["# SCREENSHOT_INDEX.md — Ảnh giao diện thật (Streamlit, CSDL DEMO giả lập)", "", "Môi trường: ứng dụng chạy thật tại " + url + ", Chromium headless 1440×900, dữ liệu GIẢ LẬP (`data/demo/`), tài khoản demo. Không ảnh nào được dựng lại/vẽ tay.", "",
             "| Ảnh | Nội dung | Chức năng minh chứng | Thời điểm chụp |", "|---|---|---|---|"] + [f"| {n} | {d} | {f} | {t} |" for n, d, f, t in idx]
    lines += ["", "Chưa có trong phần mềm (không tạo ảnh giả): bản đồ nguy cơ theo khu phố; lịch chạy tự động; màn hình nhiều địa bàn."]
    (out / "SCREENSHOT_INDEX.md").write_text("\n".join(lines), encoding="utf-8"); print("saved", len(idx), "ảnh")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--url", default="http://localhost:8602"); ap.add_argument("--user", default="admin"); ap.add_argument("--password", required=True); ap.add_argument("--out", default="handover/02_SOFTWARE_SCREENSHOTS")
    a = ap.parse_args(); main(a.url, a.user, a.password, a.out)

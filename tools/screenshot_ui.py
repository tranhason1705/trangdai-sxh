"""Chụp màn hình giao diện thật bằng Playwright (Chromium headless). Yêu cầu ứng dụng đang chạy tại URL.
python tools/screenshot_ui.py --url http://localhost:8601 --user admin --password ... --out results/screenshots"""
import argparse, time
from pathlib import Path
from playwright.sync_api import sync_playwright


def main(url, user, pw, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1440, "height": 1800})
        pg.goto(url, wait_until="networkidle"); time.sleep(2); pg.screenshot(path=str(out / "00_dang_nhap.png"), full_page=True)
        pg.get_by_label("Tên đăng nhập").fill(user); pg.get_by_label("Mật khẩu").fill(pw); pg.get_by_role("button", name="Đăng nhập").click()
        time.sleep(6); pg.screenshot(path=str(out / "01_tong_quan.png"), full_page=True)
        for i, (label, fname) in enumerate([("📥 Nhập liệu & dữ liệu", "02_nhap_lieu.png"), ("📈 Đánh giá mô hình", "03_danh_gia.png"), ("🛠 Quản trị", "04_quan_tri.png")]):
            try:
                pg.get_by_text(label, exact=True).first.click(); time.sleep(7); pg.screenshot(path=str(out / fname), full_page=True)
            except Exception as e:  # noqa: BLE001
                print("bỏ qua", label, e)
        b.close()
    print("Đã lưu vào", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--url", default="http://localhost:8601"); ap.add_argument("--user", default="admin"); ap.add_argument("--password", required=True); ap.add_argument("--out", default="results/screenshots")
    a = ap.parse_args(); main(a.url, a.user, a.password, a.out)

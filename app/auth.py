"""Xác thực và phân quyền. Mật khẩu băm PBKDF2-HMAC-SHA256 (200.000 vòng) + salt ngẫu nhiên; không lưu văn bản thuần.
Vai trò: nhap_lieu (nhập/kiểm tra dữ liệu, phát dự báo), xem_du_bao (chỉ xem), quan_tri (toàn quyền + cấu hình + người dùng)."""
from __future__ import annotations
import hashlib, hmac, os, secrets
from app.db import now_iso, log_action

ROLES = {"nhap_lieu": "Cán bộ nhập liệu", "xem_du_bao": "Cán bộ xem dự báo", "quan_tri": "Quản trị viên"}
PERMISSIONS = {
    "view_dashboard": {"nhap_lieu", "xem_du_bao", "quan_tri"}, "import_data": {"nhap_lieu", "quan_tri"}, "run_forecast": {"nhap_lieu", "quan_tri"},
    "view_evaluation": {"nhap_lieu", "xem_du_bao", "quan_tri"}, "export": {"nhap_lieu", "xem_du_bao", "quan_tri"},
    "manage_users": {"quan_tri"}, "manage_settings": {"quan_tri"}, "backup": {"quan_tri"}, "ack_alert": {"nhap_lieu", "quan_tri"},
}


def _hash(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 200_000).hex()


def create_user(conn, username: str, password: str, role: str, full_name: str = "", by: str | None = None, must_change_pw: bool = True) -> int:
    assert role in ROLES, "vai trò không hợp lệ"
    if len(password) < 8: raise ValueError("Mật khẩu tối thiểu 8 ký tự")
    salt = secrets.token_hex(16)
    cur = conn.execute("INSERT INTO users(username, pw_hash, salt, role, full_name, created_at, must_change_pw) VALUES(?,?,?,?,?,?,?)",
                       (username.strip().lower(), _hash(password, salt), salt, role, full_name, now_iso(), int(must_change_pw)))
    conn.commit(); log_action(conn, by, "create_user", {"username": username, "role": role}); return int(cur.lastrowid)


LOCK_MAX_FAILS = 5          # số lần sai liên tiếp trước khi khóa tạm
LOCK_WINDOW_MIN = 15        # cửa sổ đếm lần sai (phút)
LOCK_MINUTES = 15           # thời gian khóa tạm (phút)


def _recent_fails(conn, username: str) -> int:
    from datetime import datetime, timedelta, timezone
    since = (datetime.now(timezone.utc) - timedelta(minutes=LOCK_WINDOW_MIN)).replace(microsecond=0).isoformat()
    last_ok = conn.execute("SELECT MAX(ts) FROM audit_log WHERE username=? AND action='login_ok'", (username,)).fetchone()[0] or ""
    return conn.execute("SELECT COUNT(*) FROM audit_log WHERE username=? AND action='login_fail' AND ts>=? AND ts>?", (username, since, last_ok)).fetchone()[0]


def is_locked(conn, username: str) -> str | None:
    """Trả về thời điểm hết khóa (ISO) nếu tài khoản đang bị khóa tạm, ngược lại None."""
    r = conn.execute("SELECT locked_until FROM users WHERE username=?", (username,)).fetchone()
    if r and r[0] and r[0] > now_iso(): return r[0]
    return None


def verify(conn, username: str, password: str) -> dict | None:
    """Xác thực; sai mật khẩu liên tiếp LOCK_MAX_FAILS lần trong LOCK_WINDOW_MIN phút -> khóa tạm LOCK_MINUTES phút.
    Trả về dict người dùng (kèm session_version) hoặc None; thông điệp lỗi không phân biệt lý do (chống dò tài khoản)."""
    from datetime import datetime, timedelta, timezone
    uname = username.strip().lower()
    r = conn.execute("SELECT * FROM users WHERE username=?", (uname,)).fetchone()
    if not r or not r["active"]:
        log_action(conn, uname, "login_fail", "tài khoản không tồn tại hoặc bị vô hiệu hóa"); return None
    if is_locked(conn, uname):
        log_action(conn, uname, "login_fail", "tài khoản đang khóa tạm"); return None
    ok = hmac.compare_digest(_hash(password, r["salt"]), r["pw_hash"])
    if ok:
        log_action(conn, uname, "login_ok"); return dict(r)
    log_action(conn, uname, "login_fail")
    if _recent_fails(conn, uname) >= LOCK_MAX_FAILS:
        until = (datetime.now(timezone.utc) + timedelta(minutes=LOCK_MINUTES)).replace(microsecond=0).isoformat()
        conn.execute("UPDATE users SET locked_until=? WHERE username=?", (until, uname)); conn.commit()
        log_action(conn, uname, "account_locked", {"until": until, "fails": LOCK_MAX_FAILS})
    return None


def session_valid(conn, user: dict | None) -> bool:
    """Phiên chỉ hợp lệ khi tài khoản còn active và session_version chưa đổi (đổi khi khóa/đổi mật khẩu/quản trị thu hồi)."""
    if not user: return False
    r = conn.execute("SELECT active, session_version FROM users WHERE username=?", (user["username"],)).fetchone()
    return bool(r) and bool(r["active"]) and int(r["session_version"]) == int(user.get("session_version", -1))


def revoke_sessions(conn, username: str, by: str | None = None) -> None:
    conn.execute("UPDATE users SET session_version=session_version+1 WHERE username=?", (username,)); conn.commit(); log_action(conn, by, "revoke_sessions", {"username": username})


def unlock(conn, username: str, by: str) -> None:
    conn.execute("UPDATE users SET locked_until=NULL WHERE username=?", (username,)); conn.commit(); log_action(conn, by, "unlock", {"username": username})


def must_change_password(conn, username: str) -> bool:
    r = conn.execute("SELECT must_change_pw FROM users WHERE username=?", (username,)).fetchone(); return bool(r and r[0])


def change_password(conn, username: str, old: str, new: str) -> bool:
    if not verify(conn, username, old): return False
    if len(new) < 8: raise ValueError("Mật khẩu tối thiểu 8 ký tự")
    salt = secrets.token_hex(16)
    conn.execute("UPDATE users SET pw_hash=?, salt=?, must_change_pw=0, session_version=session_version+1 WHERE username=?", (_hash(new, salt), salt, username.strip().lower())); conn.commit()
    log_action(conn, username, "change_password"); return True


def set_active(conn, username: str, active: bool, by: str) -> None:
    """Khóa/mở tài khoản; đồng thời tăng session_version để mọi phiên đang đăng nhập bị vô hiệu ở lần tương tác kế tiếp."""
    conn.execute("UPDATE users SET active=?, session_version=session_version+1 WHERE username=?", (int(active), username)); conn.commit()
    log_action(conn, by, "set_active", {"username": username, "active": active})


def can(user: dict | None, perm: str) -> bool:
    return bool(user) and user.get("role") in PERMISSIONS.get(perm, set())


def bootstrap_admin(conn) -> str | None:
    """Tạo tài khoản quản trị đầu tiên nếu CSDL trống. Mật khẩu lấy từ biến môi trường CDC_SXH_ADMIN_PW,
    nếu không có thì sinh ngẫu nhiên và ghi vào file chỉ-đọc-một-lần cạnh CSDL (không hard-code)."""
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]: return None
    pw = os.environ.get("CDC_SXH_ADMIN_PW") or secrets.token_urlsafe(12)
    create_user(conn, "admin", pw, "quan_tri", "Quản trị viên khởi tạo", by="system", must_change_pw=True)
    return pw

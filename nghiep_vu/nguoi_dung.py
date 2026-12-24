# Người dùng đăng nhập: tạo tài khoản, mật khẩu (lưu dạng băm), phiên đăng nhập.
import hashlib
import hmac
import re
import secrets
import time
from datetime import datetime, timedelta

from nghiep_vu.co_so_du_lieu import mo_ket_noi
from nghiep_vu.phan_quyen import VAI_TRO

SO_GIO_PHIEN = 12             # đăng nhập hết hạn sau 12 giờ
SO_LAN_SAI_TOI_DA = 5         # sai mật khẩu quá số lần này thì khóa tạm
THOI_GIAN_KHOA_GIAY = 300     # khóa tạm 5 phút
DO_DAI_MAT_KHAU_TOI_THIEU = 6
_MAU_TEN_DANG_NHAP = re.compile(r"^[a-z0-9._-]{3,30}$")
_dang_sai = {}                # tên đăng nhập -> (số lần sai, lúc bắt đầu đếm); chỉ giữ trong bộ nhớ


def bam_mat_khau(mat_khau, muoi=None):
    muoi = muoi or secrets.token_hex(16)
    ket_qua = hashlib.pbkdf2_hmac("sha256", mat_khau.encode("utf-8"), bytes.fromhex(muoi), 200_000)
    return f"pbkdf2${muoi}${ket_qua.hex()}"


def dung_mat_khau(mat_khau, da_bam):
    try:
        _, muoi, _ = da_bam.split("$")
    except ValueError:
        return False
    return hmac.compare_digest(bam_mat_khau(mat_khau, muoi), da_bam)


def _kiem_tra_mat_khau_moi(mat_khau):
    if len(mat_khau or "") < DO_DAI_MAT_KHAU_TOI_THIEU:
        raise ValueError(f"Mật khẩu cần ít nhất {DO_DAI_MAT_KHAU_TOI_THIEU} ký tự.")


def _dong_sang_dict(dong):
    return {
        "id": dong["id"], "ten_dang_nhap": dong["ten_dang_nhap"], "ten_hien_thi": dong["ten_hien_thi"],
        "vai_tro": dong["vai_tro"], "ten_vai_tro": VAI_TRO.get(dong["vai_tro"], dong["vai_tro"]),
        "nhan_vien_id": dong["nhan_vien_id"], "dang_hoat_dong": bool(dong["dang_hoat_dong"]),
    }


def co_nguoi_dung_nao():
    ket_noi = mo_ket_noi()
    n = ket_noi.execute("SELECT COUNT(*) FROM nguoi_dung").fetchone()[0]
    ket_noi.close()
    return n > 0


def danh_sach():
    ket_noi = mo_ket_noi()
    cac_dong = ket_noi.execute(
        "SELECT n.*, d.ten_doi_tac AS ten_nhan_vien FROM nguoi_dung n LEFT JOIN doi_tac d ON d.id = n.nhan_vien_id ORDER BY n.id").fetchall()
    ket_noi.close()
    ket_qua = []
    for dong in cac_dong:
        muc = _dong_sang_dict(dong)
        muc["ten_nhan_vien"] = dong["ten_nhan_vien"] or ""
        ket_qua.append(muc)
    return ket_qua


def _so_admin_hoat_dong(ket_noi, tru_id=None):
    return ket_noi.execute(
        "SELECT COUNT(*) FROM nguoi_dung WHERE vai_tro = 'admin' AND dang_hoat_dong = 1 AND id != ?", (tru_id or 0,)).fetchone()[0]


def _kiem_tra_chung(ten_hien_thi, vai_tro, nhan_vien_id, ket_noi):
    if not str(ten_hien_thi or "").strip():
        raise ValueError("Chưa nhập tên hiển thị.")
    if vai_tro not in VAI_TRO:
        raise ValueError("Vai trò không hợp lệ.")
    if nhan_vien_id:
        nv = ket_noi.execute("SELECT la_noi_bo FROM doi_tac WHERE id = ?", (nhan_vien_id,)).fetchone()
        if nv is None or not nv["la_noi_bo"]:
            raise ValueError("Nhân viên được chọn không tồn tại.")


def them(ten_dang_nhap, ten_hien_thi, mat_khau, vai_tro, nhan_vien_id=None):
    ten_dang_nhap = str(ten_dang_nhap or "").strip().lower()
    if not _MAU_TEN_DANG_NHAP.match(ten_dang_nhap):
        raise ValueError("Tên đăng nhập gồm 3-30 ký tự: chữ thường không dấu, số, dấu chấm, gạch ngang hoặc gạch dưới.")
    _kiem_tra_mat_khau_moi(mat_khau)
    ket_noi = mo_ket_noi()
    try:
        _kiem_tra_chung(ten_hien_thi, vai_tro, nhan_vien_id, ket_noi)
        if ket_noi.execute("SELECT 1 FROM nguoi_dung WHERE ten_dang_nhap = ?", (ten_dang_nhap,)).fetchone():
            raise ValueError("Tên đăng nhập này đã có người dùng.")
        con_tro = ket_noi.execute(
            "INSERT INTO nguoi_dung (ten_dang_nhap, ten_hien_thi, mat_khau_bam, vai_tro, nhan_vien_id) VALUES (?, ?, ?, ?, ?)",
            (ten_dang_nhap, ten_hien_thi.strip(), bam_mat_khau(mat_khau), vai_tro, nhan_vien_id or None))
        ket_noi.commit()
        return con_tro.lastrowid
    finally:
        ket_noi.close()


def sua(nguoi_dung_id, ten_hien_thi, vai_tro, nhan_vien_id, dang_hoat_dong, mat_khau_moi=""):
    """Sửa tài khoản. Luôn phải còn ít nhất một Admin đang hoạt động. Khóa tài khoản hoặc đổi mật khẩu thì đăng xuất người đó."""
    ket_noi = mo_ket_noi()
    try:
        hien_tai = ket_noi.execute("SELECT * FROM nguoi_dung WHERE id = ?", (nguoi_dung_id,)).fetchone()
        if hien_tai is None:
            raise ValueError("Không tìm thấy người dùng này.")
        _kiem_tra_chung(ten_hien_thi, vai_tro, nhan_vien_id, ket_noi)
        con_admin = vai_tro == "admin" and dang_hoat_dong
        if hien_tai["vai_tro"] == "admin" and hien_tai["dang_hoat_dong"] and not con_admin and _so_admin_hoat_dong(ket_noi, nguoi_dung_id) == 0:
            raise ValueError("Phải còn ít nhất một Admin đang hoạt động.")
        cau_lenh = "UPDATE nguoi_dung SET ten_hien_thi = ?, vai_tro = ?, nhan_vien_id = ?, dang_hoat_dong = ?"
        tham_so = [ten_hien_thi.strip(), vai_tro, nhan_vien_id or None, 1 if dang_hoat_dong else 0]
        if mat_khau_moi:
            _kiem_tra_mat_khau_moi(mat_khau_moi)
            cau_lenh += ", mat_khau_bam = ?"
            tham_so.append(bam_mat_khau(mat_khau_moi))
        ket_noi.execute(cau_lenh + " WHERE id = ?", tham_so + [nguoi_dung_id])
        if mat_khau_moi or not dang_hoat_dong or vai_tro != hien_tai["vai_tro"]:
            ket_noi.execute("DELETE FROM phien_dang_nhap WHERE nguoi_dung_id = ?", (nguoi_dung_id,))
        ket_noi.commit()
    finally:
        ket_noi.close()


def doi_mat_khau_cua_toi(nguoi_dung_id, mat_khau_cu, mat_khau_moi, giu_phien=None):
    _kiem_tra_mat_khau_moi(mat_khau_moi)
    ket_noi = mo_ket_noi()
    try:
        dong = ket_noi.execute("SELECT mat_khau_bam FROM nguoi_dung WHERE id = ?", (nguoi_dung_id,)).fetchone()
        if dong is None or not dung_mat_khau(mat_khau_cu or "", dong["mat_khau_bam"]):
            raise ValueError("Mật khẩu hiện tại chưa đúng.")
        ket_noi.execute("UPDATE nguoi_dung SET mat_khau_bam = ? WHERE id = ?", (bam_mat_khau(mat_khau_moi), nguoi_dung_id))
        # Đăng xuất các nơi khác, giữ lại phiên đang dùng
        ket_noi.execute("DELETE FROM phien_dang_nhap WHERE nguoi_dung_id = ? AND ma_bam != ?", (nguoi_dung_id, giu_phien or ""))
        ket_noi.commit()
    finally:
        ket_noi.close()


def dat_lai_mat_khau_theo_ten(ten_dang_nhap, mat_khau_moi):
    """Dùng cho lệnh dat_lai_mat_khau.py khi quên mật khẩu: đặt mật khẩu mới, mở khóa tài khoản, đăng xuất mọi nơi."""
    _kiem_tra_mat_khau_moi(mat_khau_moi)
    ket_noi = mo_ket_noi()
    try:
        dong = ket_noi.execute("SELECT id FROM nguoi_dung WHERE ten_dang_nhap = ?", (str(ten_dang_nhap).strip().lower(),)).fetchone()
        if dong is None:
            raise ValueError("Không có tài khoản này.")
        ket_noi.execute("UPDATE nguoi_dung SET mat_khau_bam = ?, dang_hoat_dong = 1 WHERE id = ?", (bam_mat_khau(mat_khau_moi), dong["id"]))
        ket_noi.execute("DELETE FROM phien_dang_nhap WHERE nguoi_dung_id = ?", (dong["id"],))
        ket_noi.commit()
    finally:
        ket_noi.close()
    _dang_sai.clear()


# ---------------------------------------------------------------------------
# Phiên đăng nhập
# ---------------------------------------------------------------------------

def _bam_ma_phien(ma):
    return hashlib.sha256(ma.encode("utf-8")).hexdigest()


def dang_nhap(ten_dang_nhap, mat_khau):
    """Đúng thì trả về (mã phiên để đặt vào cookie, thông tin người dùng)."""
    ten = str(ten_dang_nhap or "").strip().lower()
    so_lan, tu_luc = _dang_sai.get(ten, (0, 0))
    if so_lan >= SO_LAN_SAI_TOI_DA and time.time() - tu_luc < THOI_GIAN_KHOA_GIAY:
        raise ValueError("Đăng nhập sai quá nhiều lần. Vui lòng thử lại sau vài phút.")
    if so_lan and time.time() - tu_luc >= THOI_GIAN_KHOA_GIAY:
        so_lan = 0
    ket_noi = mo_ket_noi()
    try:
        dong = ket_noi.execute("SELECT * FROM nguoi_dung WHERE ten_dang_nhap = ?", (ten,)).fetchone()
        # Luôn băm một lần dù không có tài khoản, để thời gian trả lời không lộ tài khoản nào tồn tại
        dung = dung_mat_khau(mat_khau or "", dong["mat_khau_bam"] if dong else bam_mat_khau("x"))
        if dong is None or not dung or not dong["dang_hoat_dong"]:
            _dang_sai[ten] = (so_lan + 1, tu_luc if so_lan else time.time())
            raise ValueError("Tên đăng nhập hoặc mật khẩu chưa đúng.")
        _dang_sai.pop(ten, None)
        ma = secrets.token_urlsafe(32)
        het_han = (datetime.now() + timedelta(hours=SO_GIO_PHIEN)).strftime("%Y-%m-%d %H:%M:%S")
        ket_noi.execute("DELETE FROM phien_dang_nhap WHERE het_han < ?", (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
        ket_noi.execute("INSERT INTO phien_dang_nhap (ma_bam, nguoi_dung_id, het_han) VALUES (?, ?, ?)", (_bam_ma_phien(ma), dong["id"], het_han))
        ket_noi.commit()
        return ma, _dong_sang_dict(dong)
    finally:
        ket_noi.close()


def tim_theo_phien(ma):
    """Người dùng đang đăng nhập theo mã phiên trong cookie; None nếu chưa đăng nhập, hết hạn hoặc tài khoản bị khóa."""
    if not ma:
        return None
    ket_noi = mo_ket_noi()
    try:
        dong = ket_noi.execute(
            """SELECT n.* FROM phien_dang_nhap p JOIN nguoi_dung n ON n.id = p.nguoi_dung_id
               WHERE p.ma_bam = ? AND p.het_han >= ? AND n.dang_hoat_dong = 1""",
            (_bam_ma_phien(ma), datetime.now().strftime("%Y-%m-%d %H:%M:%S"))).fetchone()
        return _dong_sang_dict(dong) if dong else None
    finally:
        ket_noi.close()


def dang_xuat(ma):
    if not ma:
        return
    ket_noi = mo_ket_noi()
    ket_noi.execute("DELETE FROM phien_dang_nhap WHERE ma_bam = ?", (_bam_ma_phien(ma),))
    ket_noi.commit()
    ket_noi.close()


def ma_bam_cua(ma):
    return _bam_ma_phien(ma or "")

"""Kiểm thử xóa phiếu nhập và phiếu bán: chỉ phiếu Đặt hàng hoặc Đã hủy mới xóa được.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_xoa_phieu"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.bang_gia import dat_gia_don_vi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu, xoa_phieu, doc_phieu, tim_kiem_phieu
from nghiep_vu.phieu_ban import (
    PhieuBan, DongPhieuBan, luu_phieu_ban_moi, doi_trang_thai_phieu_ban, xoa_phieu_ban, doc_phieu_ban,
)
from nghiep_vu.ton_kho import tinh_ton_kho


def kiem_tra(mo_ta, dieu_kien):
    print(("ĐẠT   " if dieu_kien else "LỖI   ") + mo_ta)
    assert dieu_kien, mo_ta


def phai_bao_loi(mo_ta, ham, noi_dung_loi):
    try:
        ham()
    except ValueError as loi:
        kiem_tra(mo_ta, noi_dung_loi in str(loi))
    else:
        kiem_tra(mo_ta + " (đáng lẽ phải báo lỗi)", False)


def dem(bang):
    kn = mo_ket_noi()
    try:
        # Xóa là xóa mềm: chỉ đếm phiếu (và dòng hàng của phiếu) chưa bị xóa
        if bang in ("phieu_nhap", "phieu_ban"):
            cau = f"SELECT COUNT(*) AS n FROM {bang} WHERE da_xoa = 0"
        else:
            cha = bang.replace("chi_tiet_", "")
            cau = f"SELECT COUNT(*) AS n FROM {bang} c JOIN {cha} p ON p.id = c.{cha}_id WHERE p.da_xoa = 0"
        return kn.execute(cau).fetchone()["n"]
    finally:
        kn.close()


def ton(sp):
    kn = mo_ket_noi()
    try:
        return tinh_ton_kho(kn, None).get(sp.id, 0)
    finally:
        kn.close()


tao_bang()
kn = mo_ket_noi()
BAN_LE = kn.execute("SELECT id FROM bang_gia WHERE ma_mac_dinh = 'ban_le'").fetchone()["id"]
kn.close()
ncc = DoiTac("NCC", la_nha_cung_cap=True)
luu_doi_tac_moi(ncc)
sp = SanPham("Hàng A", "chai", ["A01"])
luu_san_pham_moi(sp)
dat_gia_don_vi(BAN_LE, sp.id, "", 150000)

# ---- Phiếu nhập
n1 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 10, "chai", don_gia=100000)]); luu_phieu_moi(n1)
n2 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 20, "chai", don_gia=100000)]); luu_phieu_moi(n2)
n3 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 5, "chai", don_gia=100000)]); luu_phieu_moi(n3)
doi_trang_thai_phieu(n2.id, "hoan_thanh")
doi_trang_thai_phieu(n3.id, "da_huy")
kiem_tra("tồn là 20 từ phiếu hoàn thành", ton(sp) == 20)
phai_bao_loi("phiếu nhập hoàn thành không xóa được", lambda: xoa_phieu(n2.id), "đã hoàn thành")
kiem_tra("phiếu hoàn thành vẫn còn và tồn không đổi", doc_phieu(mo_ket_noi(), n2.id) is not None and ton(sp) == 20)
xoa_phieu(n1.id)
kiem_tra("xóa phiếu nhập Đặt hàng: phiếu và dòng hàng mất", doc_phieu(mo_ket_noi(), n1.id) is None and dem("chi_tiet_phieu_nhap") == 2)
xoa_phieu(n3.id)
kiem_tra("xóa phiếu nhập Đã hủy được", doc_phieu(mo_ket_noi(), n3.id) is None and dem("chi_tiet_phieu_nhap") == 1)
kiem_tra("tồn kho không đổi sau khi xóa", ton(sp) == 20)
_kn = mo_ket_noi()
kiem_tra("xóa mềm: phiếu và dòng hàng vẫn nằm trong cơ sở dữ liệu",
         _kn.execute("SELECT da_xoa FROM phieu_nhap WHERE id = ?", (n1.id,)).fetchone()["da_xoa"] == 1
         and _kn.execute("SELECT COUNT(*) AS n FROM chi_tiet_phieu_nhap WHERE phieu_nhap_id = ?", (n1.id,)).fetchone()["n"] >= 1)
_kn.close()
kiem_tra("phiếu đã xóa không còn trong danh sách tìm kiếm", all(x.id != n1.id for x in tim_kiem_phieu(mo_ket_noi(), "")))
phai_bao_loi("xóa lại phiếu đã xóa", lambda: xoa_phieu(n1.id), "Không tìm thấy")
phai_bao_loi("xóa phiếu nhập không tồn tại", lambda: xoa_phieu(9999), "Không tìm thấy")
doi_trang_thai_phieu(n2.id, "dat_hang")
xoa_phieu(n2.id)
kiem_tra("mở lại rồi xóa được; tồn về 0", ton(sp) == 0 and dem("phieu_nhap") == 0)

# ---- Phiếu bán
n4 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 30, "chai", don_gia=100000)]); luu_phieu_moi(n4)
doi_trang_thai_phieu(n4.id, "hoan_thanh")
b1 = PhieuBan(cac_dong=[DongPhieuBan(sp.id, 4)]); luu_phieu_ban_moi(b1)
b2 = PhieuBan(cac_dong=[DongPhieuBan(sp.id, 6)]); luu_phieu_ban_moi(b2)
b3 = PhieuBan(cac_dong=[DongPhieuBan(sp.id, 7)]); luu_phieu_ban_moi(b3)
doi_trang_thai_phieu_ban(b2.id, "hoan_thanh")
doi_trang_thai_phieu_ban(b3.id, "da_huy")
kiem_tra("tồn 24 sau khi bán 6", ton(sp) == 24)
phai_bao_loi("phiếu bán hoàn thành không xóa được", lambda: xoa_phieu_ban(b2.id), "đã hoàn thành")
xoa_phieu_ban(b1.id)
kiem_tra("xóa phiếu bán Đặt hàng được", doc_phieu_ban(mo_ket_noi(), b1.id) is None)
xoa_phieu_ban(b3.id)
kiem_tra("xóa phiếu bán Đã hủy được; dòng hàng cũng mất", doc_phieu_ban(mo_ket_noi(), b3.id) is None and dem("chi_tiet_phieu_ban") == 1)
kiem_tra("tồn kho không đổi", ton(sp) == 24)
phai_bao_loi("xóa phiếu bán không tồn tại", lambda: xoa_phieu_ban(9999), "Không tìm thấy")
doi_trang_thai_phieu_ban(b2.id, "da_huy")
kiem_tra("hủy phiếu hoàn thành trả lại tồn", ton(sp) == 30)
xoa_phieu_ban(b2.id)
kiem_tra("hủy rồi xóa được; không còn phiếu bán", dem("phieu_ban") == 0 and dem("chi_tiet_phieu_ban") == 0)
b4 = PhieuBan(cac_dong=[DongPhieuBan(sp.id, 1)]); luu_phieu_ban_moi(b4)
kiem_tra("mã phiếu mới vẫn tiếp tục đếm, không trùng mã đã xóa", b4.ma_phieu not in (b1.ma_phieu, b2.ma_phieu, b3.ma_phieu))
print("Tất cả kiểm thử xóa phiếu đã đạt.")

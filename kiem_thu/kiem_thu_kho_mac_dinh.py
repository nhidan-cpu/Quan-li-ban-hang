"""Chọn kho trên phiếu bán: kho mặc định có mọi sản phẩm; kho khác nhận sản phẩm đã nhập vào kho đó.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_kho_mac_dinh"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "kho.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.kho import Kho, luu_kho_moi
from nghiep_vu.bang_gia import dat_gia_don_vi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi
from nghiep_vu.phieu_ban import PhieuBan, DongPhieuBan, luu_phieu_ban_moi, doc_gia_von_cac_san_pham

tao_bang()
kn = mo_ket_noi()
kho_chinh = kn.execute("SELECT id FROM kho WHERE la_mac_dinh = 1").fetchone()["id"]
ban_le = kn.execute("SELECT id FROM bang_gia WHERE ma_mac_dinh = 'ban_le'").fetchone()["id"]
kn.close()
sp = SanPham(ten_san_pham="Nước suối", don_vi_tinh_chinh="chai")
luu_san_pham_moi(sp)
dat_gia_don_vi(ban_le, sp.id, "", 5000)
kho_b = luu_kho_moi(Kho("Kho B"))


def ban(kho_id):
    return luu_phieu_ban_moi(PhieuBan(kho_id=kho_id, cac_dong=[DongPhieuBan(sp.id, 1)]))


def trong_kho(kho_id):
    kn = mo_ket_noi()
    try:
        return doc_gia_von_cac_san_pham(kn, [sp.id], kho_id)[sp.id]["trong_kho"]
    finally:
        kn.close()


assert trong_kho(kho_chinh) is True
assert ban(kho_chinh)
print("ĐẠT   chọn Kho chính thì bán được mọi sản phẩm")

assert trong_kho(kho_b) is False
try:
    ban(kho_b)
    raise AssertionError("Kho B chưa có sản phẩm mà vẫn bán được")
except ValueError as loi:
    assert "không tồn tại trong kho" in str(loi)
print("ĐẠT   kho chưa có sản phẩm thì bị chặn")

ncc = DoiTac("NCC A", la_nha_cung_cap=True)
luu_doi_tac_moi(ncc)
luu_phieu_moi(PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 10, "chai", don_gia=3000)], kho_id=kho_b))
assert trong_kho(kho_b) is True
assert ban(kho_b)
print("ĐẠT   sản phẩm đã nhập vào kho thì bán được từ kho đó")

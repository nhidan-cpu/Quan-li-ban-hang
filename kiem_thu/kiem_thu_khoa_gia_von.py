"""Bình quân di động và khóa giá vốn.  Chạy:  python -m kiem_thu.kiem_thu_khoa_gia_von"""
import tempfile
import time
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "gv.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.bang_gia import dat_gia_don_vi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu
from nghiep_vu.phieu_ban import PhieuBan, DongPhieuBan, luu_phieu_ban_moi, luu_sua_phieu_ban, doi_trang_thai_phieu_ban
from nghiep_vu.gia_von import tinh_gia_von

tao_bang()
kn = mo_ket_noi()
ban_le = kn.execute("SELECT id FROM bang_gia WHERE ma_mac_dinh = 'ban_le'").fetchone()["id"]
kn.close()
ncc = DoiTac("NCC", la_nha_cung_cap=True)
luu_doi_tac_moi(ncc)


def hang(ten):
    sp = SanPham(ten_san_pham=ten, don_vi_tinh_chinh="cái")
    luu_san_pham_moi(sp)
    dat_gia_don_vi(ban_le, sp.id, "", 50000)
    return sp


def nhap(sp, so, gia):
    p = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, so, "cái", don_gia=gia)])
    luu_phieu_moi(p)
    doi_trang_thai_phieu(p.id, "hoan_thanh")


def von(phieu_id):
    kn = mo_ket_noi()
    try:
        return [r["gia_von"] for r in kn.execute("SELECT gia_von FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ? ORDER BY thu_tu", (phieu_id,))]
    finally:
        kn.close()


def hien_tai(sp):
    kn = mo_ket_noi()
    try:
        return tinh_gia_von(kn)[sp.id]
    finally:
        kn.close()


a, b = hang("A"), hang("B")
nhap(a, 10, 10000)
nhap(a, 10, 20000)
hd = PhieuBan(trang_thai="hoan_thanh", cac_dong=[DongPhieuBan(a.id, 15)])
luu_phieu_ban_moi(hd)
assert von(hd.id) == [15000]
time.sleep(1.1)      # thời điểm lưu tính đến giây
nhap(a, 15, 19000)
assert hien_tai(a) == 18000
print("ĐẠT   bình quân di động đúng ví dụ 15.000 -> 18.000")

nhap(b, 5, 7000)
luu_sua_phieu_ban(PhieuBan(id=hd.id, cac_dong=[DongPhieuBan(a.id, 16), DongPhieuBan(b.id, 1)]))
assert von(hd.id) == [15000, 7000]
print("ĐẠT   sửa hóa đơn: sản phẩm cũ giữ giá, sản phẩm mới lấy giá hiện tại")
doi_trang_thai_phieu_ban(hd.id, "dat_hang")
doi_trang_thai_phieu_ban(hd.id, "hoan_thanh")
assert von(hd.id) == [15000, 7000]
print("ĐẠT   mở lại rồi hoàn thành vẫn giữ giá cũ")

don = PhieuBan(cac_dong=[DongPhieuBan(a.id, 1)])
luu_phieu_ban_moi(don)
assert von(don.id) == [None]
doi_trang_thai_phieu_ban(don.id, "hoan_thanh")
assert von(don.id)[0] is not None
print("ĐẠT   đặt hàng khóa giá lúc hoàn thành")

kn = mo_ket_noi()
kn.execute("ALTER TABLE chi_tiet_phieu_ban DROP COLUMN gia_von")
kn.execute("ALTER TABLE chi_tiet_phieu_ban DROP COLUMN gia_von_uoc_tinh")
kn.commit()
kn.close()
tao_bang()
assert von(hd.id)[0] is not None
print("ĐẠT   nâng cấp: hóa đơn cũ được điền giá vốn ước tính")

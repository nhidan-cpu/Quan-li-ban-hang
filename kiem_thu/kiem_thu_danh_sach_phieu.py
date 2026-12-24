"""Kiểm thử danh sách phiếu (gom phiếu nhập và phiếu bán). Dùng file dữ liệu tạm.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_danh_sach_phieu"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.danh_sach_phieu import liet_ke_phieu
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu
from nghiep_vu.phieu_ban import PhieuBan, luu_phieu_ban_moi


def kiem_tra(mo_ta, dieu_kien):
    print(("ĐẠT   " if dieu_kien else "LỖI   ") + mo_ta)
    assert dieu_kien, mo_ta


def ds(**kw):
    ket_noi = mo_ket_noi()
    try:
        return liet_ke_phieu(ket_noi, **kw)
    finally:
        ket_noi.close()


tao_bang()
kiem_tra("chưa có phiếu nào thì danh sách trống", ds() == [])

ncc = DoiTac("Công ty ABC", la_nha_cung_cap=True, tab="nha_cung_cap")
luu_doi_tac_moi(ncc)
sp = SanPham("Nước suối", "chai", ma_san_pham=["NS1"])
luu_san_pham_moi(sp)
pn = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 10, "chai", don_gia=5000)])
luu_phieu_moi(pn)
luu_phieu_ban_moi(PhieuBan())
luu_phieu_ban_moi(PhieuBan())
# phiếu bán sỉ cũ (dữ liệu từ trước khi bỏ phiếu bán sỉ) vẫn hiện, như phiếu bán lẻ
_kn = mo_ket_noi()
_kn.execute("UPDATE phieu_ban SET loai_hinh = 'ban_si' WHERE id = (SELECT MAX(id) FROM phieu_ban)")
_kn.commit()
_kn.close()

tat_ca = ds()
kiem_tra("gom đủ 3 phiếu (1 nhập, 2 bán; phiếu sỉ cũ hiện như bán lẻ)",
         sorted(p["loai"] for p in tat_ca) == ["ban_le", "ban_le", "nhap_hang"])
nhap = ds(loai="nhap_hang")
kiem_tra("lọc loại nhập hàng", len(nhap) == 1 and nhap[0]["doi_tac"] == "Công ty ABC"
         and nhap[0]["thanh_tien"] == 50000 and nhap[0]["so_dong"] == 1 and nhap[0]["ten_loai"] == "Nhập hàng")
kiem_tra("lọc bán hàng", len(ds(loai="ban_le")) == 2)
kiem_tra("tìm theo tên nhà cung cấp", len(ds(tu_khoa="abc")) == 1)
kiem_tra("tìm theo mã phiếu", len(ds(tu_khoa=pn.ma_phieu)) == 1)
kiem_tra("lọc theo trạng thái đặt hàng: cả 3", len(ds(trang_thai="dat_hang")) == 3)
doi_trang_thai_phieu(pn.id, "hoan_thanh")
kiem_tra("lọc hoàn thành: chỉ phiếu nhập", [p["loai"] for p in ds(trang_thai="hoan_thanh")] == ["nhap_hang"])
kiem_tra("mỗi phiếu có tên trạng thái", all(p["ten_trang_thai"] for p in ds()))

for tham_so in ({"loai": "xyz"}, {"trang_thai": "xyz"}):
    try:
        ds(**tham_so)
        kiem_tra("tham số lạ phải báo lỗi", False)
    except ValueError:
        kiem_tra(f"tham số lạ {tham_so} bị chặn", True)
print("\nTất cả kiểm thử danh sách phiếu đã đạt.")

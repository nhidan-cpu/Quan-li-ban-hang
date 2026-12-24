"""Kiểm thử trừ tồn kho khi phiếu bán Hoàn thành: tồn, giá trị tồn, giá vốn bình quân.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_ton_kho_ban"""
import tempfile
from datetime import datetime
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, DonViChuyenDoi, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.bang_gia import dat_gia_don_vi
from nghiep_vu.kho import Kho, luu_kho_moi, doc_chi_tiet_kho, them_san_pham_vao_kho
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu
from nghiep_vu.phieu_ban import (
    PhieuBan, DongPhieuBan, luu_phieu_ban_moi, luu_sua_phieu_ban, doi_trang_thai_phieu_ban, huy_phieu_ban,
    doc_gia_von_cac_san_pham, doc_phieu_ban,
)
from nghiep_vu.ton_kho import tinh_ton_kho
from nghiep_vu.gia_von import tinh_gia_von_kho


def kiem_tra(mo_ta, dieu_kien):
    print(("ĐẠT   " if dieu_kien else "LỖI   ") + mo_ta)
    assert dieu_kien, mo_ta


def ton(sp, kho_id=None):
    kn = mo_ket_noi()
    try:
        return tinh_ton_kho(kn, kho_id).get(sp.id, 0)
    finally:
        kn.close()


def dong_kho(kho_id, sp):
    kn = mo_ket_noi()
    try:
        return next(d for d in doc_chi_tiet_kho(kn, kho_id)["cac_san_pham"] if d["san_pham_id"] == sp.id)
    finally:
        kn.close()


def gia_von(kho_id, sp):
    kn = mo_ket_noi()
    try:
        return tinh_gia_von_kho(kn, kho_id).get(sp.id)
    finally:
        kn.close()


tao_bang()
kn = mo_ket_noi()
MAC_DINH = kn.execute("SELECT id FROM kho WHERE la_mac_dinh = 1").fetchone()["id"]
BAN_LE = kn.execute("SELECT id FROM bang_gia WHERE ma_mac_dinh = 'ban_le'").fetchone()["id"]
kn.close()
ncc = DoiTac("NCC", la_nha_cung_cap=True)
luu_doi_tac_moi(ncc)
sp = SanPham("Hàng A", "chai", ["A01"], [DonViChuyenDoi("A12", "thùng", 12)])
luu_san_pham_moi(sp)
dat_gia_don_vi(BAN_LE, sp.id, "", 150000)
dat_gia_don_vi(BAN_LE, sp.id, "thùng", 1700000)
k2 = Kho("Kho phụ")
luu_kho_moi(k2)
them_san_pham_vao_kho(k2.id, [sp.id])

# Ví dụ của bạn: lô 1 10 x 100.000, lô 2 5 x 101.000
for sl, gia in ((10, 100000), (5, 101000)):
    pn = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, sl, "chai", don_gia=gia)])
    luu_phieu_moi(pn)
    doi_trang_thai_phieu(pn.id, "hoan_thanh")
d = dong_kho(MAC_DINH, sp)
kiem_tra("trước khi bán: tồn 15, giá trị 1.505.000, giá vốn 100.333,33",
         d["so_luong_ton"] == 15 and d["gia_tri_ton"] == 1505000 and d["gia_von_binh_quan"] == 100333.33)

# Đặt hàng chưa trừ tồn
b1 = PhieuBan(cac_dong=[DongPhieuBan(sp.id, 4)])
luu_phieu_ban_moi(b1)
kiem_tra("phiếu bán Đặt hàng chưa trừ tồn", ton(sp) == 15)
doi_trang_thai_phieu_ban(b1.id, "hoan_thanh")
d = dong_kho(MAC_DINH, sp)
kiem_tra("hoàn thành bán 4: tồn 11, giá vốn giữ 100.333,33, giá trị tồn 1.103.666,67",
         ton(sp) == 11 and d["so_luong_ton"] == 11 and d["gia_von_binh_quan"] == 100333.33 and d["gia_tri_ton"] == 1103666.67)
kiem_tra("giá vốn trong bảng giá (tính theo kho) cũng giữ 100.333,33", abs(gia_von(MAC_DINH, sp) - 100333.3333) < 0.01)

# Bán theo đơn vị quy đổi: 1 thùng = 12 chai
b2 = PhieuBan(cac_dong=[DongPhieuBan(sp.id, 1, "thùng")])
luu_phieu_ban_moi(b2)
doi_trang_thai_phieu_ban(b2.id, "hoan_thanh")
kiem_tra("bán 1 thùng trừ 12 chai: tồn âm -1 (đang cho phép)", ton(sp) == -1)
d = dong_kho(MAC_DINH, sp)
kiem_tra("tồn âm: giá trị tồn 0, giá vốn để trống ở form kho", d["so_luong_ton"] == -1 and d["gia_tri_ton"] == 0 and d["gia_von_binh_quan"] is None)
kiem_tra("hết tồn (tồn <= 0): giá vốn trong bảng giá giữ giá nhập lần gần nhất 101.000", gia_von(MAC_DINH, sp) == 101000)

# Mở lại phiếu hoàn thành thì tồn trả về; hủy không trừ
doi_trang_thai_phieu_ban(b2.id, "dat_hang")
kiem_tra("mở lại phiếu về Đặt hàng: tồn trả về 11", ton(sp) == 11)
huy_phieu_ban(b2.id)
kiem_tra("phiếu đã hủy không trừ tồn", ton(sp) == 11)

# Sửa số lượng phiếu hoàn thành (mở lại, sửa, hoàn thành lại)
luu_sua_phieu_ban(PhieuBan(id=b1.id, trang_thai="dat_hang", cac_dong=[DongPhieuBan(sp.id, 6)]))
kiem_tra("mở lại và sửa số lượng: chưa trừ", ton(sp) == 15)
luu_sua_phieu_ban(PhieuBan(id=b1.id, trang_thai="hoan_thanh"))
kiem_tra("hoàn thành lại 6: tồn 9", ton(sp) == 9)
b3 = PhieuBan(trang_thai="hoan_thanh", cac_dong=[DongPhieuBan(sp.id, 2)])
luu_phieu_ban_moi(b3)
kiem_tra("tạo thẳng Hoàn thành trừ ngay: tồn 7", ton(sp) == 7)

# Kho riêng
b4 = PhieuBan(kho_id=k2.id, trang_thai="hoan_thanh", cac_dong=[DongPhieuBan(sp.id, 3)])
luu_phieu_ban_moi(b4)
kiem_tra("bán từ kho phụ chỉ trừ kho phụ", ton(sp, MAC_DINH) == 7 and ton(sp, k2.id) == -3 and ton(sp) == 4)

kn = mo_ket_noi()
tt = doc_gia_von_cac_san_pham(kn, [sp.id])[sp.id]
tt2 = doc_gia_von_cac_san_pham(kn, [sp.id], k2.id)[sp.id]
kn.close()
kiem_tra("form bán hàng lấy được tồn kèm gợi ý giá nhập: kho mặc định 7, kho phụ -3",
         tt["ton"] == 7 and tt["goi_y"] is not None and tt2["ton"] == -3 and tt2["goi_y"] is None)

# ---------------------------------------------------------------- Kho xuất chung của phiếu, chặn sản phẩm ngoài kho
sp2 = SanPham("Hàng B", "chai", ["B01"])
luu_san_pham_moi(sp2)
dat_gia_don_vi(BAN_LE, sp2.id, "", 20000)


def doc(pid):
    kn = mo_ket_noi()
    try:
        return doc_phieu_ban(kn, pid)
    finally:
        kn.close()


def phai_bao_loi(mo_ta, ham, noi_dung_loi):
    try:
        ham()
    except ValueError as loi:
        kiem_tra(mo_ta, noi_dung_loi in str(loi))
    else:
        kiem_tra(mo_ta + " (đáng lẽ phải báo lỗi)", False)


phai_bao_loi("chọn kho xuất mà sản phẩm không thuộc kho thì chặn lưu, báo rõ tên kho",
             lambda: luu_phieu_ban_moi(PhieuBan(kho_id=k2.id, cac_dong=[DongPhieuBan(sp2.id, 1)])),
             'Sản phẩm "Hàng B" không tồn tại trong kho Kho phụ.')
c1 = PhieuBan(cac_dong=[DongPhieuBan(sp2.id, 1)])
luu_phieu_ban_moi(c1)
d = doc(c1.id)
kiem_tra("chưa chọn kho xuất: không chặn, mặc định kho mặc định, kho_da_chon = False",
         d["kho_da_chon"] is False and d["kho_id"] == MAC_DINH)
c2 = PhieuBan(kho_id=k2.id, cac_dong=[DongPhieuBan(sp.id, 1)])
luu_phieu_ban_moi(c2)
kiem_tra("chọn kho xuất hợp lệ: kho_da_chon = True", doc(c2.id)["kho_da_chon"] is True and doc(c2.id)["kho_id"] == k2.id)
phai_bao_loi("sửa thêm sản phẩm ngoài kho thì chặn",
             lambda: luu_sua_phieu_ban(PhieuBan(id=c2.id, cac_dong=[DongPhieuBan(sp.id, 1), DongPhieuBan(sp2.id, 1)])),
             "không tồn tại trong kho Kho phụ")
luu_sua_phieu_ban(PhieuBan(id=c2.id, bo_chon_kho=True, cac_dong=[DongPhieuBan(sp.id, 1), DongPhieuBan(sp2.id, 1)]))
d = doc(c2.id)
kiem_tra("bỏ chọn kho xuất thì lưu được mọi sản phẩm, về kho mặc định", d["kho_da_chon"] is False and d["kho_id"] == MAC_DINH)
luu_sua_phieu_ban(PhieuBan(id=c2.id, ghi_chu="giữ kho"))
kiem_tra("sửa không gửi kho thì giữ như cũ", doc(c2.id)["kho_da_chon"] is False)
kn = mo_ket_noi()
tt = doc_gia_von_cac_san_pham(kn, [sp.id, sp2.id], k2.id)
tt0 = doc_gia_von_cac_san_pham(kn, [sp.id, sp2.id])
kn.close()
kiem_tra("form biết sản phẩm nào thuộc kho đã chọn (trong_kho); không chọn kho thì None",
         tt[sp.id]["trong_kho"] is True and tt[sp2.id]["trong_kho"] is False and tt0[sp.id]["trong_kho"] is None)

# ---------------------------------------------------------------- Hủy phiếu đã hoàn thành trả lại tồn; bán quá tồn vẫn lưu
t0 = ton(sp, MAC_DINH)
h1 = PhieuBan(trang_thai="hoan_thanh", cac_dong=[DongPhieuBan(sp.id, 5)])
luu_phieu_ban_moi(h1)
kiem_tra("hoàn thành bán 5 trừ tồn", ton(sp, MAC_DINH) == t0 - 5)
doi_trang_thai_phieu_ban(h1.id, "da_huy")
kiem_tra("hủy phiếu đã hoàn thành: tồn được tính lại (trả 5)", ton(sp, MAC_DINH) == t0 and doc(h1.id)["trang_thai"] == "da_huy")
phai_bao_loi("phiếu đã hủy là cuối", lambda: doi_trang_thai_phieu_ban(h1.id, "dat_hang"), "không thể chuyển")
ton_hien = ton(sp2, MAC_DINH)
h2 = PhieuBan(trang_thai="hoan_thanh", cac_dong=[DongPhieuBan(sp2.id, 3)])
luu_phieu_ban_moi(h2)
kiem_tra("bán khi chưa có tồn vẫn lưu được, tồn hiện -3", ton(sp2, MAC_DINH) == ton_hien - 3 == -3)
kn = mo_ket_noi()
d_kho = next(d for d in doc_chi_tiet_kho(kn, MAC_DINH)["cac_san_pham"] if d["san_pham_id"] == sp2.id)
kn.close()
kiem_tra("form kho cũng hiện tồn -3", d_kho["so_luong_ton"] == -3)

print("\nTất cả kiểm thử trừ tồn kho khi bán đã đạt.")

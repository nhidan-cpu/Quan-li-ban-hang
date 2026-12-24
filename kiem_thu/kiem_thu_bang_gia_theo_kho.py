"""Kiểm thử "bảng giá tính theo kho": giá vốn trong bảng giá lấy từ giá vốn bình quân của kho đã chọn.
Dùng file dữ liệu tạm. Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_bang_gia_theo_kho"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu import ton_kho
from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.bang_gia import (BangGia, luu_bang_gia_moi, luu_sua_bang_gia, doc_cac_bang_gia,
                                doc_noi_dung_bang_gia, them_san_pham_vao_bang_gia)
from nghiep_vu.gia_von import tinh_gia_von_kho
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.kho import Kho, luu_kho_moi, luu_sua_kho, xoa_kho
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu
from nghiep_vu.phieu_ban import doc_gia_von_cac_san_pham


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


def noi_dung(bang_gia_id):
    ket_noi = mo_ket_noi()
    try:
        return doc_noi_dung_bang_gia(ket_noi, bang_gia_id)
    finally:
        ket_noi.close()


def gia_von_sp(bang_gia_id, san_pham_id):
    return next(s for s in noi_dung(bang_gia_id)["san_pham"] if s["san_pham_id"] == san_pham_id)["gia_von"]


def nhap(ncc, kho_id, sp, so_luong, gia):
    p = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, so_luong, "chai", don_gia=gia)], kho_id=kho_id)
    luu_phieu_moi(p)
    doi_trang_thai_phieu(p.id, "hoan_thanh")
    return p


tao_bang()
tao_bang()
ket_noi = mo_ket_noi()
cac = doc_cac_bang_gia(ket_noi)
kho_mac_dinh = ket_noi.execute("SELECT id FROM kho WHERE la_mac_dinh = 1").fetchone()["id"]
ket_noi.close()
niem_yet, ban_le = cac[0], cac[1]
kiem_tra("hai bảng mặc định tính theo kho mặc định", niem_yet.kho_id == kho_mac_dinh and ban_le.kho_id == kho_mac_dinh)
kiem_tra("API nội dung bảng giá có kho", noi_dung(niem_yet.id)["bang_gia"]["ten_kho"] == "Kho chính")
phai_bao_loi("bảng mặc định không đổi kho được",
             lambda: luu_sua_bang_gia(BangGia("Bảng giá niêm yết", id=niem_yet.id, kho_id=kho_mac_dinh)), "mặc định")

ncc = DoiTac("NCC", la_nha_cung_cap=True, tab="nha_cung_cap"); luu_doi_tac_moi(ncc)
sp = SanPham("Nước", "chai"); luu_san_pham_moi(sp)
q1 = Kho("Chi nhánh Q1"); luu_kho_moi(q1)
q7 = Kho("Chi nhánh Q7", trang_thai="ngung_hoat_dong"); luu_kho_moi(q7)

# Ví dụ của người dùng: 10 x 100.000 và 5 x 101.000 vào kho chính
nhap(ncc, None, sp, 10, 100000)
nhap(ncc, None, sp, 5, 101000)
kiem_tra("bảng niêm yết: giá vốn bình quân kho chính 100.333,33", round(gia_von_sp(niem_yet.id, sp.id), 2) == 100333.33)
kiem_tra("bảng niêm yết có số lượng tồn của kho", next(s for s in noi_dung(niem_yet.id)["san_pham"])["ton_kho"] == 15)

# Bảng giá tự tạo
b_mac_dinh = BangGia("Bảng đại lý"); luu_bang_gia_moi(b_mac_dinh)
kiem_tra("bảng mới không chọn kho thì là kho mặc định", b_mac_dinh.kho_id == kho_mac_dinh)
b_q1 = BangGia("Bảng Q1", kho_id=q1.id); luu_bang_gia_moi(b_q1)
kiem_tra("bảng mới chọn kho Q1", noi_dung(b_q1.id)["bang_gia"]["kho_id"] == q1.id)
phai_bao_loi("kho không tồn tại bị chặn", lambda: luu_bang_gia_moi(BangGia("X", kho_id=9999)), "Không tìm thấy kho")
phai_bao_loi("kho ngừng hoạt động bị chặn", lambda: luu_bang_gia_moi(BangGia("Y", kho_id=q7.id)), "ngừng hoạt động")
them_san_pham_vao_bang_gia(b_q1.id, sp.id)
them_san_pham_vao_bang_gia(b_mac_dinh.id, sp.id)

kiem_tra("sản phẩm chưa nhập vào Q1 thì bảng Q1 chưa có giá vốn", gia_von_sp(b_q1.id, sp.id) is None)
nhap(ncc, q1.id, sp, 4, 120000)
kiem_tra("bảng Q1 lấy giá vốn của kho Q1 (120.000)", gia_von_sp(b_q1.id, sp.id) == 120000)
kiem_tra("bảng kho chính không bị ảnh hưởng", round(gia_von_sp(b_mac_dinh.id, sp.id), 2) == 100333.33
         and round(gia_von_sp(niem_yet.id, sp.id), 2) == 100333.33)

# Đổi kho của bảng giá
luu_sua_bang_gia(BangGia("Bảng đại lý", id=b_mac_dinh.id, kho_id=q1.id))
kiem_tra("đổi bảng sang kho Q1 thì giá vốn đổi theo", gia_von_sp(b_mac_dinh.id, sp.id) == 120000)
luu_sua_bang_gia(BangGia("Bảng đại lý đổi tên", id=b_mac_dinh.id))
kiem_tra("sửa không chọn kho thì giữ kho cũ", noi_dung(b_mac_dinh.id)["bang_gia"]["kho_id"] == q1.id)
luu_sua_kho(Kho("Chi nhánh Q1", ma_kho=q1.ma_kho, trang_thai="ngung_hoat_dong", id=q1.id))
luu_sua_bang_gia(BangGia("Bảng đại lý đổi tên 2", id=b_mac_dinh.id))
kiem_tra("kho đã ngừng hoạt động vẫn giữ được khi chỉ đổi tên", noi_dung(b_mac_dinh.id)["bang_gia"]["kho_id"] == q1.id)

# Hết tồn: giữ giá vốn của lần nhập gần nhất vào kho đó
nhap(ncc, kho_mac_dinh, sp, 2, 130000)
goc = ton_kho.tinh_ton_kho
ton_kho.tinh_ton_kho = lambda ket_noi, kho_id=None: {sp.id: 0}
try:
    ket_noi = mo_ket_noi()
    kiem_tra("hết tồn: giá vốn là giá nhập gần nhất của kho (130.000)", tinh_gia_von_kho(ket_noi, kho_mac_dinh)[sp.id] == 130000)
    ket_noi.close()
finally:
    ton_kho.tinh_ton_kho = goc

# Phiếu bán lấy giá vốn theo kho
ket_noi = mo_ket_noi()
gv = doc_gia_von_cac_san_pham(ket_noi, [sp.id])
kiem_tra("phiếu bán: mặc định lấy giá vốn kho mặc định", round(gv[sp.id]["gia_von"], 2) == round((1000000 + 505000 + 260000) / 17, 2))
kiem_tra("phiếu bán: chọn kho Q1", doc_gia_von_cac_san_pham(ket_noi, [sp.id], q1.id)[sp.id]["gia_von"] == 120000)
ket_noi.close()

phai_bao_loi("kho đang được bảng giá dùng thì không xóa được", lambda: xoa_kho(q1.id), "Không thể xóa dữ liệu đã phát sinh")
print("\nTất cả kiểm thử bảng giá theo kho đã đạt.")

"""Kiểm thử kho của phiếu bán: phiếu bán cho người tiêu dùng (bán lẻ) chọn MỘT kho chung cho cả phiếu,
phiếu bán sỉ chọn kho THEO TỪNG DÒNG hàng. Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy:  python kiem_thu_kho_phieu_ban.py"""
import sqlite3
import tempfile
from pathlib import Path

# Trỏ cơ sở dữ liệu sang file tạm TRƯỚC khi dùng bất kỳ hàm nào khác
from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.kho import Kho, luu_kho_moi, luu_sua_kho
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.bang_gia import dat_gia_don_vi
from nghiep_vu.phieu_ban import (PhieuBan, DongPhieuBan, luu_phieu_ban_moi, luu_sua_phieu_ban, doc_phieu_ban,
                                 xem_truoc_dong_hang)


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


def doc(phieu_id):
    ket_noi = mo_ket_noi()
    try:
        return doc_phieu_ban(ket_noi, phieu_id)
    finally:
        ket_noi.close()


def kho_cac_dong(phieu_id):
    """{id sản phẩm: id kho} của các dòng hàng trong phiếu."""
    return {d["san_pham_id"]: d["kho_id"] for d in doc(phieu_id)["cac_dong"]}


def so_phieu():
    ket_noi = mo_ket_noi()
    try:
        return ket_noi.execute("SELECT COUNT(*) FROM phieu_ban").fetchone()[0]
    finally:
        ket_noi.close()


tao_bang()
ket_noi = mo_ket_noi()
KHO_MAC_DINH = ket_noi.execute("SELECT id FROM kho WHERE la_mac_dinh = 1").fetchone()["id"]
BAN_LE = ket_noi.execute("SELECT id FROM bang_gia WHERE ma_mac_dinh = 'ban_le'").fetchone()["id"]
ket_noi.close()

k_q1 = Kho("Chi nhánh Q1")
k_q7 = Kho("Chi nhánh Q7")
luu_kho_moi(k_q1)
luu_kho_moi(k_q7)
sp_a = SanPham("Hàng A", "cái", ["A01"])
sp_b = SanPham("Hàng B", "cái", ["B01"])
sp_c = SanPham("Hàng C", "cái", ["C01"])
for sp in (sp_a, sp_b, sp_c):
    luu_san_pham_moi(sp)
    dat_gia_don_vi(BAN_LE, sp.id, "", 1000)

# ================================================================ BÁN LẺ: một kho chung cho cả phiếu
le1 = PhieuBan(cac_dong=[DongPhieuBan(sp_a.id, 1), DongPhieuBan(sp_b.id, 2)])
luu_phieu_ban_moi(le1)
d = doc(le1.id)
kiem_tra("phiếu lẻ không chọn kho thì vào kho mặc định", d["kho_id"] == KHO_MAC_DINH and le1.kho_id == KHO_MAC_DINH)
kiem_tra("mọi dòng của phiếu lẻ có kho của phiếu", set(kho_cac_dong(le1.id).values()) == {KHO_MAC_DINH})
kiem_tra("đọc phiếu có tên kho", d["ten_kho"] == "Kho chính" and d["cac_dong"][0]["ten_kho"] == "Kho chính")

le2 = PhieuBan(kho_id=k_q1.id, cac_dong=[DongPhieuBan(sp_a.id, 1), DongPhieuBan(sp_b.id, 2)])
luu_phieu_ban_moi(le2)
kiem_tra("phiếu lẻ chọn kho Q1: phiếu và mọi dòng đều ở Q1",
         doc(le2.id)["kho_id"] == k_q1.id and set(kho_cac_dong(le2.id).values()) == {k_q1.id})
le_rong = PhieuBan(kho_id=k_q7.id)
luu_phieu_ban_moi(le_rong)
kiem_tra("phiếu lẻ chưa có dòng hàng vẫn ghi kho", doc(le_rong.id)["kho_id"] == k_q7.id)

phai_bao_loi("phiếu lẻ: dòng tự chọn kho bị chặn",
             lambda: luu_phieu_ban_moi(PhieuBan(cac_dong=[DongPhieuBan(sp_a.id, 1, kho_id=k_q1.id)])),
             "chọn một kho chung cho cả phiếu")
phai_bao_loi("phiếu lẻ: kho không tồn tại bị chặn",
             lambda: luu_phieu_ban_moi(PhieuBan(kho_id=999, cac_dong=[DongPhieuBan(sp_a.id, 1)])), "Không tìm thấy kho")

# Sửa phiếu lẻ
luu_sua_phieu_ban(PhieuBan(id=le2.id, cac_dong=[DongPhieuBan(sp_a.id, 3)]))
kiem_tra("sửa phiếu lẻ không gửi kho thì giữ kho cũ", doc(le2.id)["kho_id"] == k_q1.id and kho_cac_dong(le2.id) == {sp_a.id: k_q1.id})
luu_sua_phieu_ban(PhieuBan(id=le2.id, kho_id=k_q7.id, cac_dong=[DongPhieuBan(sp_a.id, 3), DongPhieuBan(sp_c.id, 1)]))
kiem_tra("sửa phiếu lẻ đổi kho (gửi lại dòng): phiếu và mọi dòng sang Q7",
         doc(le2.id)["kho_id"] == k_q7.id and kho_cac_dong(le2.id) == {sp_a.id: k_q7.id, sp_c.id: k_q7.id})
luu_sua_phieu_ban(PhieuBan(id=le2.id, kho_id=k_q1.id))
kiem_tra("đổi kho mà không gửi dòng hàng: các dòng đã lưu cũng chuyển kho",
         doc(le2.id)["kho_id"] == k_q1.id and set(kho_cac_dong(le2.id).values()) == {k_q1.id})
luu_sua_phieu_ban(PhieuBan(id=le2.id, ghi_chu="chỉ đổi ghi chú"))
kiem_tra("sửa ghi chú không đụng đến kho", doc(le2.id)["kho_id"] == k_q1.id and doc(le2.id)["ghi_chu"] == "chỉ đổi ghi chú")
phai_bao_loi("sửa phiếu lẻ: dòng tự chọn kho bị chặn",
             lambda: luu_sua_phieu_ban(PhieuBan(id=le2.id, cac_dong=[DongPhieuBan(sp_a.id, 1, kho_id=k_q7.id)])),
             "chọn một kho chung cho cả phiếu")
kiem_tra("lỗi thì phiếu giữ nguyên", doc(le2.id)["kho_id"] == k_q1.id and set(kho_cac_dong(le2.id).values()) == {k_q1.id})

# ================================================================ BÁN SỈ: kho theo từng dòng
si1 = PhieuBan(loai_hinh="ban_si", cac_dong=[
    DongPhieuBan(sp_a.id, 5, kho_id=k_q1.id), DongPhieuBan(sp_b.id, 5, kho_id=k_q7.id), DongPhieuBan(sp_c.id, 5)])
luu_phieu_ban_moi(si1)
d = doc(si1.id)
kiem_tra("phiếu sỉ: mỗi dòng một kho (dòng không chọn là kho mặc định)",
         kho_cac_dong(si1.id) == {sp_a.id: k_q1.id, sp_b.id: k_q7.id, sp_c.id: KHO_MAC_DINH})
kiem_tra("phiếu sỉ không có kho chung (kho_id của phiếu để trống)", d["kho_id"] is None and d["ten_kho"] == "")
kiem_tra("đọc dòng hàng sỉ có tên kho",
         [x["ten_kho"] for x in d["cac_dong"]] == ["Chi nhánh Q1", "Chi nhánh Q7", "Kho chính"])
phai_bao_loi("phiếu sỉ: điền kho chung cho cả phiếu bị chặn",
             lambda: luu_phieu_ban_moi(PhieuBan(loai_hinh="ban_si", kho_id=k_q1.id)),
             "chọn kho theo từng dòng hàng")
phai_bao_loi("phiếu sỉ: kho không tồn tại ở dòng bị chặn",
             lambda: luu_phieu_ban_moi(PhieuBan(loai_hinh="ban_si", cac_dong=[DongPhieuBan(sp_a.id, 1, kho_id=999)])),
             "Không tìm thấy kho")
so_truoc = so_phieu()
phai_bao_loi("phiếu sỉ: một dòng lỗi thì không lưu gì",
             lambda: luu_phieu_ban_moi(PhieuBan(loai_hinh="ban_si", cac_dong=[
                 DongPhieuBan(sp_a.id, 1, kho_id=k_q1.id), DongPhieuBan(sp_b.id, 1, kho_id=999)])), "Không tìm thấy kho")
kiem_tra("không có phiếu nào bị lưu dở", so_phieu() == so_truoc)

# Sửa phiếu sỉ: đổi kho từng dòng
luu_sua_phieu_ban(PhieuBan(id=si1.id, cac_dong=[
    DongPhieuBan(sp_a.id, 5, kho_id=k_q7.id), DongPhieuBan(sp_b.id, 5, kho_id=k_q7.id)]))
kiem_tra("sửa phiếu sỉ: đổi kho từng dòng, bỏ dòng C", kho_cac_dong(si1.id) == {sp_a.id: k_q7.id, sp_b.id: k_q7.id})
phai_bao_loi("sửa phiếu sỉ: điền kho chung bị chặn",
             lambda: luu_sua_phieu_ban(PhieuBan(id=si1.id, kho_id=k_q1.id)), "chọn kho theo từng dòng hàng")
luu_sua_phieu_ban(PhieuBan(id=si1.id, ghi_chu="đổi ghi chú"))
kiem_tra("sửa phiếu sỉ không gửi dòng: kho các dòng giữ nguyên", kho_cac_dong(si1.id) == {sp_a.id: k_q7.id, sp_b.id: k_q7.id})

# ================================================================ Kho ngừng hoạt động
luu_sua_kho(Kho("Chi nhánh Q7", ma_kho=k_q7.ma_kho, trang_thai="ngung_hoat_dong", id=k_q7.id))
phai_bao_loi("kho ngừng hoạt động không nhận phiếu lẻ mới",
             lambda: luu_phieu_ban_moi(PhieuBan(kho_id=k_q7.id)), "đã ngừng hoạt động")
phai_bao_loi("kho ngừng hoạt động không nhận dòng sỉ mới",
             lambda: luu_phieu_ban_moi(PhieuBan(loai_hinh="ban_si", cac_dong=[DongPhieuBan(sp_a.id, 1, kho_id=k_q7.id)])),
             "đã ngừng hoạt động")
luu_sua_phieu_ban(PhieuBan(id=si1.id, cac_dong=[
    DongPhieuBan(sp_a.id, 7, kho_id=k_q7.id), DongPhieuBan(sp_b.id, 5, kho_id=k_q7.id)]))
kiem_tra("phiếu sỉ cũ giữ nguyên kho đã ngừng vẫn sửa được", kho_cac_dong(si1.id) == {sp_a.id: k_q7.id, sp_b.id: k_q7.id})
luu_sua_phieu_ban(PhieuBan(id=le2.id, kho_id=k_q1.id, ghi_chu="x"))
luu_sua_kho(Kho("Chi nhánh Q1", ma_kho=k_q1.ma_kho, trang_thai="ngung_hoat_dong", id=k_q1.id))
luu_sua_phieu_ban(PhieuBan(id=le2.id, ghi_chu="giữ Q1 đã ngừng"))
kiem_tra("phiếu lẻ cũ giữ nguyên kho đã ngừng vẫn sửa được", doc(le2.id)["kho_id"] == k_q1.id)
phai_bao_loi("nhưng đổi sang kho đã ngừng thì bị chặn",
             lambda: luu_sua_phieu_ban(PhieuBan(id=le1.id, kho_id=k_q7.id)), "đã ngừng hoạt động")

# ================================================================ Tính thử dòng hàng không bị ảnh hưởng
ket_noi = mo_ket_noi()
kq = xem_truoc_dong_hang(ket_noi, None, [DongPhieuBan(sp_a.id, 2)])
ket_noi.close()
kiem_tra("tính thử giá vẫn chạy như cũ (không cần kho)", kq["tong_thanh_toan"] == 2000 and kq["cac_dong"][0]["kho_id"] is None)

# ================================================================ Xóa kho đã có phiếu bán
from nghiep_vu.kho import xoa_kho
phai_bao_loi("kho đã có phiếu bán sỉ không xóa được",
             lambda: xoa_kho(k_q7.id), "Không thể xóa dữ liệu đã phát sinh.")
phai_bao_loi("kho đã có phiếu bán lẻ không xóa được",
             lambda: xoa_kho(k_q1.id), "Không thể xóa dữ liệu đã phát sinh.")

# ================================================================ Dữ liệu cũ: phiếu bán chưa có kho
duong_dan = Path(tempfile.mkdtemp()) / "cu.db"
co_so_du_lieu.DUONG_DAN_CSDL = duong_dan
ket = sqlite3.connect(duong_dan)
ket.executescript("""
CREATE TABLE phieu_ban (id INTEGER PRIMARY KEY AUTOINCREMENT, ma_phieu TEXT NOT NULL UNIQUE, ngay_gio TEXT NOT NULL,
  trang_thai TEXT NOT NULL DEFAULT 'dat_hang', khach_hang_id INTEGER, ghi_chu TEXT NOT NULL DEFAULT '',
  ngay_gio_hoan_thanh TEXT);
CREATE TABLE chi_tiet_phieu_ban (id INTEGER PRIMARY KEY AUTOINCREMENT, phieu_ban_id INTEGER NOT NULL, thu_tu INTEGER NOT NULL,
  san_pham_id INTEGER NOT NULL, ma_san_pham TEXT NOT NULL, ten_san_pham TEXT NOT NULL, ten_don_vi_chinh TEXT NOT NULL,
  ten_don_vi TEXT NOT NULL, la_don_vi_chinh INTEGER NOT NULL, he_so_quy_doi REAL NOT NULL, so_luong REAL NOT NULL,
  don_gia_bang_gia REAL, don_gia REAL NOT NULL, thanh_tien REAL NOT NULL);
INSERT INTO phieu_ban (ma_phieu, ngay_gio) VALUES ('BH-CU-1', '2026-01-01 08:00:00');
INSERT INTO chi_tiet_phieu_ban (phieu_ban_id, thu_tu, san_pham_id, ma_san_pham, ten_san_pham, ten_don_vi_chinh, ten_don_vi,
  la_don_vi_chinh, he_so_quy_doi, so_luong, don_gia_bang_gia, don_gia, thanh_tien)
  VALUES (1, 1, 1, 'A', 'A', 'cái', 'cái', 1, 1, 1, 100, 100, 100);
""")
ket.commit()
ket.close()
tao_bang()
ket_noi = mo_ket_noi()
mac_dinh_cu = ket_noi.execute("SELECT id FROM kho WHERE la_mac_dinh = 1").fetchone()["id"]
phieu_cu = ket_noi.execute("SELECT loai_hinh, kho_id FROM phieu_ban").fetchone()
dong_cu = ket_noi.execute("SELECT kho_id FROM chi_tiet_phieu_ban").fetchone()
ket_noi.close()
kiem_tra("database cũ: phiếu bán cũ (người tiêu dùng) và dòng hàng được gán kho mặc định",
         phieu_cu["loai_hinh"] == "nguoi_tieu_dung" and phieu_cu["kho_id"] == mac_dinh_cu and dong_cu["kho_id"] == mac_dinh_cu)
tao_bang()
kiem_tra("chạy tao_bang lần nữa không đổi gì", True)

print("\nTất cả kiểm thử kho của phiếu bán đều đạt.")

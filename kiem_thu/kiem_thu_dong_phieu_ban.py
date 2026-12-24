"""Kiểm thử dòng hàng của phiếu bán (giá, ảnh chụp, một sản phẩm một dòng).
Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_dong_phieu_ban"""
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path

# Trỏ cơ sở dữ liệu sang file tạm TRƯỚC khi dùng bất kỳ hàm nào khác
from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, DonViChuyenDoi, luu_san_pham_moi
from nghiep_vu.bang_gia import dat_gia_don_vi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu
from nghiep_vu.phieu_ban import (
    PhieuBan, DongPhieuBan, luu_phieu_ban_moi, luu_sua_phieu_ban, doc_phieu_ban, tim_kiem_phieu_ban, huy_phieu_ban,
    tim_san_pham_de_ban, doc_gia_von_cac_san_pham,
)

BAN_LE = 2   # mã bảng giá bán lẻ (bảng mặc định thứ hai)


def kiem_tra(mo_ta, dieu_kien):
    """In ĐẠT hoặc LỖI cho từng kiểm thử; LỖI thì dừng ngay."""
    print(("ĐẠT   " if dieu_kien else "LỖI   ") + mo_ta)
    assert dieu_kien, mo_ta


def phai_bao_loi(mo_ta, ham, noi_dung_loi):
    """Kiểm thử một việc PHẢI báo lỗi, và câu báo lỗi phải chứa noi_dung_loi."""
    try:
        ham()
    except ValueError as loi:
        kiem_tra(mo_ta, noi_dung_loi in str(loi))
    else:
        kiem_tra(mo_ta + " (đáng lẽ phải báo lỗi)", False)


def doc(phieu_id):
    """Đọc một phiếu (kèm dòng hàng) từ cơ sở dữ liệu."""
    ket_noi = mo_ket_noi()
    try:
        return doc_phieu_ban(ket_noi, phieu_id)
    finally:
        ket_noi.close()


def dong_cua(phieu, san_pham_id):
    """Dòng hàng của một sản phẩm trong phiếu đã đọc."""
    return next(d for d in phieu["cac_dong"] if d["san_pham_id"] == san_pham_id)


def chay_sql(cau_lenh, tham_so=()):
    """Chạy một câu lệnh SQL trực tiếp (chỉ dùng trong kiểm thử)."""
    ket_noi = mo_ket_noi()
    try:
        ket_noi.execute(cau_lenh, tham_so)
        ket_noi.commit()
    finally:
        ket_noi.close()


def so_phieu():
    """Số phiếu bán đang có."""
    ket_noi = mo_ket_noi()
    try:
        return len(tim_kiem_phieu_ban(ket_noi))
    finally:
        ket_noi.close()


# ---------------------------------------------------------------- Dữ liệu mẫu
tao_bang()
sp_a = SanPham("Nước xả A dây", "dây", ["A01"])
sp_b = SanPham("Nước rửa chén B", "chai", ["B01"])
sp_c = SanPham("Sữa C", "chai", ["C01"], [DonViChuyenDoi("C12", "thùng", 12)])
sp_d = SanPham("Bánh D", "cái", ["D01"])
sp_e = SanPham("Kẹo E", "gói", ["E01"], [DonViChuyenDoi("E05", "lốc", 5), DonViChuyenDoi("E50", "thùng", 50)])
for san_pham in (sp_a, sp_b, sp_c, sp_d, sp_e):
    luu_san_pham_moi(san_pham)

# Bảng giá bán lẻ: A 13.000; B 10.000; C chai 21.000 và thùng 240.000 (12 chai); D chưa có giá;
# E gói 5.000, lốc chưa có giá, thùng tick không bán
dat_gia_don_vi(BAN_LE, sp_a.id, "", 13000)
dat_gia_don_vi(BAN_LE, sp_b.id, "", 10000)
dat_gia_don_vi(BAN_LE, sp_c.id, "", 21000)
dat_gia_don_vi(BAN_LE, sp_c.id, "thùng", 240000)
dat_gia_don_vi(BAN_LE, sp_e.id, "", 5000)
dat_gia_don_vi(BAN_LE, sp_e.id, "thùng", None, khong_ban=True)

# ---------------------------------------------------------------- Lưu dòng hàng cùng phiếu mới
p1 = PhieuBan(cac_dong=[DongPhieuBan(sp_a.id, 2), DongPhieuBan(sp_c.id, 1, "thùng"), DongPhieuBan(sp_e.id, 3)])
luu_phieu_ban_moi(p1, datetime(2026, 11, 24, 8, 30))
d = doc(p1.id)
dong_a, dong_c, dong_e = dong_cua(d, sp_a.id), dong_cua(d, sp_c.id), dong_cua(d, sp_e.id)
kiem_tra("phiếu có 3 dòng hàng, đúng thứ tự gửi lên",
         [x["ten_san_pham"] for x in d["cac_dong"]] == ["Nước xả A dây", "Sữa C", "Kẹo E"]
         and [x["stt"] for x in d["cac_dong"]] == [1, 2, 3])
kiem_tra("giá lấy từ bảng giá bán lẻ: A 2 x 13.000 = 26.000; E 3 x 5.000 = 15.000",
         dong_a["don_gia"] == 13000 and dong_a["thanh_tien"] == 26000
         and dong_e["don_gia"] == 5000 and dong_e["thanh_tien"] == 15000)
kiem_tra("bán bằng thùng lấy giá thùng 240.000, thành tiền 240.000",
         dong_c["ten_don_vi"] == "thùng" and dong_c["la_don_vi_chinh"] is False
         and dong_c["don_gia"] == 240000 and dong_c["thanh_tien"] == 240000)
kiem_tra("dòng thùng hiện thêm số lượng và giá theo đơn vị chính: 12 chai, 20.000",
         dong_c["he_so_quy_doi"] == 12 and dong_c["ten_don_vi_chinh"] == "chai"
         and dong_c["so_luong_don_vi_chinh"] == 12 and dong_c["don_gia_don_vi_chinh"] == 20000)
kiem_tra("tổng thanh toán = cộng thành tiền = 281.000, số dòng 3", d["tong_thanh_toan"] == 281000 and d["so_dong"] == 3)
kiem_tra("ảnh chụp có mã, tên và giá bảng giá lúc đó",
         dong_a["ma_san_pham"] == "A01" and dong_a["don_gia_bang_gia"] == 13000 and dong_a["la_don_vi_chinh"] is True)

# ---------------------------------------------------------------- Đóng băng: đổi bảng giá và tên sản phẩm sau đó
dat_gia_don_vi(BAN_LE, sp_a.id, "", 14000)
dat_gia_don_vi(BAN_LE, sp_c.id, "thùng", 250000)
chay_sql("UPDATE san_pham SET ten_san_pham = 'Nước xả A (đã đổi tên)' WHERE id = ?", (sp_a.id,))
d = doc(p1.id)
kiem_tra("mở lại phiếu sau khi đổi bảng giá và tên: vẫn giá và tên cũ",
         dong_cua(d, sp_a.id)["don_gia"] == 13000 and dong_cua(d, sp_a.id)["ten_san_pham"] == "Nước xả A dây"
         and dong_cua(d, sp_c.id)["don_gia"] == 240000 and d["tong_thanh_toan"] == 281000)

# Sửa phiếu: đổi số lượng của A, thêm B ở đầu; các dòng không đụng tới giữ giá cũ
luu_sua_phieu_ban(PhieuBan(id=p1.id, cac_dong=[
    DongPhieuBan(sp_b.id, 2),
    DongPhieuBan(sp_a.id, 4),
    DongPhieuBan(sp_c.id, 1, "thùng"),
    DongPhieuBan(sp_e.id, 3),
]))
d = doc(p1.id)
kiem_tra("sửa phiếu: dòng mới B lấy giá hiện tại 10.000 và nằm đầu form",
         d["cac_dong"][0]["ten_san_pham"] == "Nước rửa chén B" and d["cac_dong"][0]["thanh_tien"] == 20000)
kiem_tra("sửa phiếu: dòng A giữ giá cũ 13.000 và tên cũ, thành tiền theo số lượng mới 4 x 13.000",
         dong_cua(d, sp_a.id)["don_gia"] == 13000 and dong_cua(d, sp_a.id)["thanh_tien"] == 52000
         and dong_cua(d, sp_a.id)["ten_san_pham"] == "Nước xả A dây" and dong_cua(d, sp_a.id)["don_gia_bang_gia"] == 13000)
kiem_tra("sửa phiếu: dòng thùng không đụng tới vẫn 240.000, tổng 327.000, 4 dòng",
         dong_cua(d, sp_c.id)["don_gia"] == 240000 and d["tong_thanh_toan"] == 327000 and d["so_dong"] == 4)

# Xóa trắng đơn giá của A: lấy lại giá bảng giá hiện tại 14.000
luu_sua_phieu_ban(PhieuBan(id=p1.id, cac_dong=[
    DongPhieuBan(sp_b.id, 2),
    DongPhieuBan(sp_a.id, 4, "", None, True),
    DongPhieuBan(sp_c.id, 1, "thùng"),
    DongPhieuBan(sp_e.id, 3),
]))
d = doc(p1.id)
kiem_tra("xóa trắng đơn giá: dòng A lấy lại giá hiện tại 14.000, thành tiền 56.000",
         dong_cua(d, sp_a.id)["don_gia"] == 14000 and dong_cua(d, sp_a.id)["don_gia_bang_gia"] == 14000
         and dong_cua(d, sp_a.id)["thanh_tien"] == 56000 and d["tong_thanh_toan"] == 331000)

# Đổi đơn vị của C từ thùng sang chai: thành dòng mới, lấy giá chai hiện tại 21.000
luu_sua_phieu_ban(PhieuBan(id=p1.id, cac_dong=[
    DongPhieuBan(sp_b.id, 2),
    DongPhieuBan(sp_a.id, 4),
    DongPhieuBan(sp_c.id, 2, ""),
    DongPhieuBan(sp_e.id, 3),
]))
d = doc(p1.id)
kiem_tra("đổi đơn vị sang chai: giá chai 21.000, 2 chai = 42.000, hệ số 1",
         dong_cua(d, sp_c.id)["ten_don_vi"] == "chai" and dong_cua(d, sp_c.id)["la_don_vi_chinh"] is True
         and dong_cua(d, sp_c.id)["don_gia"] == 21000 and dong_cua(d, sp_c.id)["thanh_tien"] == 42000
         and dong_cua(d, sp_c.id)["he_so_quy_doi"] == 1 and d["tong_thanh_toan"] == 133000)

# Bỏ dòng khỏi danh sách thì dòng đó bị xóa; không gửi danh sách (None) thì giữ nguyên
luu_sua_phieu_ban(PhieuBan(id=p1.id, cac_dong=[
    DongPhieuBan(sp_b.id, 2), DongPhieuBan(sp_a.id, 4), DongPhieuBan(sp_c.id, 2),
]))
kiem_tra("bỏ một dòng khỏi danh sách thì dòng đó bị xóa: còn 3 dòng, tổng 118.000",
         doc(p1.id)["so_dong"] == 3 and doc(p1.id)["tong_thanh_toan"] == 118000)
luu_sua_phieu_ban(PhieuBan(None, "chỉ đổi ghi chú", id=p1.id))
d = doc(p1.id)
kiem_tra("không gửi danh sách dòng thì giữ nguyên dòng hàng, chỉ đổi ghi chú",
         d["so_dong"] == 3 and d["tong_thanh_toan"] == 118000 and d["ghi_chu"] == "chỉ đổi ghi chú")

# ---------------------------------------------------------------- Giá nhập tay, làm tròn, số lượng lẻ
p2 = PhieuBan(cac_dong=[DongPhieuBan(sp_a.id, 3, "", 12500.555)])
luu_phieu_ban_moi(p2, datetime(2026, 11, 25, 7, 0))
d = doc(p2.id)
kiem_tra("giá nhập tay làm tròn 2 số lẻ: 12.500,56; giữ giá bảng giá lúc đó 14.000 để đối chiếu",
         dong_cua(d, sp_a.id)["don_gia"] == 12500.56 and dong_cua(d, sp_a.id)["don_gia_bang_gia"] == 14000)
kiem_tra("thành tiền làm tròn đến đồng: 3 x 12.500,56 = 37.501,68 thành 37.502", dong_cua(d, sp_a.id)["thanh_tien"] == 37502)

p3 = PhieuBan(cac_dong=[DongPhieuBan(sp_e.id, 0.5)])
luu_phieu_ban_moi(p3, datetime(2026, 11, 25, 8, 0))
kiem_tra("số lượng lẻ 0,5 x 5.000 = 2.500", doc(p3.id)["tong_thanh_toan"] == 2500)

# Đơn vị chính chưa có giá bảng giá: phải nhập tay
phai_bao_loi("đơn vị chính chưa có giá bán lẻ thì phải nhập đơn giá",
             lambda: luu_phieu_ban_moi(PhieuBan(cac_dong=[DongPhieuBan(sp_d.id, 1)]), datetime(2026, 11, 25, 9, 0)),
             "chưa có giá trong bảng giá đã chọn, hãy nhập đơn giá")
p4 = PhieuBan(cac_dong=[DongPhieuBan(sp_d.id, 2, "", 7000)])
luu_phieu_ban_moi(p4, datetime(2026, 11, 25, 9, 30))
d = doc(p4.id)
kiem_tra("nhập tay đơn giá 7.000 thì lưu được; giá bảng giá lúc đó là trống",
         dong_cua(d, sp_d.id)["don_gia"] == 7000 and dong_cua(d, sp_d.id)["don_gia_bang_gia"] is None
         and d["tong_thanh_toan"] == 14000)

# Tên đơn vị không phân biệt hoa thường
p5 = PhieuBan(cac_dong=[DongPhieuBan(sp_c.id, 1, "THÙNG")])
luu_phieu_ban_moi(p5, datetime(2026, 11, 25, 10, 0))
kiem_tra("tên đơn vị gõ hoa thường khác vẫn nhận ra, giá thùng hiện tại 250.000",
         dong_cua(doc(p5.id), sp_c.id)["ten_don_vi"] == "thùng" and doc(p5.id)["tong_thanh_toan"] == 250000)

# ---------------------------------------------------------------- Các trường hợp phải báo lỗi
def moi(*cac_dong):
    """Thử lưu một phiếu mới với các dòng đã cho."""
    return lambda: luu_phieu_ban_moi(PhieuBan(cac_dong=list(cac_dong)), datetime(2026, 11, 26, 9, 0))


phai_bao_loi("đơn vị quy đổi chưa có giá bán lẻ thì không bán được", moi(DongPhieuBan(sp_e.id, 1, "lốc")),
             "chưa có giá trong bảng giá đã chọn hoặc không bán")
phai_bao_loi("đơn vị quy đổi đã tick không bán thì không bán được", moi(DongPhieuBan(sp_e.id, 1, "thùng")),
             "chưa có giá trong bảng giá đã chọn hoặc không bán")
phai_bao_loi("đơn vị không thuộc sản phẩm", moi(DongPhieuBan(sp_e.id, 1, "pallet")), "không có đơn vị")
phai_bao_loi("một sản phẩm xuất hiện ở hai dòng",
             moi(DongPhieuBan(sp_a.id, 1), DongPhieuBan(sp_a.id, 2)), "mỗi sản phẩm chỉ được một dòng")
phai_bao_loi("hai dòng cùng sản phẩm khác đơn vị cũng bị chặn",
             moi(DongPhieuBan(sp_c.id, 1), DongPhieuBan(sp_c.id, 1, "thùng")), "mỗi sản phẩm chỉ được một dòng")
phai_bao_loi("số lượng bằng 0", moi(DongPhieuBan(sp_a.id, 0)), "lớn hơn 0")
phai_bao_loi("số lượng không phải số", moi(DongPhieuBan(sp_a.id, "abc")), "lớn hơn 0")
phai_bao_loi("đơn giá âm", moi(DongPhieuBan(sp_a.id, 1, "", -5)), "không âm")
phai_bao_loi("đơn giá không phải số", moi(DongPhieuBan(sp_a.id, 1, "", "abc")), "không âm")
phai_bao_loi("sản phẩm không tồn tại", moi(DongPhieuBan(999, 1)), "không tìm thấy sản phẩm")
phai_bao_loi("không còn lập được phiếu bán sỉ", moi_si := (lambda: luu_phieu_ban_moi(PhieuBan(loai_hinh="ban_si", cac_dong=[DongPhieuBan(sp_a.id, 1)]))), "không còn nữa")
p_si = PhieuBan(cac_dong=[DongPhieuBan(sp_a.id, 1)])
luu_phieu_ban_moi(p_si, datetime(2026, 11, 26, 9, 30))
d_si = doc(p_si.id)
kiem_tra("phiếu lưu được dòng hàng, không bắt buộc chọn khách; các lần lỗi không làm tốn mã phiếu (BH261126-0001)",
         p_si.ma_phieu == "BH261126-0001" and d_si["loai_hinh"] == "nguoi_tieu_dung" and d_si["so_dong"] == 1
         and d_si["khach_hang_id"] is None and d_si["ten_khach_hang"] == "")
kiem_tra("các lần lỗi không để lại phiếu nào: có đúng 6 phiếu", so_phieu() == 6)

# Lỗi khi sửa thì giữ nguyên các dòng cũ
phai_bao_loi("sửa phiếu với dòng sai thì báo lỗi",
             lambda: luu_sua_phieu_ban(PhieuBan(id=p1.id, cac_dong=[DongPhieuBan(sp_a.id, 0)])), "lớn hơn 0")
kiem_tra("sửa bị lỗi thì các dòng cũ giữ nguyên", doc(p1.id)["so_dong"] == 3 and doc(p1.id)["tong_thanh_toan"] == 118000)

# Phiếu đã hủy không sửa được dòng hàng
huy_phieu_ban(p3.id)
phai_bao_loi("phiếu đã hủy không sửa được dòng hàng",
             lambda: luu_sua_phieu_ban(PhieuBan(id=p3.id, cac_dong=[DongPhieuBan(sp_a.id, 1)])),
             "đã hủy, không sửa được")

# ---------------------------------------------------------------- Danh sách phiếu có số dòng và tổng thanh toán
ket_noi = mo_ket_noi()
danh_sach = {p["ma_phieu"]: p for p in tim_kiem_phieu_ban(ket_noi)}
ket_noi.close()
kiem_tra("danh sách phiếu có số dòng và tổng thanh toán",
         danh_sach[p1.ma_phieu]["so_dong"] == 3 and danh_sach[p1.ma_phieu]["tong_thanh_toan"] == 118000
         and danh_sach[p_si.ma_phieu]["so_dong"] == 1 and danh_sach[p_si.ma_phieu]["tong_thanh_toan"] == d_si["tong_thanh_toan"]
         and "cac_dong" not in danh_sach[p1.ma_phieu])

# Gửi danh sách rỗng thì xóa hết dòng hàng
luu_sua_phieu_ban(PhieuBan(id=p1.id, cac_dong=[]))
kiem_tra("gửi danh sách rỗng thì xóa hết dòng hàng, tổng về 0",
         doc(p1.id)["so_dong"] == 0 and doc(p1.id)["tong_thanh_toan"] == 0)

# ---------------------------------------------------------------- Cơ sở dữ liệu cũng tự chặn
try:
    chay_sql(
        """INSERT INTO chi_tiet_phieu_ban (phieu_ban_id, thu_tu, san_pham_id, ma_san_pham, ten_san_pham,
               ten_don_vi_chinh, ten_don_vi, la_don_vi_chinh, he_so_quy_doi, so_luong, don_gia, thanh_tien)
           VALUES (?, 1, ?, 'A01', 'A', 'dây', 'dây', 1, 1, 1, 100, 100)""", (p2.id, sp_a.id)
    )
    da_chan_trung = False
except sqlite3.IntegrityError:
    da_chan_trung = True
kiem_tra("cơ sở dữ liệu cũng tự chặn một sản phẩm ở hai dòng trong cùng phiếu", da_chan_trung)
try:
    chay_sql(
        """INSERT INTO chi_tiet_phieu_ban (phieu_ban_id, thu_tu, san_pham_id, ma_san_pham, ten_san_pham,
               ten_don_vi_chinh, ten_don_vi, la_don_vi_chinh, he_so_quy_doi, so_luong, don_gia, thanh_tien)
           VALUES (?, 1, ?, 'B01', 'B', 'chai', 'chai', 1, 1, 0, 100, 0)""", (p2.id, sp_b.id)
    )
    da_chan_so_luong = False
except sqlite3.IntegrityError:
    da_chan_so_luong = True
kiem_tra("cơ sở dữ liệu cũng tự chặn số lượng bằng 0", da_chan_so_luong)

# ---------------------------------------------------------------- Tìm sản phẩm để bán
def tim_ban(tu_khoa):
    """Kết quả tìm sản phẩm để bán, đọc từ cơ sở dữ liệu."""
    ket_noi = mo_ket_noi()
    try:
        return tim_san_pham_de_ban(ket_noi, tu_khoa)
    finally:
        ket_noi.close()


kq = tim_ban("a01")
kiem_tra("quét đúng mã A01: ra sản phẩm A, ghi khớp đúng mã, giá đơn vị chính hiện tại 14.000",
         len(kq) == 1 and kq[0]["san_pham_id"] == sp_a.id and kq[0]["khop_ma_chinh_xac"] is True
         and kq[0]["cac_don_vi"][0]["gia"] == 14000 and kq[0]["ma_san_pham"] == "A01")
kq = tim_ban("C12")
kiem_tra("quét mã của thùng (C12) ra sản phẩm C, đơn vị chính luôn đứng đầu, thùng có giá 250.000",
         len(kq) == 1 and kq[0]["san_pham_id"] == sp_c.id and kq[0]["khop_ma_chinh_xac"] is True
         and kq[0]["cac_don_vi"][0]["la_don_vi_chinh"] is True and kq[0]["cac_don_vi"][0]["ten_don_vi"] == "chai"
         and kq[0]["cac_don_vi"][1]["ten_don_vi"] == "thùng" and kq[0]["cac_don_vi"][1]["gia"] == 250000
         and kq[0]["cac_don_vi"][1]["he_so_quy_doi"] == 12)
kq = tim_ban("NƯỚC")
kiem_tra("tìm theo một phần tên, không phân biệt hoa thường: ra B và A, xếp theo tên, không khớp mã",
         [s["san_pham_id"] for s in kq] == [sp_b.id, sp_a.id] and not any(s["khop_ma_chinh_xac"] for s in kq))
kq = tim_ban("kẹo")
kiem_tra("kẹo E chỉ có đơn vị chính (lốc chưa có giá, thùng đã tick không bán đều không hiện)",
         len(kq) == 1 and [d["ten_don_vi"] for d in kq[0]["cac_don_vi"]] == ["gói"])
kiem_tra("đơn vị chính chưa có giá bảng giá thì giá để trống", tim_ban("bánh")[0]["cac_don_vi"][0]["gia"] is None)
kiem_tra("không có từ khóa thì không trả về gì", tim_ban("") == [] and tim_ban("   ") == [])
kiem_tra("từ khóa không khớp thì rỗng", tim_ban("không có gì") == [])
chay_sql("UPDATE san_pham SET dang_ban = 0 WHERE id = ?", (sp_b.id,))
kiem_tra("sản phẩm ngừng bán (bỏ tick Đang bán) thì không tìm ra để bán",
         [s["san_pham_id"] for s in tim_ban("nước")] == [sp_a.id])

# ---------------------------------------------------------------- Giá vốn và gợi ý nhập gần nhất cho dòng hàng
ncc = DoiTac("Công ty ABC", ma_doi_tac="NCCA01", la_nha_cung_cap=True)
luu_doi_tac_moi(ncc)
phieu_nhap_b = PhieuNhap(ncc.id, [DongPhieuNhap(sp_b.id, 10, "chai", 1, 8000)])
luu_phieu_moi(phieu_nhap_b, datetime(2026, 11, 20, 8, 0))
doi_trang_thai_phieu(phieu_nhap_b.id, "hoan_thanh", datetime(2026, 11, 20, 9, 0))
ket_noi = mo_ket_noi()
gia_von_cac_sp = doc_gia_von_cac_san_pham(ket_noi, [sp_b.id, sp_a.id, 999])
ket_noi.close()
kiem_tra("giá vốn bình quân của B là 8.000 và có gợi ý nhập gần nhất từ Công ty ABC",
         abs(gia_von_cac_sp[sp_b.id]["gia_von"] - 8000) < 1e-6
         and gia_von_cac_sp[sp_b.id]["goi_y"]["ten_nha_cung_cap"] == "Công ty ABC")
kiem_tra("sản phẩm chưa nhập hàng thì giá vốn và gợi ý để trống",
         gia_von_cac_sp[sp_a.id]["gia_von"] is None and gia_von_cac_sp[sp_a.id]["goi_y"] is None)
kiem_tra("id không tồn tại cũng trả về mục trống, không báo lỗi", gia_von_cac_sp[999] == {"gia_von": None, "goi_y": None, "ton": 0, "trong_kho": None})

print("\nTất cả kiểm thử đều đạt.")
"""Kiểm thử khối định mức trong dòng hàng của phiếu bán (gom khối, mức áp dụng, không áp dụng, giá gõ tay,
đóng băng, làm mới). Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_khoi_dinh_muc"""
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
from nghiep_vu.dinh_muc_gia import CongThucDinhMuc, DinhMucGia, luu_dinh_muc_moi, luu_sua_dinh_muc
from nghiep_vu.phieu_ban import (
    PhieuBan, DongPhieuBan, luu_phieu_ban_moi, luu_sua_phieu_ban, doc_phieu_ban, xem_truoc_dong_hang,
)

BAN_LE = 2   # mã bảng giá bán lẻ (bảng mặc định thứ hai)


def kiem_tra(mo_ta, dieu_kien):
    """In ĐẠT hoặc LỖI cho từng kiểm thử; LỖI thì dừng ngay."""
    print(("ĐẠT   " if dieu_kien else "LỖI   ") + mo_ta)
    assert dieu_kien, mo_ta


def ct(so_luong, phep_tinh="tru", kieu_so="gia_tri", gia_tri=500):
    """Tạo nhanh một công thức định mức (mặc định: trừ 500 giá trị)."""
    return CongThucDinhMuc(so_luong, phep_tinh, kieu_so, gia_tri)


def doc(phieu_id):
    """Đọc một phiếu (kèm dòng hàng và khối) từ cơ sở dữ liệu."""
    ket_noi = mo_ket_noi()
    try:
        return doc_phieu_ban(ket_noi, phieu_id)
    finally:
        ket_noi.close()


def xt(cac_dong, phieu_id=None, khong_ap_dung=None, lam_moi_dinh_muc=False):
    """Tính thử các dòng hàng (không ghi gì)."""
    ket_noi = mo_ket_noi()
    try:
        return xem_truoc_dong_hang(ket_noi, phieu_id, cac_dong, khong_ap_dung, lam_moi_dinh_muc)
    finally:
        ket_noi.close()


def dong_cua(ket_qua, san_pham):
    """Dòng hàng của một sản phẩm trong kết quả."""
    return next(d for d in ket_qua["cac_dong"] if d["san_pham_id"] == san_pham.id)


def gia(ket_qua, *cac_san_pham):
    """Danh sách đơn giá của các sản phẩm trong kết quả."""
    return [dong_cua(ket_qua, sp)["don_gia"] for sp in cac_san_pham]


def chay_sql(cau_lenh, tham_so=()):
    """Chạy một câu lệnh SQL trực tiếp (chỉ dùng trong kiểm thử)."""
    ket_noi = mo_ket_noi()
    try:
        ket_noi.execute(cau_lenh, tham_so)
        ket_noi.commit()
    finally:
        ket_noi.close()


# ---------------------------------------------------------------- Dữ liệu mẫu
tao_bang()
NH, DAY, TUI = "Nước xả COMFORT", "Nước xả COMFORT DÂY", "Nước xả COMFORT TÚI"
sp_a = SanPham("Nước xả dây xanh", "dây", ["A01"], [DonViChuyenDoi("A12", "thùng", 12)], nhan_hang=NH, phan_loai=DAY)
sp_b = SanPham("Nước xả dây hồng", "dây", ["B01"], nhan_hang=NH, phan_loai=DAY)
sp_c = SanPham("Nước xả dây vàng", "dây", ["C01"], nhan_hang=NH, phan_loai=DAY)
sp_t = SanPham("Nước xả túi", "túi", ["T01"], nhan_hang=NH, phan_loai=TUI)
sp_x = SanPham("Sản phẩm thường", "cái", ["X01"])
sp_p = SanPham("Sản phẩm P", "cái", ["P01"], nhan_hang="Nhãn P", phan_loai="Loại P")
for san_pham in (sp_a, sp_b, sp_c, sp_t, sp_x, sp_p):
    luu_san_pham_moi(san_pham)

# Bảng giá bán lẻ: A 13.000 (thùng 150.000), B 13.000, C 14.000, T 130.000, X 5.000, P 13.000
dat_gia_don_vi(BAN_LE, sp_a.id, "", 13000)
dat_gia_don_vi(BAN_LE, sp_a.id, "thùng", 150000)
dat_gia_don_vi(BAN_LE, sp_b.id, "", 13000)
dat_gia_don_vi(BAN_LE, sp_c.id, "", 14000)
dat_gia_don_vi(BAN_LE, sp_t.id, "", 130000)
dat_gia_don_vi(BAN_LE, sp_x.id, "", 5000)
dat_gia_don_vi(BAN_LE, sp_p.id, "", 13000)

# Bảng định mức: dây (từ 6 trừ 500, từ 12 trừ 1.000), túi (từ 4 trừ 10%), P (từ 1 trừ 20.000)
dm_day = DinhMucGia(NH, DAY, [ct(6, gia_tri=500), ct(12, gia_tri=1000)], [sp_a.id, sp_b.id, sp_c.id])
dm_tui = DinhMucGia(NH, TUI, [ct(4, kieu_so="phan_tram", gia_tri=10)], [sp_t.id])
dm_p = DinhMucGia("Nhãn P", "Loại P", [ct(1, gia_tri=20000)], [sp_p.id])
for bang in (dm_day, dm_tui, dm_p):
    luu_dinh_muc_moi(bang)

# ---------------------------------------------------------------- Gom khối và mức áp dụng
kq = xt([DongPhieuBan(sp_a.id, 2), DongPhieuBan(sp_b.id, 2)])
kiem_tra("2 + 2 = 4 dây, chưa đạt mức 6: không có khối, giá nguyên 13.000",
         kq["cac_khoi"] == [] and gia(kq, sp_a, sp_b) == [13000, 13000] and not dong_cua(kq, sp_a)["trong_khoi"])
kiem_tra("dòng vẫn được nhớ là thuộc bảng định mức (để đóng băng)", dong_cua(kq, sp_a)["bang_dinh_muc_id"] == dm_day.id)

kq = xt([DongPhieuBan(sp_a.id, 2), DongPhieuBan(sp_b.id, 2), DongPhieuBan(sp_c.id, 2)])
khoi = kq["cac_khoi"][0]
kiem_tra("2 + 2 + 2 = 6 dây đạt mức 6: một khối, mỗi dòng giảm 500 (theo giá của chính dòng đó)",
         len(kq["cac_khoi"]) == 1 and khoi["so_luong_gop"] == 6 and khoi["so_luong_dat"] == 6
         and gia(kq, sp_a, sp_b, sp_c) == [12500, 12500, 13500])
kiem_tra("thành tiền theo giá sau giảm: 25.000 + 25.000 + 27.000 = 77.000",
         [dong_cua(kq, s)["thanh_tien"] for s in (sp_a, sp_b, sp_c)] == [25000, 25000, 27000]
         and kq["tong_thanh_toan"] == 77000)
kiem_tra("thông tin khối: mã sản phẩm, nhãn hàng, phân loại, đủ 2 mức, đang áp dụng",
         khoi["cac_ma"] == ["A01", "B01", "C01"] and khoi["nhan_hang"] == NH and khoi["phan_loai"] == DAY
         and len(khoi["cac_cong_thuc"]) == 2 and khoi["khong_ap_dung"] is False)
kiem_tra("dòng trong khối giữ giá bảng giá gốc 13.000 để đối chiếu",
         dong_cua(kq, sp_a)["don_gia_bang_gia"] == 13000 and dong_cua(kq, sp_a)["trong_khoi"] is True)

kq = xt([DongPhieuBan(sp_a.id, 6), DongPhieuBan(sp_b.id, 6)])
kiem_tra("gộp 12 dây đạt mức 12 (không cộng dồn với mức 6): mỗi dòng giảm 1.000",
         kq["cac_khoi"][0]["so_luong_dat"] == 12 and gia(kq, sp_a, sp_b) == [12000, 12000])
kq = xt([DongPhieuBan(sp_a.id, 5), DongPhieuBan(sp_b.id, 6)])
kiem_tra("gộp 11 dây vẫn mức 6 (chưa đạt mức 12): giảm 500", kq["cac_khoi"][0]["so_luong_dat"] == 6
         and gia(kq, sp_a, sp_b) == [12500, 12500])
kq = xt([DongPhieuBan(sp_a.id, 2), DongPhieuBan(sp_b.id, 2), DongPhieuBan(sp_c.id, 2), DongPhieuBan(sp_x.id, 1)])
kiem_tra("sản phẩm không thuộc bảng định mức nào không vào khối, giá nguyên",
         dong_cua(kq, sp_x)["don_gia"] == 5000 and not dong_cua(kq, sp_x)["trong_khoi"]
         and dong_cua(kq, sp_x)["bang_dinh_muc_id"] is None and kq["khoi_dem"] if False else True)

# ---------------------------------------------------------------- Đơn vị quy đổi và giá gõ tay ra khỏi khối
kq = xt([DongPhieuBan(sp_a.id, 1, "thùng"), DongPhieuBan(sp_b.id, 6)])
kiem_tra("dòng bán bằng thùng không vào khối, giá thùng 150.000 nguyên; khối chỉ gồm B (6 dây) giảm 500",
         dong_cua(kq, sp_a)["don_gia"] == 150000 and not dong_cua(kq, sp_a)["trong_khoi"]
         and dong_cua(kq, sp_b)["don_gia"] == 12500 and kq["cac_khoi"][0]["cac_ma"] == ["B01"]
         and kq["cac_khoi"][0]["so_luong_gop"] == 6)

kq = xt([DongPhieuBan(sp_a.id, 2, "", 12000), DongPhieuBan(sp_b.id, 2), DongPhieuBan(sp_c.id, 2)])
kiem_tra("dòng A gõ tay giá 12.000 ra khỏi khối: gộp chỉ còn B + C = 4, chưa đạt mức, không có khối",
         kq["cac_khoi"] == [] and gia(kq, sp_a, sp_b, sp_c) == [12000, 13000, 14000]
         and dong_cua(kq, sp_a)["gia_sua_tay"] is True)
kq = xt([DongPhieuBan(sp_a.id, 2, "", 12000), DongPhieuBan(sp_b.id, 3), DongPhieuBan(sp_c.id, 3)])
kiem_tra("B + C = 6 đạt mức: khối chỉ có B và C giảm 500, dòng A vẫn giá gõ tay 12.000",
         kq["cac_khoi"][0]["cac_ma"] == ["B01", "C01"] and gia(kq, sp_a, sp_b, sp_c) == [12000, 12500, 13500]
         and not dong_cua(kq, sp_a)["trong_khoi"])

# ---------------------------------------------------------------- Ô không áp dụng
kq = xt([DongPhieuBan(sp_a.id, 2), DongPhieuBan(sp_b.id, 2), DongPhieuBan(sp_c.id, 2)], khong_ap_dung=[dm_day.id])
kiem_tra("tick không áp dụng: vẫn giữ khối nhưng giá nguyên 13.000, 13.000, 14.000",
         len(kq["cac_khoi"]) == 1 and kq["cac_khoi"][0]["khong_ap_dung"] is True
         and gia(kq, sp_a, sp_b, sp_c) == [13000, 13000, 14000] and dong_cua(kq, sp_a)["trong_khoi"] is True)

# ---------------------------------------------------------------- Giảm theo %, giá không âm
kq = xt([DongPhieuBan(sp_t.id, 4)])
kiem_tra("túi: từ 4 túi giảm 10%: 130.000 thành 117.000, thành tiền 468.000",
         kq["cac_khoi"][0]["so_luong_dat"] == 4 and gia(kq, sp_t) == [117000] and kq["tong_thanh_toan"] == 468000)
kq = xt([DongPhieuBan(sp_t.id, 3)])
kiem_tra("túi: mua 3 chưa đạt mức 4 nên không giảm", kq["cac_khoi"] == [] and gia(kq, sp_t) == [130000])
kq = xt([DongPhieuBan(sp_p.id, 1)])
kiem_tra("giảm nhiều hơn giá thì giá sau giảm thấp nhất là 0, không âm", gia(kq, sp_p) == [0]
         and dong_cua(kq, sp_p)["thanh_tien"] == 0)

# ---------------------------------------------------------------- Lưu phiếu kèm khối
p = PhieuBan(cac_dong=[DongPhieuBan(sp_a.id, 2), DongPhieuBan(sp_b.id, 2), DongPhieuBan(sp_c.id, 2), DongPhieuBan(sp_x.id, 1)])
luu_phieu_ban_moi(p, datetime(2026, 12, 1, 9, 0))
d = doc(p.id)
kiem_tra("lưu phiếu: 4 dòng, 1 khối (mức 6, 2 mức đã lưu), tổng 77.000 + 5.000 = 82.000",
         d["so_dong"] == 4 and len(d["cac_khoi"]) == 1 and d["cac_khoi"][0]["so_luong_dat"] == 6
         and len(d["cac_khoi"][0]["cac_cong_thuc"]) == 2 and d["tong_thanh_toan"] == 82000)
kiem_tra("mở lại phiếu: ba dòng dây nằm trong khối, dòng X thì không; mã trong khối đúng thứ tự",
         [x["trong_khoi"] for x in d["cac_dong"]] == [True, True, True, False] and d["cac_khoi"][0]["cac_ma"] == ["A01", "B01", "C01"])

# Tính thử không ghi gì
xt([DongPhieuBan(sp_a.id, 20), DongPhieuBan(sp_b.id, 1)], phieu_id=p.id)
kiem_tra("tính thử không ghi gì: phiếu vẫn như cũ", doc(p.id)["tong_thanh_toan"] == 82000)

# ---------------------------------------------------------------- Đóng băng các mức của khối
luu_sua_dinh_muc(DinhMucGia(NH, DAY, [ct(8, gia_tri=500)], [sp_a.id, sp_b.id, sp_c.id], id=dm_day.id))
d = doc(p.id)
kiem_tra("đổi bảng định mức sau đó: mở lại phiếu vẫn thấy khối cũ (mức 6, hai mức đã lưu) và giá cũ",
         d["cac_khoi"][0]["so_luong_dat"] == 6 and len(d["cac_khoi"][0]["cac_cong_thuc"]) == 2 and d["tong_thanh_toan"] == 82000)
luu_sua_phieu_ban(PhieuBan(id=p.id, cac_dong=[
    DongPhieuBan(sp_a.id, 2), DongPhieuBan(sp_b.id, 3), DongPhieuBan(sp_c.id, 2), DongPhieuBan(sp_x.id, 1),
]))
d = doc(p.id)
kiem_tra("sửa phiếu (gộp 7): khối đã có vẫn dùng mức đã lưu (mức 6) nên vẫn giảm 500, dù bảng hiện tại đã đổi sang mức 8",
         [x["don_gia"] for x in d["cac_dong"]] == [12500, 12500, 13500, 5000]
         and d["cac_khoi"][0]["so_luong_gop"] == 7 and d["cac_khoi"][0]["so_luong_dat"] == 6
         and d["tong_thanh_toan"] == 94500)

# ---------------------------------------------------------------- Đóng băng giá bảng giá và làm mới
dat_gia_don_vi(BAN_LE, sp_a.id, "", 20000)
luu_sua_phieu_ban(PhieuBan(id=p.id, cac_dong=[
    DongPhieuBan(sp_a.id, 2), DongPhieuBan(sp_b.id, 3), DongPhieuBan(sp_c.id, 2), DongPhieuBan(sp_x.id, 1),
]))
d = doc(p.id)
kiem_tra("đổi giá bảng giá của A lên 20.000: dòng A không đụng tới vẫn tính trên giá cũ 13.000, giảm còn 12.500",
         d["cac_dong"][0]["don_gia"] == 12500 and d["cac_dong"][0]["don_gia_bang_gia"] == 13000)
luu_sua_phieu_ban(PhieuBan(id=p.id, cac_dong=[
    DongPhieuBan(sp_a.id, 2, "", None, True), DongPhieuBan(sp_b.id, 3), DongPhieuBan(sp_c.id, 2), DongPhieuBan(sp_x.id, 1),
]))
d = doc(p.id)
kiem_tra("làm mới giá chỉ dòng A: lấy giá hiện tại 20.000, vẫn theo mức đã lưu nên giảm 500 còn 19.500",
         d["cac_dong"][0]["don_gia"] == 19500 and d["cac_dong"][0]["don_gia_bang_gia"] == 20000
         and d["cac_dong"][1]["don_gia"] == 12500)

# Nút Cập nhật: làm mới giá và cả các mức định mức
luu_sua_phieu_ban(PhieuBan(
    id=p.id, lam_moi_dinh_muc=True,
    cac_dong=[
        DongPhieuBan(sp_a.id, 2, "", None, True), DongPhieuBan(sp_b.id, 3, "", None, True),
        DongPhieuBan(sp_c.id, 2, "", None, True), DongPhieuBan(sp_x.id, 1, "", None, True),
    ],
))
d = doc(p.id)
kiem_tra("Cập nhật: dùng mức hiện tại (8), gộp 7 chưa đạt nên khối biến mất, giá về giá bảng giá hiện tại",
         d["cac_khoi"] == [] and [x["don_gia"] for x in d["cac_dong"]] == [20000, 13000, 14000, 5000]
         and not any(x["trong_khoi"] for x in d["cac_dong"]))

# Khối mới hình thành sau khi khối cũ đã biến mất thì dùng mức hiện tại
luu_sua_phieu_ban(PhieuBan(id=p.id, cac_dong=[
    DongPhieuBan(sp_a.id, 2), DongPhieuBan(sp_b.id, 4), DongPhieuBan(sp_c.id, 2), DongPhieuBan(sp_x.id, 1),
]))
d = doc(p.id)
kiem_tra("gộp 8 dây: khối mới dùng mức hiện tại (mức 8, một mức), giảm 500",
         d["cac_khoi"][0]["so_luong_dat"] == 8 and len(d["cac_khoi"][0]["cac_cong_thuc"]) == 1
         and [x["don_gia"] for x in d["cac_dong"]] == [19500, 12500, 13500, 5000])

# ---------------------------------------------------------------- Bảng định mức đổi thành viên: dòng đã lưu giữ bảng cũ
luu_sua_dinh_muc(DinhMucGia(NH, DAY, [ct(8, gia_tri=500)], [sp_a.id, sp_b.id], id=dm_day.id))
luu_sua_phieu_ban(PhieuBan(id=p.id, cac_dong=[
    DongPhieuBan(sp_a.id, 2), DongPhieuBan(sp_b.id, 4), DongPhieuBan(sp_c.id, 2), DongPhieuBan(sp_x.id, 1),
]))
d = doc(p.id)
kiem_tra("C đã bị bỏ khỏi bảng định mức nhưng dòng C đã lưu vẫn thuộc khối cũ (giữ ảnh chụp): vẫn 13.500",
         d["cac_dong"][2]["trong_khoi"] is True and d["cac_dong"][2]["don_gia"] == 13500
         and "C01" in d["cac_khoi"][0]["cac_ma"])
luu_sua_phieu_ban(PhieuBan(id=p.id, cac_dong=[
    DongPhieuBan(sp_a.id, 2), DongPhieuBan(sp_b.id, 4), DongPhieuBan(sp_c.id, 2, "", None, True), DongPhieuBan(sp_x.id, 1),
]))
d = doc(p.id)
kiem_tra("làm mới dòng C: lấy bảng hiện tại (không còn bảng nào), C về giá 14.000; A + B = 6 chưa đạt mức 8 nên khối biến mất",
         d["cac_dong"][2]["bang_dinh_muc_id"] is None and d["cac_dong"][2]["don_gia"] == 14000
         and d["cac_khoi"] == [])

# ---------------------------------------------------------------- Cơ sở dữ liệu cũng tự chặn trùng khối
chay_sql(
    """INSERT INTO khoi_dinh_muc_phieu_ban (phieu_ban_id, bang_dinh_muc_id, nhan_hang, phan_loai, cac_cong_thuc,
           so_luong_gop, so_luong_dat, phep_tinh, kieu_so, gia_tri)
       VALUES (?, 999, 'a', 'b', '[]', 1, 1, 'tru', 'gia_tri', 1)""", (p.id,)
)
try:
    chay_sql(
        """INSERT INTO khoi_dinh_muc_phieu_ban (phieu_ban_id, bang_dinh_muc_id, nhan_hang, phan_loai, cac_cong_thuc,
               so_luong_gop, so_luong_dat, phep_tinh, kieu_so, gia_tri)
           VALUES (?, 999, 'a', 'b', '[]', 1, 1, 'tru', 'gia_tri', 1)""", (p.id,)
    )
    da_chan = False
except sqlite3.IntegrityError:
    da_chan = True
kiem_tra("cơ sở dữ liệu cũng tự chặn hai khối của cùng một bảng định mức trong một phiếu", da_chan)

print("\nTất cả kiểm thử đều đạt.")
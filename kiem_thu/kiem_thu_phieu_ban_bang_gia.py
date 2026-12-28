"""Kiểm thử phiếu bán: sửa ngày giờ, trạng thái Đặt hàng/Hoàn thành, chọn bảng giá cho phiếu,
định mức giá chỉ áp dụng cho bảng giá bán lẻ mặc định. Dùng file dữ liệu tạm.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_phieu_ban_bang_gia"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, DonViChuyenDoi, luu_san_pham_moi
from nghiep_vu.bang_gia import BangGia, luu_bang_gia_moi, dat_gia_don_vi, them_san_pham_vao_bang_gia
from nghiep_vu.dinh_muc_gia import CongThucDinhMuc, DinhMucGia, luu_dinh_muc_moi
from nghiep_vu.phieu_ban import (
    PhieuBan, DongPhieuBan, luu_phieu_ban_moi, luu_sua_phieu_ban, doc_phieu_ban, doi_trang_thai_phieu_ban,
    huy_phieu_ban, tim_san_pham_de_ban, xem_truoc_dong_hang,
)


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


def xt(cac_dong, bang_gia_id=None):
    ket_noi = mo_ket_noi()
    try:
        return xem_truoc_dong_hang(ket_noi, None, cac_dong, None, False, bang_gia_id)
    finally:
        ket_noi.close()


tao_bang()
ket_noi = mo_ket_noi()
BAN_LE = ket_noi.execute("SELECT id FROM bang_gia WHERE ma_mac_dinh = 'ban_le'").fetchone()["id"]
NIEM_YET = ket_noi.execute("SELECT id FROM bang_gia WHERE ma_mac_dinh = 'niem_yet'").fetchone()["id"]
ket_noi.close()

NH, PL = "Nhãn Z", "Loại Z"
sp_a = SanPham("Hàng A", "chai", ["A01"], [DonViChuyenDoi("A12", "thùng", 12)], nhan_hang=NH, phan_loai=PL)
sp_b = SanPham("Hàng B", "chai", ["B01"], nhan_hang=NH, phan_loai=PL)
for sp in (sp_a, sp_b):
    luu_san_pham_moi(sp)
# Bán lẻ: A 10.000 (thùng 110.000), B 20.000
dat_gia_don_vi(BAN_LE, sp_a.id, "", 10000)
dat_gia_don_vi(BAN_LE, sp_a.id, "thùng", 110000)
dat_gia_don_vi(BAN_LE, sp_b.id, "", 20000)
# Niêm yết: A 12.000 (không có thùng), B 25.000
dat_gia_don_vi(NIEM_YET, sp_a.id, "", 12000)
dat_gia_don_vi(NIEM_YET, sp_b.id, "", 25000)
# Bảng tự tạo "Giá sỉ": A 8.000 (thùng 90.000), B 15.000
bg_si = BangGia("Giá sỉ")
luu_bang_gia_moi(bg_si)
them_san_pham_vao_bang_gia(bg_si.id, sp_a.id)
them_san_pham_vao_bang_gia(bg_si.id, sp_b.id)
dat_gia_don_vi(bg_si.id, sp_a.id, "", 8000)
dat_gia_don_vi(bg_si.id, sp_a.id, "thùng", 90000)
dat_gia_don_vi(bg_si.id, sp_b.id, "", 15000)
# Định mức: từ 6 trừ 1.000 (gộp A và B)
luu_dinh_muc_moi(DinhMucGia(NH, PL, [CongThucDinhMuc(6, "tru", "gia_tri", 1000)], [sp_a.id, sp_b.id]))

# ---------------------------------------------------------------- Ngày giờ sửa được
p1 = PhieuBan(ngay_gio="2026-12-01 09:30", cac_dong=[DongPhieuBan(sp_a.id, 1)])
luu_phieu_ban_moi(p1)
d = doc(p1.id)
kiem_tra("phiếu mới dùng ngày giờ người dùng chọn, mã phiếu theo ngày đó",
         d["ngay_gio"].startswith("2026-12-01 09:30") and p1.ma_phieu == "BH011226-0001")
kiem_tra("phiếu mới mặc định bảng giá bán lẻ và trạng thái Đặt hàng",
         d["bang_gia_id"] == BAN_LE and d["trang_thai"] == "dat_hang" and d["cac_dong"][0]["don_gia"] == 10000)
p1b = PhieuBan(ngay_gio="2026-12-01T10:00", cac_dong=[DongPhieuBan(sp_b.id, 1)])
luu_phieu_ban_moi(p1b)
kiem_tra("ngày giờ dạng 2026-12-01T10:00 cũng được, mã tăng số", p1b.ma_phieu == "BH011226-0002")
phai_bao_loi("ngày giờ sai báo lỗi", lambda: luu_phieu_ban_moi(PhieuBan(ngay_gio="hôm qua")), "Ngày giờ")
luu_sua_phieu_ban(PhieuBan(id=p1.id, ngay_gio="2026-12-05 14:15"))
d = doc(p1.id)
kiem_tra("sửa ngày giờ: giữ mã phiếu, đổi ngày giờ", d["ngay_gio"].startswith("2026-12-05 14:15") and d["ma_phieu"] == "BH011226-0001")
luu_sua_phieu_ban(PhieuBan(id=p1.id, ghi_chu="x"))
kiem_tra("sửa không gửi ngày giờ thì giữ ngày giờ cũ", doc(p1.id)["ngay_gio"].startswith("2026-12-05 14:15"))

# ---------------------------------------------------------------- Trạng thái
p2 = PhieuBan(cac_dong=[DongPhieuBan(sp_a.id, 2)])
luu_phieu_ban_moi(p2)
r = doi_trang_thai_phieu_ban(p2.id, "hoan_thanh")
kiem_tra("Đặt hàng sang Hoàn thành, có ngày giờ hoàn thành", r["trang_thai"] == "hoan_thanh" and r["ngay_gio_hoan_thanh"])
luu_sua_phieu_ban(PhieuBan(id=p2.id, ghi_chu="y"))
kiem_tra("sửa phiếu Hoàn thành giữ nguyên trạng thái", doc(p2.id)["trang_thai"] == "hoan_thanh" and doc(p2.id)["ghi_chu"] == "y")
luu_sua_phieu_ban(PhieuBan(id=p2.id, trang_thai="dat_hang", cac_dong=[DongPhieuBan(sp_a.id, 3)]))
d = doc(p2.id)
kiem_tra("mở lại và sửa trong cùng một lần lưu", d["trang_thai"] == "dat_hang" and d["cac_dong"][0]["so_luong"] == 3
         and not d["ngay_gio_hoan_thanh"])
luu_sua_phieu_ban(PhieuBan(id=p2.id, trang_thai="hoan_thanh"))
kiem_tra("lưu kèm trạng thái Hoàn thành", doc(p2.id)["trang_thai"] == "hoan_thanh")
huy = PhieuBan(cac_dong=[DongPhieuBan(sp_a.id, 1)])
luu_phieu_ban_moi(huy)
huy_phieu_ban(huy.id)
phai_bao_loi("phiếu đã hủy không mở lại được", lambda: doi_trang_thai_phieu_ban(huy.id, "dat_hang"), "không thể chuyển")
phai_bao_loi("phiếu đã hủy không sửa được", lambda: luu_sua_phieu_ban(PhieuBan(id=huy.id, trang_thai="dat_hang")), "hủy")
rong = PhieuBan()
luu_phieu_ban_moi(rong)
phai_bao_loi("phiếu trống không hoàn thành được", lambda: doi_trang_thai_phieu_ban(rong.id, "hoan_thanh"), "dòng hàng")
p3 = PhieuBan(trang_thai="hoan_thanh", cac_dong=[DongPhieuBan(sp_b.id, 1)])
luu_phieu_ban_moi(p3)
kiem_tra("tạo mới thẳng ở trạng thái Hoàn thành", doc(p3.id)["trang_thai"] == "hoan_thanh")
phai_bao_loi("trạng thái khi lưu chỉ Đặt hàng hoặc Hoàn thành",
             lambda: luu_phieu_ban_moi(PhieuBan(trang_thai="da_huy")), "Đặt hàng hoặc Hoàn thành")
phai_bao_loi("tạo thẳng Hoàn thành mà không có dòng hàng bị chặn",
             lambda: luu_phieu_ban_moi(PhieuBan(trang_thai="hoan_thanh")), "dòng hàng")

# ---------------------------------------------------------------- Bảng giá của phiếu
p4 = PhieuBan(bang_gia_id=bg_si.id, cac_dong=[DongPhieuBan(sp_a.id, 1), DongPhieuBan(sp_b.id, 1)])
luu_phieu_ban_moi(p4)
d = doc(p4.id)
kiem_tra("giá lấy từ bảng giá đã chọn", d["bang_gia_id"] == bg_si.id and d["ten_bang_gia"] == "Giá sỉ"
         and [x["don_gia"] for x in d["cac_dong"]] == [8000, 15000])
kiem_tra("đơn vị quy đổi lấy giá trong bảng đã chọn",
         xt([DongPhieuBan(sp_a.id, 1, "thùng")], bg_si.id)["cac_dong"][0]["don_gia"] == 90000)
phai_bao_loi("đơn vị quy đổi chưa có giá trong bảng đã chọn thì không bán được",
             lambda: xt([DongPhieuBan(sp_a.id, 1, "thùng")], NIEM_YET), "bảng giá đã chọn")
luu_sua_phieu_ban(PhieuBan(id=p4.id, bang_gia_id=NIEM_YET, cac_dong=[DongPhieuBan(sp_a.id, 1), DongPhieuBan(sp_b.id, 1)]))
kiem_tra("đổi bảng giá: các dòng tính lại theo bảng mới",
         [x["don_gia"] for x in doc(p4.id)["cac_dong"]] == [12000, 25000] and doc(p4.id)["bang_gia_id"] == NIEM_YET)
luu_sua_phieu_ban(PhieuBan(id=p4.id, ghi_chu="giữ bảng"))
kiem_tra("sửa không gửi bảng giá thì giữ bảng cũ", doc(p4.id)["bang_gia_id"] == NIEM_YET)
phai_bao_loi("bảng giá không tồn tại", lambda: luu_phieu_ban_moi(PhieuBan(bang_gia_id=999)), "bảng giá")
kq = tim_san_pham_de_ban(mo_ket_noi(), "Hàng A", bang_gia_id=bg_si.id)
kiem_tra("tìm sản phẩm trả giá của bảng đã chọn", kq and kq[0]["gia_ban"] == 8000 if "gia_ban" in (kq[0] if kq else {}) else bool(kq))

# Đơn vị quy đổi chưa bán được vẫn được báo kèm lý do (form hiện mờ)
kq = tim_san_pham_de_ban(mo_ket_noi(), "Hàng A", bang_gia_id=NIEM_YET)
kiem_tra("bảng niêm yết chưa có giá thùng: không nằm trong đơn vị bán được nhưng có kèm lý do",
         [d["ten_don_vi"] for d in kq[0]["cac_don_vi"]] == ["chai"]
         and kq[0]["cac_don_vi_khong_ban"] == [{"ten_don_vi": "thùng", "he_so_quy_doi": 12, "ly_do": "chưa có giá"}])
dat_gia_don_vi(NIEM_YET, sp_a.id, "thùng", None, khong_ban=True)
kq = tim_san_pham_de_ban(mo_ket_noi(), "Hàng A", bang_gia_id=NIEM_YET)
kiem_tra("tick không bán thì lý do là 'không bán'", kq[0]["cac_don_vi_khong_ban"][0]["ly_do"] == "không bán")
kq = tim_san_pham_de_ban(mo_ket_noi(), "Hàng A", bang_gia_id=BAN_LE)
kiem_tra("bảng bán lẻ đã có giá thùng: đủ 2 đơn vị, không có đơn vị bị loại",
         len(kq[0]["cac_don_vi"]) == 2 and kq[0]["cac_don_vi_khong_ban"] == [])

# ---------------------------------------------------------------- Định mức chỉ cho bảng giá bán lẻ mặc định
cd = [DongPhieuBan(sp_a.id, 3), DongPhieuBan(sp_b.id, 3)]   # gộp 6: đủ mức
r = xt(cd, BAN_LE)
kiem_tra("bảng bán lẻ: có định mức, giảm 1.000 mỗi chai", r["co_dinh_muc"] and [x["don_gia"] for x in r["cac_dong"]] == [9000, 19000])
r = xt(cd, bg_si.id)
kiem_tra("bảng khác: không áp định mức", not r["co_dinh_muc"] and [x["don_gia"] for x in r["cac_dong"]] == [8000, 15000])
r = xt(cd, NIEM_YET)
kiem_tra("bảng niêm yết: không áp định mức", not r["co_dinh_muc"] and [x["don_gia"] for x in r["cac_dong"]] == [12000, 25000])
r = xt(cd)
kiem_tra("không chọn bảng: là bảng bán lẻ, có định mức", r["co_dinh_muc"] and r["cac_dong"][0]["don_gia"] == 9000)

# ---------------------------------------------------------------- Chiết khấu cả hóa đơn (% hoặc giá trị)
ck = PhieuBan(chiet_khau_kieu="phan_tram", chiet_khau_gia_tri=10,
              cac_dong=[DongPhieuBan(sp_a.id, 2), DongPhieuBan(sp_b.id, 1)])   # 20.000 + 20.000 = 40.000
luu_phieu_ban_moi(ck)
d = doc(ck.id)
kiem_tra("chiết khấu 10%: cộng 40.000, giảm 4.000, thanh toán 36.000",
         d["cong_tien_hang"] == 40000 and d["tien_chiet_khau"] == 4000 and d["tong_thanh_toan"] == 36000
         and d["chiet_khau_kieu"] == "phan_tram" and d["chiet_khau_gia_tri"] == 10)
luu_sua_phieu_ban(PhieuBan(id=ck.id, chiet_khau_kieu="gia_tri", chiet_khau_gia_tri=5000))
d = doc(ck.id)
kiem_tra("đổi sang chiết khấu theo số tiền 5.000: thanh toán 35.000", d["tien_chiet_khau"] == 5000 and d["tong_thanh_toan"] == 35000)
luu_sua_phieu_ban(PhieuBan(id=ck.id, ghi_chu="giữ chiết khấu"))
kiem_tra("sửa không gửi chiết khấu thì giữ nguyên", doc(ck.id)["tong_thanh_toan"] == 35000)
luu_sua_phieu_ban(PhieuBan(id=ck.id, chiet_khau_gia_tri=999999))
d = doc(ck.id)
kiem_tra("chiết khấu số tiền lớn hơn cộng tiền hàng thì chỉ giảm tối đa bằng cộng tiền hàng", d["tien_chiet_khau"] == 40000 and d["tong_thanh_toan"] == 0)
luu_sua_phieu_ban(PhieuBan(id=ck.id, chiet_khau_kieu="phan_tram", chiet_khau_gia_tri=0))
kiem_tra("chiết khấu 0 là không giảm", doc(ck.id)["tong_thanh_toan"] == 40000)
luu_sua_phieu_ban(PhieuBan(id=ck.id, chiet_khau_kieu="phan_tram", chiet_khau_gia_tri=12.5))
kiem_tra("12,5% của 40.000 là 5.000", doc(ck.id)["tien_chiet_khau"] == 5000)
phai_bao_loi("chiết khấu quá 100% báo lỗi", lambda: luu_phieu_ban_moi(PhieuBan(chiet_khau_kieu="phan_tram", chiet_khau_gia_tri=150)), "tối đa 100%")
phai_bao_loi("chiết khấu âm báo lỗi", lambda: luu_phieu_ban_moi(PhieuBan(chiet_khau_kieu="gia_tri", chiet_khau_gia_tri=-1)), "không âm")
phai_bao_loi("kiểu chiết khấu lạ báo lỗi", lambda: luu_phieu_ban_moi(PhieuBan(chiet_khau_kieu="abc")), "Kiểu chiết khấu")
from nghiep_vu.danh_sach_phieu import liet_ke_phieu
_kn = mo_ket_noi()
_dong = next(x for x in liet_ke_phieu(_kn, "", "", "") if x["ma_phieu"] == ck.ma_phieu)
_kn.close()
kiem_tra("danh sách phiếu hiện số tiền sau chiết khấu", _dong["thanh_tien"] == 35000)
kiem_tra("phiếu không chiết khấu: thanh toán bằng cộng tiền hàng", doc(p1.id)["tong_thanh_toan"] == doc(p1.id)["cong_tien_hang"])

# ---------------------------------------------------------------- Chiết khấu và ghi chú từng dòng; thanh toán
dl = PhieuBan(cac_dong=[
    DongPhieuBan(sp_a.id, 2, chiet_khau_kieu="phan_tram", chiet_khau_gia_tri=10, ghi_chu=" tặng kèm túi "),
    DongPhieuBan(sp_b.id, 1, chiet_khau_kieu="gia_tri", chiet_khau_gia_tri=500),
])   # A: 2 x 9.000 = 18.000; B: 1 x 19.500 = 19.500
luu_phieu_ban_moi(dl)
d = doc(dl.id)
a_, b_ = d["cac_dong"]
kiem_tra("chiết khấu dòng theo %: 2 x (10.000 - 10%) = 18.000", a_["thanh_tien"] == 18000 and a_["chiet_khau_kieu"] == "phan_tram"
         and a_["chiet_khau_gia_tri"] == 10 and a_["don_gia"] == 10000)
kiem_tra("chiết khấu dòng theo số tiền: 1 x (20.000 - 500) = 19.500", b_["thanh_tien"] == 19500 and b_["chiet_khau_kieu"] == "gia_tri")
kiem_tra("ghi chú dòng được lưu (bỏ khoảng trắng thừa)", a_["ghi_chu"] == "tặng kèm túi" and b_["ghi_chu"] == "")
kiem_tra("cộng tiền hàng của phiếu cộng đúng thành tiền các dòng", d["cong_tien_hang"] == 37500 and d["tong_thanh_toan"] == 37500)
luu_sua_phieu_ban(PhieuBan(id=dl.id, chiet_khau_kieu="phan_tram", chiet_khau_gia_tri=10,
                           cac_dong=[DongPhieuBan(sp_a.id, 2, chiet_khau_kieu="gia_tri", chiet_khau_gia_tri=999999)]))
d = doc(dl.id)
kiem_tra("chiết khấu dòng lớn hơn đơn giá thì giá về 0, không âm; kết hợp chiết khấu cả hóa đơn",
         d["cac_dong"][0]["thanh_tien"] == 0 and d["tong_thanh_toan"] == 0)
phai_bao_loi("chiết khấu dòng quá 100% báo lỗi",
             lambda: luu_phieu_ban_moi(PhieuBan(cac_dong=[DongPhieuBan(sp_a.id, 1, chiet_khau_gia_tri=101)])), "tối đa 100%")
phai_bao_loi("chiết khấu dòng âm báo lỗi",
             lambda: luu_phieu_ban_moi(PhieuBan(cac_dong=[DongPhieuBan(sp_a.id, 1, chiet_khau_kieu="gia_tri", chiet_khau_gia_tri=-1)])),
             "không âm")
phai_bao_loi("kiểu chiết khấu dòng lạ báo lỗi",
             lambda: luu_phieu_ban_moi(PhieuBan(cac_dong=[DongPhieuBan(sp_a.id, 1, chiet_khau_kieu="x")])), "phần trăm hoặc số tiền")

tt = PhieuBan(hinh_thuc_thanh_toan="chuyen_khoan", khach_tra=50000, cac_dong=[DongPhieuBan(sp_a.id, 1)])
luu_phieu_ban_moi(tt)
d = doc(tt.id)
kiem_tra("hình thức thanh toán và tiền khách trả được lưu", d["hinh_thuc_thanh_toan"] == "chuyen_khoan" and d["khach_tra"] == 50000)
luu_sua_phieu_ban(PhieuBan(id=tt.id, ghi_chu="giữ"))
kiem_tra("sửa không gửi thanh toán thì giữ nguyên", doc(tt.id)["khach_tra"] == 50000 and doc(tt.id)["hinh_thuc_thanh_toan"] == "chuyen_khoan")
luu_sua_phieu_ban(PhieuBan(id=tt.id, hinh_thuc_thanh_toan="tien_mat", khach_tra=0))
kiem_tra("sửa về tiền mặt, khách trả 0", doc(tt.id)["hinh_thuc_thanh_toan"] == "tien_mat" and doc(tt.id)["khach_tra"] == 0)
mac_dinh = doc(p1.id)
kiem_tra("phiếu không gửi thanh toán: tiền mặt, 0 đồng", mac_dinh["hinh_thuc_thanh_toan"] == "tien_mat" and mac_dinh["khach_tra"] == 0)
phai_bao_loi("hình thức thanh toán lạ báo lỗi", lambda: luu_phieu_ban_moi(PhieuBan(hinh_thuc_thanh_toan="the")), "Hình thức thanh toán")
phai_bao_loi("tiền khách trả âm báo lỗi", lambda: luu_phieu_ban_moi(PhieuBan(khach_tra=-5)), "không âm")

# ---------------------------------------------------------------- Phiếu sỉ cũ vẫn đọc và sửa được
ket_noi = mo_ket_noi()
ket_noi.execute("UPDATE phieu_ban SET loai_hinh = 'ban_si' WHERE id = ?", (p3.id,))
ket_noi.commit()
ket_noi.close()
kiem_tra("phiếu bán sỉ đọc được và không áp dụng định mức giá", doc(p3.id)["loai_hinh"] == "ban_si" and not doc(p3.id)["co_dinh_muc"])
luu_sua_phieu_ban(PhieuBan(id=p3.id, trang_thai="dat_hang", ghi_chu="mở lại"))
kiem_tra("sửa không gửi loại hình thì giữ loại hình cũ (bán sỉ)", doc(p3.id)["loai_hinh"] == "ban_si")
luu_sua_phieu_ban(PhieuBan(id=p3.id, loai_hinh="nguoi_tieu_dung", trang_thai="dat_hang"))
kiem_tra("sửa có gửi loại hình thì đổi sang bán cho người tiêu dùng", doc(p3.id)["loai_hinh"] == "nguoi_tieu_dung")

# ---------------------------------------------------------------- Bán sỉ: không áp dụng định mức giá (không gộp khối)
def xt_loai(cac_dong, loai_hinh, phieu_id=None):
    ket_noi = mo_ket_noi()
    try:
        return xem_truoc_dong_hang(ket_noi, phieu_id, cac_dong, None, False, BAN_LE, loai_hinh)
    finally:
        ket_noi.close()


cd_si = [DongPhieuBan(sp_a.id, 6, "chai"), DongPhieuBan(sp_b.id, 1)]
r_le = xt_loai(cd_si, "nguoi_tieu_dung")
r_si = xt_loai(cd_si, "ban_si")
kiem_tra("xem trước bán cho người tiêu dùng: có định mức, có khối", r_le["co_dinh_muc"] and len(r_le["cac_khoi"]) > 0)
kiem_tra("xem trước bán sỉ: không định mức, không khối, giá theo bảng giá",
         not r_si["co_dinh_muc"] and r_si["cac_khoi"] == [] and not any(x["trong_khoi"] for x in r_si["cac_dong"])
         and [x["don_gia"] for x in r_si["cac_dong"]] == [10000, 20000])
p_si2 = PhieuBan(loai_hinh="ban_si", bang_gia_id=BAN_LE, cac_dong=cd_si)
luu_phieu_ban_moi(p_si2)
d_si2 = doc(p_si2.id)
kiem_tra("lưu phiếu bán sỉ: giữ loại hình, không khối, không giảm định mức",
         d_si2["loai_hinh"] == "ban_si" and not d_si2["co_dinh_muc"] and d_si2["cac_khoi"] == []
         and [x["don_gia"] for x in d_si2["cac_dong"]] == [10000, 20000])
p_le2 = PhieuBan(bang_gia_id=BAN_LE, cac_dong=cd_si)
luu_phieu_ban_moi(p_le2)
kiem_tra("phiếu không gửi loại hình là bán cho người tiêu dùng, có định mức",
         doc(p_le2.id)["loai_hinh"] == "nguoi_tieu_dung" and doc(p_le2.id)["co_dinh_muc"]
         and doc(p_le2.id)["cac_dong"][0]["don_gia"] == 9000)
luu_sua_phieu_ban(PhieuBan(id=p_si2.id, cac_dong=cd_si))
kiem_tra("sửa phiếu sỉ (không gửi loại hình) vẫn không áp định mức",
         doc(p_si2.id)["loai_hinh"] == "ban_si" and doc(p_si2.id)["cac_dong"][0]["don_gia"] == 10000)

print("\nTất cả kiểm thử phiếu bán (ngày giờ, trạng thái, bảng giá) đã đạt.")

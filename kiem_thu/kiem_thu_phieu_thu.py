"""Kiểm thử phiếu thu và thu tiền phiếu bán: thu một phần / nhiều lần, thu tiền ngay, chặn hủy khi đã thu.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_phieu_thu"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.bang_gia import dat_gia_don_vi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu
from nghiep_vu.phieu_ban import (
    PhieuBan, DongPhieuBan, luu_phieu_ban_moi, luu_sua_phieu_ban, doi_trang_thai_phieu_ban, xoa_phieu_ban, doc_phieu_ban,
)
from nghiep_vu.phieu_thu import PhieuThu, them_phieu_thu, sua_phieu_thu, xoa_phieu_thu, doc_phieu_thu, tim_kiem
from nghiep_vu import danh_sach_phieu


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


def phieu(pid):
    kn = mo_ket_noi()
    try:
        return doc_phieu_ban(kn, pid)
    finally:
        kn.close()


tao_bang()
kn = mo_ket_noi()
BAN_LE = kn.execute("SELECT id FROM bang_gia WHERE ma_mac_dinh = 'ban_le'").fetchone()["id"]
kn.close()
ncc = DoiTac("NCC", la_nha_cung_cap=True); luu_doi_tac_moi(ncc)
khach = DoiTac("Khách X", la_khach_hang=True); luu_doi_tac_moi(khach)
ncc2 = DoiTac("Cty B", la_nha_cung_cap=True); luu_doi_tac_moi(ncc2)
nv = DoiTac("Lan", la_noi_bo=True, tab="nhan_vien"); luu_doi_tac_moi(nv)
sp = SanPham("Hàng A", "chai", ["A01"]); luu_san_pham_moi(sp)
dat_gia_don_vi(BAN_LE, sp.id, "", 100000)
n = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 100, "chai", don_gia=50000)]); luu_phieu_moi(n); doi_trang_thai_phieu(n.id, "hoan_thanh")


def tao_ban(thu_ngay=None, so_luong=10, hoan_thanh=False, khach_id=None, **kw):
    p = PhieuBan(khach_hang_id=khach_id, cac_dong=[DongPhieuBan(sp.id, so_luong)], thu_tien_ngay=thu_ngay,
                 trang_thai="hoan_thanh" if hoan_thanh else None, **kw)
    luu_phieu_ban_moi(p)
    return p


# ---- Chưa thu tiền -> thu nhiều lần
b1 = tao_ban()
kiem_tra("phiếu đặt hàng chưa có tình trạng thanh toán", phieu(b1.id)["tt_thanh_toan"] == "")
phai_bao_loi("phiếu chưa hoàn thành chưa thu tiền được", lambda: them_phieu_thu(
    PhieuThu("thu_tien_hang", 1000, phieu_ban_id=b1.id)), "chưa hoàn thành")
doi_trang_thai_phieu_ban(b1.id, "hoan_thanh")
d = phieu(b1.id)
kiem_tra("hoàn thành xong: Chưa thanh toán, còn nợ 1.000.000", d["tt_thanh_toan"] == "chua_thanh_toan" and d["con_no"] == 1000000)

pt1 = them_phieu_thu(PhieuThu("thu_tien_hang", 400000, nguoi_thu_id=nv.id, nguoi_nop_id=khach.id, phieu_ban_id=b1.id))
kiem_tra("mã phiếu thu dạng PT0001", pt1.ma_phieu == "PT0001")
kiem_tra("tên người thu / nộp tự điền theo danh sách", pt1.nguoi_thu_ten == "Lan" and pt1.nguoi_nop_ten == "Khách X")
d = phieu(b1.id)
kiem_tra("thu một phần: còn nợ 600.000", d["tt_thanh_toan"] == "thanh_toan_mot_phan" and d["con_no"] == 600000 and d["da_thu"] == 400000)
phai_bao_loi("thu vượt số còn nợ bị chặn", lambda: them_phieu_thu(PhieuThu("thu_tien_hang", 600001, phieu_ban_id=b1.id)), "vượt số còn nợ")
phai_bao_loi("gắn phiếu bán thì hạng mục phải là Thu tiền hàng", lambda: them_phieu_thu(PhieuThu("thu_khac", 1000, phieu_ban_id=b1.id)), "Thu tiền hàng")
them_phieu_thu(PhieuThu("thu_tien_hang", 600000, phieu_ban_id=b1.id))
kiem_tra("thu đủ: Đã thanh toán", phieu(b1.id)["tt_thanh_toan"] == "da_thanh_toan" and phieu(b1.id)["con_no"] == 0)

# ---- Mở lại / hủy bị chặn khi còn phiếu thu
phai_bao_loi("phiếu đã thu tiền không mở lại được", lambda: doi_trang_thai_phieu_ban(b1.id, "dat_hang"), "PT0001")
phai_bao_loi("phiếu đã thu tiền không hủy được", lambda: doi_trang_thai_phieu_ban(b1.id, "da_huy"), "hủy phiếu thu trước")
phai_bao_loi("mở lại bằng lưu sửa cũng bị chặn", lambda: luu_sua_phieu_ban(PhieuBan(id=b1.id, trang_thai="dat_hang")), "hủy phiếu thu trước")
xoa_phieu_thu(pt1.id)
d = phieu(b1.id)
kiem_tra("hủy phiếu thu: còn nợ tăng lại 400.000", d["con_no"] == 400000 and d["tt_thanh_toan"] == "thanh_toan_mot_phan")
kn = mo_ket_noi(); kiem_tra("phiếu thu hủy vẫn còn dấu vết", doc_phieu_thu(kn, pt1.id).trang_thai == "da_huy"); kn.close()
phai_bao_loi("phiếu thu đã hủy không sửa được", lambda: sua_phieu_thu(PhieuThu("thu_khac", 5, id=pt1.id)), "đã hủy")

# ---- Sửa phiếu thu
pt3 = [p for p in tim_kiem(mo_ket_noi()) if p.phieu_ban_id == b1.id and p.trang_thai == "hoan_thanh"][0]
pt3.gia_tri = 500000; pt3.dien_giai = "sửa tay"; pt3.nguoi_thu_id = None; pt3.nguoi_thu_ten = "Người ngoài"
p = sua_phieu_thu(pt3)
kiem_tra("sửa giá trị / diễn giải / người thu nhập tay", p.gia_tri == 500000 and p.dien_giai == "sửa tay" and p.nguoi_thu_ten == "Người ngoài" and p.nguoi_thu_id is None)
pt3.gia_tri = 1000001
phai_bao_loi("sửa vượt số tiền phiếu bán bị chặn", lambda: sua_phieu_thu(pt3), "vượt số còn nợ")

# ---- Phiếu thu từ tab Thu (không gắn phiếu bán)
c = them_phieu_thu(PhieuThu("thu_khac", 250000, ngay_gio="2026-12-01T08:30", dien_giai="Thu hoàn tiền", nguoi_nop_ten="Bên ngoài"))
kiem_tra("phiếu thu lẻ: ngày giờ chuẩn hóa, người nộp nhập tay", c.ngay_gio == "2026-12-01 08:30:00" and c.nguoi_nop_id is None and c.nguoi_nop_ten == "Bên ngoài")
phai_bao_loi("giá trị phải > 0", lambda: them_phieu_thu(PhieuThu("thu_khac", 0)), "lớn hơn 0")
phai_bao_loi("hạng mục sai", lambda: them_phieu_thu(PhieuThu("abc", 10)), "Hạng mục")
phai_bao_loi("ngày giờ sai", lambda: them_phieu_thu(PhieuThu("thu_khac", 10, ngay_gio="hôm qua")), "Ngày giờ")
phai_bao_loi("người thu phải là nhân viên", lambda: them_phieu_thu(PhieuThu("thu_khac", 10, nguoi_thu_id=khach.id)), "nhân viên")
phai_bao_loi("người nộp phải là khách hàng", lambda: them_phieu_thu(PhieuThu("thu_khac", 10, nguoi_nop_id=ncc.id)), "khách hàng")
kiem_tra("tìm theo diễn giải", [x.ma_phieu for x in tim_kiem(mo_ket_noi(), "hoàn tiền")] == [c.ma_phieu])
kiem_tra("lọc theo hạng mục", all(x.hang_muc == "thu_khac" for x in tim_kiem(mo_ket_noi(), "", "", "thu_khac")))

# ---- Thu tiền ngay
b2 = tao_ban(thu_ngay=True, so_luong=3, khach_id=khach.id, hinh_thuc_thanh_toan="chuyen_khoan")
kiem_tra("lưu cờ thu tiền ngay", phieu(b2.id)["thu_tien_ngay"] is True)
kiem_tra("đặt hàng chưa tạo phiếu thu", phieu(b2.id)["da_thu"] == 0)
doi_trang_thai_phieu_ban(b2.id, "hoan_thanh")
d = phieu(b2.id)
kiem_tra("hoàn thành: tự tạo phiếu thu thu đủ", d["da_thu"] == 300000 and d["tt_thanh_toan"] == "da_thanh_toan")
pt = [x for x in tim_kiem(mo_ket_noi()) if x.phieu_ban_id == b2.id][0]
kiem_tra("phiếu thu tự tạo điền đủ field", pt.hang_muc == "thu_tien_hang" and pt.nguoi_nop_ten == "Khách X" and pt.hinh_thuc == "chuyen_khoan"
         and pt.dien_giai == f"Thu tiền bán hàng của {b2.ma_phieu}" and pt.gia_tri == 300000)
phai_bao_loi("phiếu thu tiền ngay cũng phải hủy phiếu thu mới mở lại được", lambda: doi_trang_thai_phieu_ban(b2.id, "dat_hang"), pt.ma_phieu)
xoa_phieu_thu(pt.id)
doi_trang_thai_phieu_ban(b2.id, "dat_hang")
doi_trang_thai_phieu_ban(b2.id, "hoan_thanh")
kiem_tra("hoàn thành lại: tạo thêm 1 phiếu thu mới", phieu(b2.id)["da_thu"] == 300000)

# ---- Lưu phiếu mới ở trạng thái Hoàn thành luôn (bán tại quầy) và lưu sửa
b3 = tao_ban(thu_ngay=True, so_luong=2, hoan_thanh=True)
kiem_tra("bán tại quầy: hoàn thành luôn + thu ngay -> đã thu đủ, khách lẻ để trống", phieu(b3.id)["tt_thanh_toan"] == "da_thanh_toan"
         and [x.nguoi_nop_ten for x in tim_kiem(mo_ket_noi()) if x.phieu_ban_id == b3.id] == [""])
b4 = tao_ban(thu_ngay=False, so_luong=2, hoan_thanh=True)
kiem_tra("hoàn thành + chưa thu tiền: không tạo phiếu thu", phieu(b4.id)["tt_thanh_toan"] == "chua_thanh_toan" and phieu(b4.id)["da_thu"] == 0)
b5 = tao_ban(so_luong=2)
luu_sua_phieu_ban(PhieuBan(id=b5.id, thu_tien_ngay=True, trang_thai="hoan_thanh"))
kiem_tra("lưu sửa + hoàn thành + thu ngay -> tạo phiếu thu", phieu(b5.id)["da_thu"] == 200000)
kiem_tra("lưu sửa không gửi cờ thì giữ cũ", phieu(b5.id)["thu_tien_ngay"] is True)

# ---- Xóa hẳn phiếu thu đã hủy; xóa phiếu bán giữ phiếu thu đã hủy
xoa_phieu_thu(pt1.id)
kn = mo_ket_noi(); kiem_tra("xóa phiếu thu đã hủy: ẩn khỏi giao diện", doc_phieu_thu(kn, pt1.id) is None and kn.execute("SELECT da_xoa FROM phieu_thu WHERE id = ?", (pt1.id,)).fetchone()["da_xoa"] == 1); kn.close()
b6 = tao_ban(); doi_trang_thai_phieu_ban(b6.id, "hoan_thanh")
x = them_phieu_thu(PhieuThu("thu_tien_hang", 1000, phieu_ban_id=b6.id)); xoa_phieu_thu(x.id)
doi_trang_thai_phieu_ban(b6.id, "dat_hang")
phai_bao_loi("xóa phiếu bán còn chứng từ thu thì phải hỏi lại", lambda: xoa_phieu_ban(b6.id), "đã phát sinh chứng từ liên quan thu, bạn có muốn xóa không?")
xoa_phieu_ban(b6.id, xoa_kem_chung_tu=True)
kn = mo_ket_noi(); kiem_tra("đồng ý thì xóa mềm cả phiếu thu (còn trong db, ẩn khỏi giao diện)", doc_phieu_thu(kn, x.id) is None
    and kn.execute("SELECT da_xoa, phieu_ban_id FROM phieu_thu WHERE id = ?", (x.id,)).fetchone()["da_xoa"] == 1); kn.close()

# ---- Sửa phiếu Hoàn thành: phiếu thu chạy theo tổng mới
def sua(pid, so_luong):
    luu_sua_phieu_ban(PhieuBan(id=pid, cac_dong=[DongPhieuBan(phieu(pid)["cac_dong"][0]["san_pham_id"], so_luong)]))
    return phieu(pid)

b7 = tao_ban(thu_ngay=True, so_luong=2, hoan_thanh=True)
r = sua(b7.id, 3)
kiem_tra("đã thu đủ, tăng đơn: phiếu thu tăng theo", r["trang_thai"] == "hoan_thanh" and r["da_thu"] == r["tong_thanh_toan"] == 300000)
r = sua(b7.id, 1)
kiem_tra("đã thu đủ, giảm đơn: phiếu thu giảm theo", r["da_thu"] == r["tong_thanh_toan"] == 100000)

b8 = tao_ban(thu_ngay=False, so_luong=3, hoan_thanh=True)
them_phieu_thu(PhieuThu("thu_tien_hang", 150000, phieu_ban_id=b8.id))
kiem_tra("thu một phần, sửa đơn: phiếu thu giữ nguyên", sua(b8.id, 4)["da_thu"] == 150000)
phai_bao_loi("tổng mới nhỏ hơn số đã thu thì chặn", lambda: sua(b8.id, 1), "đã thu nhiều hơn")
kiem_tra("bị chặn thì phiếu giữ nguyên", phieu(b8.id)["tong_thanh_toan"] == 400000)

b9 = tao_ban(thu_ngay=False, so_luong=3, hoan_thanh=True)
p_dau = them_phieu_thu(PhieuThu("thu_tien_hang", 250000, phieu_ban_id=b9.id))
p_sau = them_phieu_thu(PhieuThu("thu_tien_hang", 50000, phieu_ban_id=b9.id))
r = sua(b9.id, 1)
kn = mo_ket_noi()
kiem_tra("nhiều phiếu thu: giảm từ phiếu mới nhất", r["da_thu"] == 100000
         and doc_phieu_thu(kn, p_sau.id).trang_thai == "da_huy" and doc_phieu_thu(kn, p_dau.id).gia_tri == 100000)
kn.close()
phai_bao_loi("xóa phiếu bán đã thu: phải hỏi lại", lambda: xoa_phieu_ban(b9.id), "bạn có muốn xóa")
xoa_phieu_ban(b9.id, xoa_kem_chung_tu=True)
kn = mo_ket_noi(); kiem_tra("xóa phiếu bán đã thu: phiếu thu mất theo", doc_phieu_thu(kn, p_dau.id) is None); kn.close()

# ---- Đã thu tiền -> Chưa thu tiền: phải hủy phiếu thu trước
b10 = tao_ban(thu_ngay=True, so_luong=1, hoan_thanh=True)
doi = lambda: luu_sua_phieu_ban(PhieuBan(id=b10.id, thu_tien_ngay=False))
phai_bao_loi("còn phiếu thu thì không đổi sang Chưa thu tiền được", doi, "muốn sửa hãy hủy phiếu phát sinh trước")
kiem_tra("bị chặn thì phiếu giữ nguyên", phieu(b10.id)["thu_tien_ngay"] is True and phieu(b10.id)["da_thu"] == 100000)
for p in tim_kiem(mo_ket_noi()):
    if p.phieu_ban_id == b10.id:
        xoa_phieu_thu(p.id)
doi()
kiem_tra("hủy phiếu thu rồi thì đổi được", phieu(b10.id)["thu_tien_ngay"] is False and phieu(b10.id)["da_thu"] == 0)

# ---- Danh sách phiếu
kn = mo_ket_noi()
ds = danh_sach_phieu.liet_ke_phieu(kn, "", "phieu_thu")
kiem_tra("danh sách phiếu có loại Phiếu thu", len(ds) > 0 and all(p["ten_loai"] == "Phiếu thu" for p in ds))
ds = danh_sach_phieu.liet_ke_phieu(kn, "", "ban_le")
kiem_tra("danh sách phiếu bán có tt thanh toán", {p["ma_phieu"]: p["ten_tt_thanh_toan"] for p in ds}[b1.ma_phieu] == "Thanh toán một phần")
kiem_tra("lọc Đặt hàng không có phiếu thu", all(p["loai"] != "phieu_thu" for p in danh_sach_phieu.liet_ke_phieu(kn, "", "", "dat_hang")))
kn.close()
print("\nTất cả kiểm thử phiếu thu đều đạt.")

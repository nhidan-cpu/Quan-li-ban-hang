"""Kiểm thử phiếu bán, phần 1: đầu phiếu. Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy:  python kiem_thu_phieu_ban.py"""
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path

# Trỏ cơ sở dữ liệu sang file tạm TRƯỚC khi dùng bất kỳ hàm nào khác
from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.phieu_ban import (
    PhieuBan, KHACH_MAC_DINH, luu_phieu_ban_moi, luu_sua_phieu_ban, doc_phieu_ban,
    tim_kiem_phieu_ban, doi_trang_thai_phieu_ban, huy_phieu_ban,
)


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
    """Đọc một phiếu từ cơ sở dữ liệu."""
    ket_noi = mo_ket_noi()
    try:
        return doc_phieu_ban(ket_noi, phieu_id)
    finally:
        ket_noi.close()


def tim(tu_khoa="", trang_thai=""):
    """Danh sách mã phiếu tìm được (mới nhất lên trước)."""
    ket_noi = mo_ket_noi()
    try:
        return [p["ma_phieu"] for p in tim_kiem_phieu_ban(ket_noi, tu_khoa, trang_thai)]
    finally:
        ket_noi.close()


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
kh_a = DoiTac("Khách A", ma_doi_tac="KHA01", la_khach_hang=True)
kh_b = DoiTac("Khách B", ma_doi_tac="KHB01", la_khach_hang=True)
kh_cu = DoiTac("Khách cũ", ma_doi_tac="KHC01", la_khach_hang=True, dang_giao_dich=False)
chi_ncc = DoiTac("Chỉ nhà cung cấp", ma_doi_tac="NCCX01", la_nha_cung_cap=True)
for doi_tac_mau in (kh_a, kh_b, kh_cu, chi_ncc):
    luu_doi_tac_moi(doi_tac_mau)

# ---------------------------------------------------------------- Tạo phiếu, mã phiếu, ngày giờ
p1 = PhieuBan(kh_a.id, "giao buổi sáng")
luu_phieu_ban_moi(p1, datetime(2026, 11, 24, 8, 30))
kiem_tra("mã phiếu đầu tiên của ngày 24/11/2026 là BH241126-0001", p1.ma_phieu == "BH241126-0001")
d = doc(p1.id)
kiem_tra("phiếu mới: ngày giờ lúc tạo, trạng thái Đặt hàng",
         d["ngay_gio"] == "2026-11-24 08:30:00" and d["trang_thai"] == "dat_hang" and d["ten_trang_thai"] == "Đặt hàng")
kiem_tra("khách hàng hiện mã và tên, ghi chú lưu đúng",
         d["ma_khach_hang"] == "KHA01" and d["ten_khach_hang"] == "Khách A"
         and d["ghi_chu"] == "giao buổi sáng" and d["la_nguoi_tieu_dung"] is False)

p2 = PhieuBan(kh_a.id)
luu_phieu_ban_moi(p2, datetime(2026, 11, 24, 9, 0))
kiem_tra("phiếu thứ hai cùng ngày là BH241126-0002, ghi chú để trống được", p2.ma_phieu == "BH241126-0002"
         and doc(p2.id)["ghi_chu"] == "")
p3 = PhieuBan(kh_a.id)
luu_phieu_ban_moi(p3, datetime(2026, 11, 25, 7, 0))
kiem_tra("sang ngày mới thì đếm lại từ 0001: BH251126-0001", p3.ma_phieu == "BH251126-0001")

# Khách hàng để trống thì bán cho người tiêu dùng
p4 = PhieuBan()
luu_phieu_ban_moi(p4, datetime(2026, 11, 24, 10, 0))
d = doc(p4.id)
kiem_tra("không chọn khách hàng: ghi 'Bán cho người tiêu dùng', mã khách hàng để trống",
         p4.ma_phieu == "BH241126-0003" and d["ten_khach_hang"] == KHACH_MAC_DINH == "Bán cho người tiêu dùng"
         and d["ma_khach_hang"] == "" and d["khach_hang_id"] is None and d["la_nguoi_tieu_dung"] is True)

# Khách hàng không hợp lệ thì không lưu và không tốn mã phiếu
phai_bao_loi("khách hàng không tồn tại",
             lambda: luu_phieu_ban_moi(PhieuBan(999), datetime(2026, 11, 24, 11, 0)), "Không tìm thấy khách hàng")
phai_bao_loi("đối tác chỉ là nhà cung cấp thì không chọn được làm khách hàng",
             lambda: luu_phieu_ban_moi(PhieuBan(chi_ncc.id), datetime(2026, 11, 24, 11, 0)),
             "chưa được đánh dấu là khách hàng")
phai_bao_loi("khách hàng đã ngừng giao dịch",
             lambda: luu_phieu_ban_moi(PhieuBan(kh_cu.id), datetime(2026, 11, 24, 11, 0)), "ngừng giao dịch")
p5 = PhieuBan(kh_a.id, "  giao sáng  ")
luu_phieu_ban_moi(p5, datetime(2026, 11, 24, 11, 30))
kiem_tra("các lần lỗi không làm tốn mã phiếu: phiếu kế tiếp là BH241126-0004", p5.ma_phieu == "BH241126-0004")
kiem_tra("ghi chú được bỏ khoảng trắng thừa ở hai đầu", doc(p5.id)["ghi_chu"] == "giao sáng")
kiem_tra("các lần lỗi không để lại phiếu nào: có đúng 5 phiếu", len(tim()) == 5)

# ---------------------------------------------------------------- Sửa phiếu
luu_sua_phieu_ban(PhieuBan(kh_b.id, "đổi ghi chú", id=p1.id))
d = doc(p1.id)
kiem_tra("sửa: đổi khách hàng và ghi chú, mã phiếu và ngày giờ giữ nguyên",
         d["ma_khach_hang"] == "KHB01" and d["ghi_chu"] == "đổi ghi chú"
         and d["ma_phieu"] == "BH241126-0001" and d["ngay_gio"] == "2026-11-24 08:30:00")
chay_sql("UPDATE doi_tac SET dang_giao_dich = 0 WHERE id = ?", (kh_b.id,))
luu_sua_phieu_ban(PhieuBan(kh_b.id, "khách đã ngừng giao dịch sau này", id=p1.id))
kiem_tra("giữ nguyên khách (sau này ngừng giao dịch) thì vẫn sửa được ghi chú",
         doc(p1.id)["ghi_chu"] == "khách đã ngừng giao dịch sau này")
phai_bao_loi("sửa sang khách đã ngừng giao dịch thì báo lỗi",
             lambda: luu_sua_phieu_ban(PhieuBan(kh_cu.id, id=p5.id)), "ngừng giao dịch")
kiem_tra("sửa bị lỗi thì phiếu giữ nguyên như cũ", doc(p5.id)["ma_khach_hang"] == "KHA01")
luu_sua_phieu_ban(PhieuBan(None, "", id=p1.id))
d = doc(p1.id)
kiem_tra("sửa: bỏ trống khách hàng thì thành 'Bán cho người tiêu dùng'",
         d["ten_khach_hang"] == KHACH_MAC_DINH and d["khach_hang_id"] is None)
phai_bao_loi("sửa phiếu không tồn tại", lambda: luu_sua_phieu_ban(PhieuBan(None, id=999)), "Không tìm thấy phiếu bán")
phai_bao_loi("sửa phiếu chưa lưu (chưa có id)", lambda: luu_sua_phieu_ban(PhieuBan(None)), "chưa được lưu")

# ---------------------------------------------------------------- Hủy phiếu (xóa mềm, giống phiếu nhập)
da_huy = huy_phieu_ban(p2.id)
kiem_tra("hủy phiếu đặt hàng: trạng thái Đã hủy", da_huy["trang_thai"] == "da_huy" and da_huy["ten_trang_thai"] == "Đã hủy")
kiem_tra("phiếu đã hủy vẫn còn trong danh sách (không bị xóa thật)", "BH241126-0002" in tim())
phai_bao_loi("phiếu đã hủy không sửa được", lambda: luu_sua_phieu_ban(PhieuBan(kh_a.id, "thử", id=p2.id)),
             "chỉ sửa được phiếu ở trạng thái Đặt hàng")
phai_bao_loi("phiếu đã hủy là trạng thái cuối, không hủy lại được", lambda: huy_phieu_ban(p2.id), "không thể chuyển")
phai_bao_loi("phần này chưa có Hoàn thành: phiếu đặt hàng chưa chuyển sang hoàn thành được",
             lambda: doi_trang_thai_phieu_ban(p3.id, "hoan_thanh"), "không thể chuyển")
phai_bao_loi("hủy phiếu không tồn tại", lambda: huy_phieu_ban(999), "Không tìm thấy phiếu bán")
kiem_tra("hủy không ảnh hưởng các phiếu khác", doc(p3.id)["trang_thai"] == "dat_hang")

# ---------------------------------------------------------------- Tìm kiếm
kiem_tra("danh sách xếp mới nhất lên trước",
         tim() == ["BH251126-0001", "BH241126-0004", "BH241126-0003", "BH241126-0002", "BH241126-0001"])
kiem_tra("lọc theo trạng thái Đã hủy", tim(trang_thai="da_huy") == ["BH241126-0002"])
kiem_tra("lọc theo trạng thái Đặt hàng: không có phiếu đã hủy", "BH241126-0002" not in tim(trang_thai="dat_hang"))
kiem_tra("tìm theo một phần mã phiếu", tim("251126") == ["BH251126-0001"])
kiem_tra("tìm theo tên khách, không phân biệt hoa thường",
         tim("KHÁCH A") == ["BH251126-0001", "BH241126-0004", "BH241126-0002"])
kiem_tra("tìm theo mã khách hàng", tim("kha01") == ["BH251126-0001", "BH241126-0004", "BH241126-0002"])
kiem_tra("tìm theo ghi chú", tim("giao sáng") == ["BH241126-0004"])
kiem_tra("tìm 'người tiêu dùng' ra các phiếu không chọn khách",
         tim("NGƯỜI TIÊU DÙNG") == ["BH241126-0003", "BH241126-0001"])
kiem_tra("tìm không khớp thì ra danh sách rỗng", tim("không có gì") == [])

# ---------------------------------------------------------------- Cơ sở dữ liệu cũng tự chặn trùng mã phiếu
try:
    chay_sql(
        "INSERT INTO phieu_ban (ma_phieu, ngay_gio, trang_thai, khach_hang_id, ghi_chu) VALUES (?, ?, 'dat_hang', NULL, '')",
        ("BH241126-0001", "2026-11-24 12:00:00"),
    )
    da_chan = False
except sqlite3.IntegrityError:
    da_chan = True
kiem_tra("cơ sở dữ liệu cũng tự chặn hai phiếu trùng mã phiếu", da_chan)

print("\nTất cả kiểm thử đều đạt.")
"""Kiểm thử các bảng giá. Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy:  python kiem_thu_bang_gia.py"""
import tempfile
from datetime import datetime
from pathlib import Path

# Trỏ cơ sở dữ liệu sang file tạm TRƯỚC khi dùng bất kỳ hàm nào khác
from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, DonViChuyenDoi, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu
from nghiep_vu.bang_gia import (
    BangGia, doc_cac_bang_gia, doc_bang_gia, luu_bang_gia_moi, luu_sua_bang_gia, xoa_bang_gia,
    dat_gia_don_vi, them_san_pham_vao_bang_gia, bot_san_pham_khoi_bang_gia, doc_noi_dung_bang_gia,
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


def tat_ca():
    """Danh sách (id, tên, có phải mặc định không) của mọi bảng giá."""
    ket_noi = mo_ket_noi()
    ket_qua = [(b.id, b.ten_bang_gia, b.la_mac_dinh) for b in doc_cac_bang_gia(ket_noi)]
    ket_noi.close()
    return ket_qua


def ten_cua(bang_gia_id):
    """Tên hiện tại của một bảng giá, đọc từ cơ sở dữ liệu."""
    ket_noi = mo_ket_noi()
    bang_gia = doc_bang_gia(ket_noi, bang_gia_id)
    ket_noi.close()
    return bang_gia.ten_bang_gia if bang_gia else None


def dem_dong_gia():
    """Số dòng giá đang có trong mọi bảng giá."""
    ket_noi = mo_ket_noi()
    so_dong = ket_noi.execute("SELECT COUNT(*) FROM bang_gia_dong").fetchone()[0]
    ket_noi.close()
    return so_dong


# ---------------------------------------------------------------- Hai bảng mặc định
tao_bang()
kiem_tra("có sẵn 2 bảng mặc định: niêm yết rồi bán lẻ",
         tat_ca() == [(1, "Bảng giá niêm yết", True), (2, "Bảng giá bán lẻ", True)])
tao_bang()
kiem_tra("tạo bảng lần nữa không bị tạo trùng", len(tat_ca()) == 2)

# ---------------------------------------------------------------- Thêm bảng giá tự tạo
si = BangGia("  Bảng giá sỉ  ")
luu_bang_gia_moi(si)
kiem_tra("thêm bảng tự tạo: cắt khoảng trắng, id 3, không phải mặc định",
         si.id == 3 and si.ten_bang_gia == "Bảng giá sỉ" and si.la_mac_dinh is False)
kiem_tra("bảng tự tạo xếp sau hai bảng mặc định",
         [x[1] for x in tat_ca()] == ["Bảng giá niêm yết", "Bảng giá bán lẻ", "Bảng giá sỉ"])

phai_bao_loi("thiếu tên thì không lưu được", lambda: luu_bang_gia_moi(BangGia("   ")), "Chưa nhập tên")
phai_bao_loi("trùng tên (không phân biệt hoa thường) thì không lưu được",
             lambda: luu_bang_gia_moi(BangGia("BẢNG GIÁ SỈ")), "Đã có bảng giá")
phai_bao_loi("trùng tên bảng mặc định thì không lưu được",
             lambda: luu_bang_gia_moi(BangGia("bảng giá bán lẻ")), "Đã có bảng giá")
kiem_tra("các lần lỗi không để lại bảng giá nào", len(tat_ca()) == 3)

# ---------------------------------------------------------------- Đổi tên
si.ten_bang_gia = "Bảng giá sỉ lớn"
luu_sua_bang_gia(si)
kiem_tra("đổi tên bảng tự tạo", ten_cua(si.id) == "Bảng giá sỉ lớn")
luu_sua_bang_gia(BangGia("Bảng giá sỉ lớn", id=si.id))
kiem_tra("giữ nguyên tên của chính nó không bị báo trùng", ten_cua(si.id) == "Bảng giá sỉ lớn")

phai_bao_loi("đổi tên bảng mặc định thì báo lỗi",
             lambda: luu_sua_bang_gia(BangGia("Tên khác", id=2)), "mặc định")
kiem_tra("tên bảng mặc định giữ nguyên", ten_cua(2) == "Bảng giá bán lẻ")
phai_bao_loi("đổi sang tên của bảng khác thì báo lỗi",
             lambda: luu_sua_bang_gia(BangGia("Bảng giá niêm yết", id=si.id)), "Đã có bảng giá")
phai_bao_loi("đổi tên bảng không tồn tại thì báo lỗi",
             lambda: luu_sua_bang_gia(BangGia("X", id=999)), "Không tìm thấy")
phai_bao_loi("đổi tên bảng chưa lưu (chưa có id) thì báo lỗi",
             lambda: luu_sua_bang_gia(BangGia("X")), "chưa được lưu")

# ---------------------------------------------------------------- Xóa
san_pham = SanPham("Sản phẩm thử", "cái")
luu_san_pham_moi(san_pham)
ket_noi = mo_ket_noi()
ket_noi.execute(
    "INSERT INTO bang_gia_dong (bang_gia_id, san_pham_id, ten_don_vi, gia) VALUES (?, ?, '', 1000)",
    (si.id, san_pham.id),
)
ket_noi.commit()
ket_noi.close()
kiem_tra("đã có 1 dòng giá trong bảng tự tạo", dem_dong_gia() == 1)

xoa_bang_gia(si.id)
kiem_tra("xóa bảng tự tạo thì xóa luôn các dòng giá của nó", len(tat_ca()) == 2 and dem_dong_gia() == 0)
phai_bao_loi("xóa bảng mặc định thì báo lỗi", lambda: xoa_bang_gia(1), "mặc định")
phai_bao_loi("xóa bảng không tồn tại thì báo lỗi", lambda: xoa_bang_gia(999), "Không tìm thấy")
kiem_tra("hai bảng mặc định vẫn còn nguyên", len(tat_ca()) == 2)

moi = BangGia("Bảng giá mới")
luu_bang_gia_moi(moi)
kiem_tra("id của bảng đã xóa không bị dùng lại (bảng mới có id 4)", moi.id == 4)

# ---------------------------------------------------------------- Đặt giá cho từng sản phẩm
sp = SanPham("Nước xả Comfort túi", "túi", ["893001"],
             [DonViChuyenDoi("893099", "thùng", 12), DonViChuyenDoi("893088", "lốc", 4)])
luu_san_pham_moi(sp)
BAN_LE = 2


def dong_gia(bang_id, san_pham_id, don_vi):
    """Đọc trực tiếp một dòng giá: trả về (giá, không bán) hoặc None nếu không có dòng."""
    ket_noi = mo_ket_noi()
    dong = ket_noi.execute(
        "SELECT gia, khong_ban FROM bang_gia_dong WHERE bang_gia_id = ? AND san_pham_id = ? AND ten_don_vi = ?",
        (bang_id, san_pham_id, don_vi),
    ).fetchone()
    ket_noi.close()
    return None if dong is None else (dong["gia"], dong["khong_ban"])


def dem_dong(bang_id, san_pham_id):
    """Số dòng giá của một sản phẩm trong một bảng giá."""
    ket_noi = mo_ket_noi()
    so_dong = ket_noi.execute(
        "SELECT COUNT(*) FROM bang_gia_dong WHERE bang_gia_id = ? AND san_pham_id = ?", (bang_id, san_pham_id)
    ).fetchone()[0]
    ket_noi.close()
    return so_dong


dat_gia_don_vi(BAN_LE, sp.id, "", 130000)
kiem_tra("đặt giá đơn vị chính ở bảng mặc định (không cần thêm sản phẩm trước)",
         dong_gia(BAN_LE, sp.id, "") == (130000.0, 0))
dat_gia_don_vi(BAN_LE, sp.id, "THÙNG", 580000)
kiem_tra("đặt giá đơn vị quy đổi, tên đơn vị được chuẩn hóa theo sản phẩm",
         dong_gia(BAN_LE, sp.id, "thùng") == (580000.0, 0))
dat_gia_don_vi(BAN_LE, sp.id, "thùng", "600000")
kiem_tra("đặt lại giá thì cập nhật, không tạo dòng mới",
         dong_gia(BAN_LE, sp.id, "thùng") == (600000.0, 0) and dem_dong(BAN_LE, sp.id) == 2)
dat_gia_don_vi(BAN_LE, sp.id, "lốc", None, khong_ban=True)
kiem_tra("tick không bán thì không có giá", dong_gia(BAN_LE, sp.id, "lốc") == (None, 1))
dat_gia_don_vi(BAN_LE, sp.id, "lốc", None, khong_ban=False)
kiem_tra("bỏ tick không bán và chưa có giá thì không còn dòng", dong_gia(BAN_LE, sp.id, "lốc") is None)
dat_gia_don_vi(BAN_LE, sp.id, "lốc", 0)
kiem_tra("giá bằng 0 vẫn hợp lệ", dong_gia(BAN_LE, sp.id, "lốc") == (0.0, 0))
dat_gia_don_vi(BAN_LE, sp.id, "lốc", None)
kiem_tra("xóa giá của đơn vị quy đổi thì không còn dòng", dong_gia(BAN_LE, sp.id, "lốc") is None)
dat_gia_don_vi(BAN_LE, sp.id, "", None)
kiem_tra("xóa giá đơn vị chính ở bảng mặc định thì không còn dòng", dong_gia(BAN_LE, sp.id, "") is None)

phai_bao_loi("giá âm thì báo lỗi", lambda: dat_gia_don_vi(BAN_LE, sp.id, "", -1), "không được âm")
phai_bao_loi("giá không phải số thì báo lỗi", lambda: dat_gia_don_vi(BAN_LE, sp.id, "", "abc"), "phải là số")
phai_bao_loi("không bán mà vẫn có giá thì báo lỗi",
             lambda: dat_gia_don_vi(BAN_LE, sp.id, "lốc", 1000, khong_ban=True), "không bán")
phai_bao_loi("đơn vị chính không có ô không bán",
             lambda: dat_gia_don_vi(BAN_LE, sp.id, "", None, khong_ban=True), "Đơn vị chính")
phai_bao_loi("đơn vị không thuộc sản phẩm thì báo lỗi",
             lambda: dat_gia_don_vi(BAN_LE, sp.id, "pallet", 1000), "không có đơn vị")
phai_bao_loi("sản phẩm không tồn tại thì báo lỗi",
             lambda: dat_gia_don_vi(BAN_LE, 999, "", 1000), "Không tìm thấy sản phẩm")
phai_bao_loi("bảng giá không tồn tại thì báo lỗi",
             lambda: dat_gia_don_vi(999, sp.id, "", 1000), "Không tìm thấy bảng giá")

# ---------------------------------------------------------------- Thêm, bớt sản phẩm ở bảng tự tạo
phai_bao_loi("bảng tự tạo: chưa thêm sản phẩm thì không đặt giá được",
             lambda: dat_gia_don_vi(moi.id, sp.id, "", 150000), "chưa có trong bảng")
them_san_pham_vao_bang_gia(moi.id, sp.id)
them_san_pham_vao_bang_gia(moi.id, sp.id)
kiem_tra("thêm sản phẩm vào bảng tự tạo: có dòng đơn vị chính chưa giá, thêm hai lần không bị lặp",
         dong_gia(moi.id, sp.id, "") == (None, 0) and dem_dong(moi.id, sp.id) == 1)
dat_gia_don_vi(moi.id, sp.id, "", 150000)
dat_gia_don_vi(moi.id, sp.id, "thùng", 700000)
kiem_tra("đặt giá trong bảng tự tạo",
         dong_gia(moi.id, sp.id, "") == (150000.0, 0) and dong_gia(moi.id, sp.id, "thùng") == (700000.0, 0))
dat_gia_don_vi(moi.id, sp.id, "", None)
kiem_tra("xóa giá đơn vị chính ở bảng tự tạo vẫn giữ dòng (sản phẩm vẫn còn trong bảng)",
         dong_gia(moi.id, sp.id, "") == (None, 0))
phai_bao_loi("bảng mặc định không cần thêm sản phẩm",
             lambda: them_san_pham_vao_bang_gia(BAN_LE, sp.id), "mặc định")
bot_san_pham_khoi_bang_gia(moi.id, sp.id)
kiem_tra("bớt sản phẩm khỏi bảng tự tạo thì xóa mọi dòng giá của nó", dem_dong(moi.id, sp.id) == 0)
phai_bao_loi("bảng mặc định không bớt sản phẩm được",
             lambda: bot_san_pham_khoi_bang_gia(BAN_LE, sp.id), "mặc định")
kiem_tra("giá ở bảng khác không bị ảnh hưởng", dong_gia(BAN_LE, sp.id, "thùng") == (600000.0, 0))

# ---------------------------------------------------------------- Nội dung bảng giá (giá vốn, cảnh báo)
def gan_bang(a, b):
    """Hai số gần bằng nhau (bỏ qua sai số rất nhỏ của số thập phân)."""
    return abs(a - b) < 1e-6


def noi_dung(bang_id):
    """Dữ liệu dựng bảng giá, đọc từ cơ sở dữ liệu."""
    ket_noi = mo_ket_noi()
    try:
        return doc_noi_dung_bang_gia(ket_noi, bang_id)
    finally:
        ket_noi.close()


def dong_cua(noi_dung_bang, san_pham_id):
    """Lấy dòng của một sản phẩm trong dữ liệu dựng bảng."""
    return next(d for d in noi_dung_bang["san_pham"] if d["san_pham_id"] == san_pham_id)


ncc = DoiTac("Công ty ABC", la_nha_cung_cap=True)
luu_doi_tac_moi(ncc)
phieu = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 10, "thùng", 12, 275004)])
luu_phieu_moi(phieu, datetime(2026, 12, 1, 8, 0))

d = dong_cua(noi_dung(BAN_LE), sp.id)
kiem_tra("chưa có phiếu hoàn thành thì chưa có giá vốn và gợi ý", d["gia_von"] is None and d["goi_y"] is None)

doi_trang_thai_phieu(phieu.id, "hoan_thanh", datetime(2026, 12, 1, 9, 0))
nd = noi_dung(BAN_LE)
d = dong_cua(nd, sp.id)
kiem_tra("sau khi hoàn thành: giá vốn 22.917 và có gợi ý nhập gần nhất",
         gan_bang(d["gia_von"], 22917) and d["goi_y"]["ten_nha_cung_cap"] == "Công ty ABC")

thung = next(x for x in d["don_vi_quy_doi"] if x["ten_don_vi"] == "thùng")
loc = next(x for x in d["don_vi_quy_doi"] if x["ten_don_vi"] == "lốc")
kiem_tra("bảng con có đủ 2 đơn vị quy đổi, hệ số 12 và 4", len(d["don_vi_quy_doi"]) == 2
         and thung["he_so_quy_doi"] == 12 and loc["he_so_quy_doi"] == 4)
kiem_tra("giá vốn đơn vị quy đổi = giá vốn x hệ số (thùng 275.004, lốc 91.668)",
         gan_bang(thung["gia_von"], 275004) and gan_bang(loc["gia_von"], 91668))
kiem_tra("thùng đã có giá 600.000, lốc chưa nhập giá, đơn vị chính chưa nhập giá",
         thung["trang_thai"] == "co_gia" and thung["gia"] == 600000
         and loc["trang_thai"] == "chua_nhap_gia" and loc["gia"] is None
         and d["trang_thai"] == "chua_nhap_gia" and d["gia"] is None)
kiem_tra("chưa có giá nào thấp hơn giá vốn", nd["so_dong_lo"] == 0 and d["co_dong_lo"] is False)

dat_gia_don_vi(BAN_LE, sp.id, "", 22000)
nd = noi_dung(BAN_LE)
d = dong_cua(nd, sp.id)
kiem_tra("giá đơn vị chính 22.000 thấp hơn giá vốn 22.917: báo lỗ, đếm 1 dòng",
         d["thap_hon_gia_von"] is True and d["co_dong_lo"] is True and nd["so_dong_lo"] == 1)

dat_gia_don_vi(BAN_LE, sp.id, "", 22917)
nd = noi_dung(BAN_LE)
d = dong_cua(nd, sp.id)
kiem_tra("giá bằng đúng giá vốn thì không báo lỗ", d["thap_hon_gia_von"] is False and nd["so_dong_lo"] == 0)

dat_gia_don_vi(BAN_LE, sp.id, "thùng", 250000)
nd = noi_dung(BAN_LE)
d = dong_cua(nd, sp.id)
kiem_tra("giá thùng 250.000 thấp hơn 275.004: dòng chính không lỗ nhưng được đánh dấu có đơn vị lỗ",
         d["thap_hon_gia_von"] is False and d["co_don_vi_lo"] is True and d["co_dong_lo"] is True
         and nd["so_dong_lo"] == 1)

dat_gia_don_vi(BAN_LE, sp.id, "lốc", None, khong_ban=True)
nd = noi_dung(BAN_LE)
d = dong_cua(nd, sp.id)
loc = next(x for x in d["don_vi_quy_doi"] if x["ten_don_vi"] == "lốc")
kiem_tra("tick không bán: trạng thái không bán, không có giá, không đếm là lỗ",
         loc["trang_thai"] == "khong_ban" and loc["gia"] is None and loc["thap_hon_gia_von"] is False
         and nd["so_dong_lo"] == 1)
dat_gia_don_vi(BAN_LE, sp.id, "thùng", 600000)

# Sản phẩm chưa từng nhập hàng thì không có giá vốn nên không bao giờ báo lỗ
dat_gia_don_vi(BAN_LE, san_pham.id, "", 1)
nd = noi_dung(BAN_LE)
d2 = dong_cua(nd, san_pham.id)
kiem_tra("sản phẩm chưa nhập hàng: không có giá vốn, giá 1 đồng cũng không báo lỗ",
         d2["gia_von"] is None and d2["thap_hon_gia_von"] is False and nd["so_dong_lo"] == 0)
kiem_tra("bảng mặc định hiện mọi sản phẩm, xếp theo tên",
         [x["san_pham_id"] for x in nd["san_pham"]] == [sp.id, san_pham.id])

# Bảng tự tạo
nd_moi = noi_dung(moi.id)
kiem_tra("bảng tự tạo mới chưa có sản phẩm nào", nd_moi["san_pham"] == [] and nd_moi["bang_gia"]["la_mac_dinh"] is False)
them_san_pham_vao_bang_gia(moi.id, sp.id)
nd_moi = noi_dung(moi.id)
kiem_tra("thêm sản phẩm vào bảng tự tạo thì chỉ hiện sản phẩm đó, giá chưa nhập",
         [x["san_pham_id"] for x in nd_moi["san_pham"]] == [sp.id]
         and nd_moi["san_pham"][0]["gia"] is None and nd_moi["san_pham"][0]["trang_thai"] == "chua_nhap_gia")
phai_bao_loi("bảng giá không tồn tại thì báo lỗi", lambda: noi_dung(999), "Không tìm thấy bảng giá")

print("\nTất cả kiểm thử đều đạt.")
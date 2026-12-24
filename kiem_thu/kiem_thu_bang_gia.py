"""Kiểm thử các bảng giá. Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_bang_gia"""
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
    tinh_gia_hang_loat, ap_dung_tinh_gia,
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

# ---------------------------------------------------------------- Tính giá hàng loạt
NIEM_YET = 1
# Sản phẩm mới: giá vốn 10.000/chai (nhập 10 chai x 10.000), thùng 6 chai nên giá vốn thùng 60.000
spt = SanPham("Sản phẩm tính giá", "chai", ["777001"], [DonViChuyenDoi("777099", "thùng", 6)])
luu_san_pham_moi(spt)
phieu_tg = PhieuNhap(ncc.id, [DongPhieuNhap(spt.id, 10, "chai", 1, 10000)])
luu_phieu_moi(phieu_tg, datetime(2026, 12, 2, 8, 0))
doi_trang_thai_phieu(phieu_tg.id, "hoan_thanh", datetime(2026, 12, 2, 9, 0))


def xem_truoc(bang_id, **tham_so):
    """Tính trước giá mới (không ghi gì vào cơ sở dữ liệu)."""
    ket_noi = mo_ket_noi()
    try:
        return tinh_gia_hang_loat(ket_noi, bang_id, **tham_so)
    finally:
        ket_noi.close()


def dong_tinh(ket_qua, san_pham_id, don_vi=""):
    """Lấy dòng kết quả của một sản phẩm và một đơn vị."""
    return next(
        d for d in ket_qua["cac_dong"] if d["san_pham_id"] == san_pham_id and d["ten_don_vi"] == don_vi
    )


def tham_so_goc(**thay_doi):
    """Bộ lựa chọn mặc định (giá vốn + 10%) để mỗi kiểm thử chỉ đổi phần cần thử."""
    tham_so = dict(co_so="gia_von", phep_tinh="cong", kieu_so="phan_tram", gia_tri=10)
    tham_so.update(thay_doi)
    return tham_so


def tinh_gia_moi(**thay_doi):
    """Giá mới của đơn vị chính của sản phẩm tính giá theo lựa chọn đã cho."""
    ket_qua = xem_truoc(BAN_LE, san_pham_ids=[spt.id], **tham_so_goc(**thay_doi))
    return dong_tinh(ket_qua, spt.id)["gia_moi"]


kq = xem_truoc(BAN_LE, san_pham_ids=[spt.id], **tham_so_goc(gia_tri=20))
d = dong_tinh(kq, spt.id)
kiem_tra("giá vốn + 20%: 10.000 thành 12.000, chưa có giá cũ",
         gan_bang(d["gia_moi"], 12000) and d["gia_cu"] is None and d["bo_qua"] is None)
kiem_tra("tổng kết: 1 dòng sẽ đổi, không bỏ qua dòng nào",
         kq["tong"]["so_dong_doi"] == 1 and kq["tong"]["so_dong_bo_qua"] == 0)
kiem_tra("xem trước không ghi gì vào bảng giá", dong_gia(BAN_LE, spt.id, "") is None)

kiem_tra("giá vốn + 5.000 = 15.000",
         gan_bang(tinh_gia_moi(phep_tinh="cong", kieu_so="gia_tri", gia_tri=5000), 15000))
kiem_tra("giá vốn − 10% = 9.000",
         gan_bang(tinh_gia_moi(phep_tinh="tru", kieu_so="phan_tram", gia_tri=10), 9000))
kiem_tra("giá vốn − 2.000 = 8.000",
         gan_bang(tinh_gia_moi(phep_tinh="tru", kieu_so="gia_tri", gia_tri=2000), 8000))
kiem_tra("giá vốn × 1,5 = 15.000",
         gan_bang(tinh_gia_moi(phep_tinh="nhan", kieu_so="he_so", gia_tri=1.5), 15000))
kiem_tra("làm tròn đến 1.000: 11.500 lên 12.000 (từ một nửa trở lên thì làm tròn lên)",
         gan_bang(tinh_gia_moi(gia_tri=15, lam_tron=1000), 12000))
kiem_tra("làm tròn đến 100: 11.500 giữ nguyên",
         gan_bang(tinh_gia_moi(gia_tri=15, lam_tron=100), 11500))

d = dong_tinh(xem_truoc(BAN_LE, san_pham_ids=[spt.id], **tham_so_goc(gia_tri=10, phep_tinh="tru")), spt.id)
kiem_tra("giá mới 9.000 thấp hơn giá vốn 10.000: có cờ thấp hơn giá vốn", d["thap_hon_gia_von"] is True)
kq = xem_truoc(BAN_LE, san_pham_ids=[spt.id], **tham_so_goc(gia_tri=10, phep_tinh="tru"))
kiem_tra("tổng kết đếm 1 dòng thấp hơn giá vốn", kq["tong"]["so_dong_thap_hon_gia_von"] == 1)

# Cơ sở là giá niêm yết
dat_gia_don_vi(NIEM_YET, spt.id, "", 38242)
dat_gia_don_vi(NIEM_YET, spt.id, "thùng", 100000)
kq = xem_truoc(BAN_LE, san_pham_ids=[spt.id], **tham_so_goc(co_so="niem_yet", phep_tinh="tru", gia_tri=18))
kiem_tra("giá niêm yết 38.242 − 18% = 31.358 (làm tròn đến đồng)",
         gan_bang(dong_tinh(kq, spt.id)["gia_moi"], 31358))

# Đơn vị quy đổi
kq = xem_truoc(BAN_LE, san_pham_ids=[spt.id], **tham_so_goc(gia_tri=20))
kiem_tra("mặc định chỉ tính đơn vị chính (1 dòng)", len(kq["cac_dong"]) == 1)
kq = xem_truoc(BAN_LE, san_pham_ids=[spt.id], ca_don_vi_quy_doi=True, **tham_so_goc(gia_tri=20))
kiem_tra("tick cả đơn vị quy đổi: 2 dòng, thùng = giá vốn thùng 60.000 + 20% = 72.000",
         len(kq["cac_dong"]) == 2 and gan_bang(dong_tinh(kq, spt.id, "thùng")["gia_moi"], 72000))
kq = xem_truoc(BAN_LE, san_pham_ids=[spt.id], ca_don_vi_quy_doi=True,
               **tham_so_goc(co_so="niem_yet", phep_tinh="tru", gia_tri=18))
kiem_tra("cơ sở niêm yết của thùng: 100.000 − 18% = 82.000",
         gan_bang(dong_tinh(kq, spt.id, "thùng")["gia_moi"], 82000))

# Các dòng bị bỏ qua
kq = xem_truoc(BAN_LE, san_pham_ids=[san_pham.id], **tham_so_goc())
d = dong_tinh(kq, san_pham.id)
kiem_tra("sản phẩm chưa có giá vốn thì bỏ qua và ghi lý do",
         d["gia_moi"] is None and "giá vốn" in d["bo_qua"] and kq["tong"]["so_dong_bo_qua"] == 1)
kq = xem_truoc(BAN_LE, san_pham_ids=[sp.id], ca_don_vi_quy_doi=True, **tham_so_goc(co_so="niem_yet"))
d = dong_tinh(kq, sp.id)
kiem_tra("chưa có giá niêm yết thì bỏ qua và ghi lý do", d["gia_moi"] is None and "niêm yết" in d["bo_qua"])
kq = xem_truoc(BAN_LE, san_pham_ids=[sp.id], ca_don_vi_quy_doi=True, **tham_so_goc())
dong_loc = dong_tinh(kq, sp.id, "lốc")
kiem_tra("đơn vị đã tick không bán thì bỏ qua", dong_loc["gia_moi"] is None and "không bán" in dong_loc["bo_qua"])
d = dong_tinh(xem_truoc(BAN_LE, san_pham_ids=[spt.id],
                        **tham_so_goc(phep_tinh="tru", kieu_so="gia_tri", gia_tri=20000)), spt.id)
kiem_tra("kết quả âm thì bỏ qua và ghi lý do", d["gia_moi"] is None and "âm" in d["bo_qua"])

# Các lựa chọn không hợp lệ
phai_bao_loi("cơ sở không hợp lệ", lambda: xem_truoc(BAN_LE, **tham_so_goc(co_so="abc")), "Cơ sở")
phai_bao_loi("phép tính không hợp lệ", lambda: xem_truoc(BAN_LE, **tham_so_goc(phep_tinh="abc")), "Phép tính")
phai_bao_loi("phép nhân phải nhập hệ số",
             lambda: xem_truoc(BAN_LE, **tham_so_goc(phep_tinh="nhan")), "hệ số")
phai_bao_loi("phép cộng không dùng hệ số",
             lambda: xem_truoc(BAN_LE, **tham_so_goc(kieu_so="he_so")), "hoặc giá trị")
phai_bao_loi("số âm", lambda: xem_truoc(BAN_LE, **tham_so_goc(gia_tri=-5)), "không được âm")
phai_bao_loi("không phải số", lambda: xem_truoc(BAN_LE, **tham_so_goc(gia_tri="abc")), "phải là số")
phai_bao_loi("giảm quá 100%",
             lambda: xem_truoc(BAN_LE, **tham_so_goc(phep_tinh="tru", gia_tri=150)), "100%")
phai_bao_loi("làm tròn không hợp lệ", lambda: xem_truoc(BAN_LE, **tham_so_goc(lam_tron=50)), "Làm tròn")
phai_bao_loi("giá niêm yết làm cơ sở cho chính Bảng giá niêm yết",
             lambda: xem_truoc(NIEM_YET, **tham_so_goc(co_so="niem_yet")), "Bảng giá niêm yết")
phai_bao_loi("bảng giá không tồn tại", lambda: xem_truoc(999, **tham_so_goc()), "Không tìm thấy bảng giá")

# Áp dụng thật
kq = ap_dung_tinh_gia(BAN_LE, san_pham_ids=[spt.id], **tham_so_goc(gia_tri=20))
kiem_tra("áp dụng: ghi giá 12.000 cho đơn vị chính", dong_gia(BAN_LE, spt.id, "") == (12000.0, 0)
         and kq["tong"]["so_dong_doi"] == 1)
kiem_tra("không tick đơn vị quy đổi thì thùng không bị ghi", dong_gia(BAN_LE, spt.id, "thùng") is None)
kq = ap_dung_tinh_gia(BAN_LE, san_pham_ids=[spt.id], ca_don_vi_quy_doi=True, **tham_so_goc(gia_tri=20))
kiem_tra("tick đơn vị quy đổi: thùng được ghi 72.000, đơn vị chính vẫn 12.000",
         dong_gia(BAN_LE, spt.id, "thùng") == (72000.0, 0) and dong_gia(BAN_LE, spt.id, "") == (12000.0, 0))
kiem_tra("áp dụng lần hai: đơn vị chính giữ nguyên, chỉ thùng là mới",
         kq["tong"]["so_dong_doi"] == 1 and kq["tong"]["so_dong_giu_nguyen"] == 1)

ap_dung_tinh_gia(BAN_LE, san_pham_ids=[sp.id], ca_don_vi_quy_doi=True, **tham_so_goc())
kiem_tra("đơn vị không bán không bị ghi giá", dong_gia(BAN_LE, sp.id, "lốc") == (None, 1))
kiem_tra("giá vốn 22.917 + 10% = 25.209 cho đơn vị chính", dong_gia(BAN_LE, sp.id, "") == (25209.0, 0))
kiem_tra("giá thùng cũ 600.000 được ghi đè bằng 275.004 + 10% = 302.504",
         dong_gia(BAN_LE, sp.id, "thùng") == (302504.0, 0))

# Bảng giá tự tạo: chỉ tính cho sản phẩm đã thêm vào bảng
ap_dung_tinh_gia(moi.id, **tham_so_goc())
kiem_tra("bảng tự tạo: ghi cho sản phẩm đã thêm vào, không động đến sản phẩm chưa thêm",
         dong_gia(moi.id, sp.id, "") == (25209.0, 0) and dem_dong(moi.id, spt.id) == 0)
kq = ap_dung_tinh_gia(moi.id, san_pham_ids=[spt.id], **tham_so_goc())
kiem_tra("chọn sản phẩm không có trong bảng tự tạo thì không có dòng nào", kq["cac_dong"] == []
         and dem_dong(moi.id, spt.id) == 0)

print("\nTất cả kiểm thử đều đạt.")
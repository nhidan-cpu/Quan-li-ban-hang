"""Kiểm thử tab Nhân viên của Đối tác (mã NVxxxx, đơn vị, chức danh) và nối dữ liệu cũ.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_nhan_vien"""
import sqlite3
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi, luu_sua_doi_tac, doc_doi_tac, tim_kiem_doi_tac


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


def doc(id_):
    kn = mo_ket_noi()
    try:
        return doc_doi_tac(kn, id_)
    finally:
        kn.close()


tao_bang()

# Chỉ cần tên + tick nội bộ: mã tự tạo NV0001, đơn vị và chức danh để trống
a = DoiTac(ten_doi_tac="Nguyễn Văn A", la_noi_bo=True, tab="nhan_vien")
luu_doi_tac_moi(a)
kiem_tra("mã tự tạo NV0001", a.ma_doi_tac == "NV0001")
kiem_tra("đơn vị, chức danh trống", doc(a.id).don_vi == "" and doc(a.id).chuc_danh == "")

# Đủ trường
b = DoiTac(ten_doi_tac="Trần Thị B", la_noi_bo=True, tab="nhan_vien", so_dien_thoai="0901234567",
           email="b@x.vn", dia_chi="1 Lê Lợi", don_vi="Cửa hàng Quận 1", chuc_danh="ke_toan")
luu_doi_tac_moi(b)
kiem_tra("mã NV0002", b.ma_doi_tac == "NV0002")
d = doc(b.id)
kiem_tra("lưu đủ đơn vị, chức danh, địa chỉ", (d.don_vi, d.chuc_danh, d.dia_chi, d.email) == ("Cửa hàng Quận 1", "ke_toan", "1 Lê Lợi", "b@x.vn"))

# Sửa chức danh
d.chuc_danh = "admin"; d.don_vi = "  Kho chính  "
luu_sua_doi_tac(d)
kiem_tra("sửa chức danh và đơn vị (cắt khoảng trắng)", (doc(b.id).chuc_danh, doc(b.id).don_vi) == ("admin", "Kho chính"))

# Chức danh sai / không phải nội bộ
phai_bao_loi("chức danh không có trong danh sách", lambda: luu_doi_tac_moi(DoiTac(ten_doi_tac="X", la_noi_bo=True, tab="nhan_vien", chuc_danh="giam_doc")), "Chức danh phải chọn")
phai_bao_loi("chức danh cho đối tác không nội bộ", lambda: luu_doi_tac_moi(DoiTac(ten_doi_tac="Y", la_khach_hang=True, chuc_danh="admin")), "Chỉ đối tượng nội bộ")
phai_bao_loi("đơn vị cho đối tác không nội bộ", lambda: luu_doi_tac_moi(DoiTac(ten_doi_tac="Z", la_nha_cung_cap=True, don_vi="Q1")), "Chỉ đối tượng nội bộ")

# Bộ đếm riêng: NCC và KH không bị ảnh hưởng
n = DoiTac(ten_doi_tac="NCC mới", la_nha_cung_cap=True, tab="nha_cung_cap"); luu_doi_tac_moi(n)
k = DoiTac(ten_doi_tac="Khách mới", la_khach_hang=True, tab="khach_hang"); luu_doi_tac_moi(k)
kiem_tra("NCC0001 và KH0001 vẫn đếm riêng", (n.ma_doi_tac, k.ma_doi_tac) == ("NCC0001", "KH0001"))
c = DoiTac(ten_doi_tac="Lê C", la_noi_bo=True, tab="nhan_vien"); luu_doi_tac_moi(c)
kiem_tra("nhân viên kế tiếp NV0003", c.ma_doi_tac == "NV0003")

# Lọc nội bộ
kn = mo_ket_noi()
nv = tim_kiem_doi_tac(kn, la_noi_bo=True)
tat_ca = tim_kiem_doi_tac(kn)
kn.close()
kiem_tra("lọc nội bộ chỉ ra 3 nhân viên", sorted(x.ma_doi_tac for x in nv) == ["NV0001", "NV0002", "NV0003"])
kiem_tra("không lọc thì ra cả 5 đối tác", len(tat_ca) == 5)

# Cơ sở dữ liệu cũ (chưa có cột don_vi, chuc_danh) được nâng cấp, dữ liệu giữ nguyên
duong = Path(tempfile.mkdtemp()) / "cu.db"
kn = sqlite3.connect(duong)
kn.executescript("""
CREATE TABLE doi_tac (id INTEGER PRIMARY KEY AUTOINCREMENT, ma_doi_tac TEXT NOT NULL UNIQUE, ten_doi_tac TEXT NOT NULL,
  ma_so_thue TEXT UNIQUE, dia_chi TEXT NOT NULL DEFAULT '', so_dien_thoai TEXT NOT NULL DEFAULT '', email TEXT NOT NULL DEFAULT '',
  ghi_chu TEXT NOT NULL DEFAULT '', dang_giao_dich INTEGER NOT NULL DEFAULT 1, la_khach_hang INTEGER NOT NULL DEFAULT 0,
  la_nha_cung_cap INTEGER NOT NULL DEFAULT 0, la_noi_bo INTEGER NOT NULL DEFAULT 0, nhom_khach_hang TEXT NOT NULL DEFAULT '');
INSERT INTO doi_tac (ma_doi_tac, ten_doi_tac, la_khach_hang) VALUES ('KH0009', 'Khách cũ', 1);
""")
kn.commit(); kn.close()
co_so_du_lieu.DUONG_DAN_CSDL = duong
tao_bang()
kn = mo_ket_noi()
cot = [r["name"] for r in kn.execute("PRAGMA table_info(doi_tac)")]
dong = kn.execute("SELECT ten_doi_tac, don_vi, chuc_danh FROM doi_tac").fetchone()
bd = kn.execute("SELECT gia_tri FROM bo_dem WHERE ten = 'ma_nv'").fetchone()
kn.close()
kiem_tra("DB cũ được thêm cột don_vi, chuc_danh", "don_vi" in cot and "chuc_danh" in cot)
kiem_tra("dữ liệu cũ giữ nguyên, đơn vị/chức danh trống", tuple(dong) == ("Khách cũ", "", ""))
kiem_tra("bộ đếm ma_nv có sẵn", bd is not None and bd["gia_tri"] == 0)

print("Tất cả kiểm thử nhân viên đã đạt.")

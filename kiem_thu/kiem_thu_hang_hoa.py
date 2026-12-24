"""Kiểm thử hàng hóa: tính chất, khối lượng, mã đơn vị để trống, thuế suất chọn sẵn, xóa sản phẩm,
và chuyển dữ liệu từ cấu trúc cũ. Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_hang_hoa"""
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path

# Trỏ cơ sở dữ liệu sang file tạm TRƯỚC khi dùng bất kỳ hàm nào khác
from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import (
    SanPham, DonViChuyenDoi, luu_san_pham_moi, luu_sua_san_pham, doc_san_pham, tim_theo_ma,
    tim_kiem_san_pham, xoa_san_pham,
)
from nghiep_vu.bang_gia import dat_gia_don_vi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi
from nghiep_vu.phieu_ban import PhieuBan, DongPhieuBan, luu_phieu_ban_moi, huy_phieu_ban, tim_san_pham_de_ban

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


def doc(san_pham_id):
    """Đọc một sản phẩm từ cơ sở dữ liệu (None nếu không có)."""
    ket_noi = mo_ket_noi()
    try:
        return doc_san_pham(ket_noi, san_pham_id)
    finally:
        ket_noi.close()


def dem(cau_lenh, tham_so=()):
    """Chạy một câu SELECT COUNT(*) và trả về số đếm (chỉ dùng trong kiểm thử)."""
    ket_noi = mo_ket_noi()
    try:
        return ket_noi.execute(cau_lenh, tham_so).fetchone()[0]
    finally:
        ket_noi.close()


tao_bang()

# ---------------------------------------------------------------- Tính chất
sp = SanPham("Nước suối", "chai", ["NS01"])
luu_san_pham_moi(sp)
d = doc(sp.id)
kiem_tra("sản phẩm mới mặc định là Hàng hóa, chưa có khối lượng, chưa chọn thuế",
         d.tinh_chat == "hang_hoa" and d.khoi_luong_gia_tri is None and d.khoi_luong_kg is None
         and d.khoi_luong_don_vi == "" and d.thue_suat == "")
dv_sp = SanPham("Giao hàng tận nơi", "lần", ["DV01"], tinh_chat="dich_vu")
cb_sp = SanPham("Combo quà Tết", "hộp", ["CB01"], tinh_chat="combo")
luu_san_pham_moi(dv_sp)
luu_san_pham_moi(cb_sp)
kiem_tra("lưu và đọc lại được tính chất Dịch vụ và Combo",
         doc(dv_sp.id).tinh_chat == "dich_vu" and doc(cb_sp.id).tinh_chat == "combo")
phai_bao_loi("tính chất ngoài danh sách bị từ chối",
             lambda: luu_san_pham_moi(SanPham("X", "cái", ["X1"], tinh_chat="khac")), "Tính chất")
sp.tinh_chat = "combo"
luu_sua_san_pham(sp)
kiem_tra("sửa tính chất sang Combo", doc(sp.id).tinh_chat == "combo")

# ---------------------------------------------------------------- Khối lượng (quy đổi sang kg)
def luu_kl(gia_tri, don_vi, ma):
    san_pham = SanPham("Hàng " + ma, "cái", [ma], khoi_luong_gia_tri=gia_tri, khoi_luong_don_vi=don_vi)
    luu_san_pham_moi(san_pham)
    return doc(san_pham.id)

d = luu_kl(500, "g", "KL1")
kiem_tra("500 g = 0,5 kg; giữ nguyên giá trị và đơn vị đã nhập",
         d.khoi_luong_kg == 0.5 and d.khoi_luong_gia_tri == 500 and d.khoi_luong_don_vi == "g")
kiem_tra("1,5 kg = 1,5 kg", luu_kl(1.5, "kg", "KL2").khoi_luong_kg == 1.5)
kiem_tra("2 tạ = 200 kg", luu_kl(2, "tạ", "KL3").khoi_luong_kg == 200)
kiem_tra("3 yến = 30 kg; 1 tấn = 1000 kg; 4 lạng = 0,4 kg",
         luu_kl(3, "yến", "KL4").khoi_luong_kg == 30 and luu_kl(1, "tấn", "KL5").khoi_luong_kg == 1000
         and luu_kl(4, "lạng", "KL6").khoi_luong_kg == 0.4)
kiem_tra("250 mg = 0,00025 kg", luu_kl(250, "mg", "KL7").khoi_luong_kg == 0.00025)
kiem_tra("đơn vị gõ hoa hoặc thừa khoảng trắng vẫn nhận (' KG ')", luu_kl(2, " KG ", "KL8").khoi_luong_kg == 2)
kiem_tra("giá trị gửi dưới dạng chữ số vẫn nhận ('0.75' kg)", luu_kl("0.75", "kg", "KL9").khoi_luong_kg == 0.75)
d = luu_kl(None, "kg", "KL10")
kiem_tra("để trống giá trị thì không có khối lượng (đơn vị gửi kèm bị bỏ)",
         d.khoi_luong_kg is None and d.khoi_luong_gia_tri is None and d.khoi_luong_don_vi == "")
kiem_tra("khoi_luong_kg gửi lên bị bỏ qua, luôn tự tính lại",
         luu_san_pham_moi(SanPham("Tự tính", "cái", ["KL11"], khoi_luong_gia_tri=1, khoi_luong_don_vi="kg", khoi_luong_kg=999)) > 0
         and doc(next(s.id for s in tim_kiem_san_pham(mo_ket_noi(), "Tự tính"))).khoi_luong_kg == 1)
phai_bao_loi("có giá trị mà thiếu đơn vị thì báo lỗi",
             lambda: luu_san_pham_moi(SanPham("X", "cái", ["X2"], khoi_luong_gia_tri=5)), "đơn vị khối lượng")
phai_bao_loi("đơn vị khối lượng lạ bị từ chối",
             lambda: luu_san_pham_moi(SanPham("X", "cái", ["X3"], khoi_luong_gia_tri=5, khoi_luong_don_vi="lít")), "đơn vị khối lượng")
phai_bao_loi("khối lượng bằng 0 bị từ chối",
             lambda: luu_san_pham_moi(SanPham("X", "cái", ["X4"], khoi_luong_gia_tri=0, khoi_luong_don_vi="kg")), "lớn hơn 0")
phai_bao_loi("khối lượng âm bị từ chối",
             lambda: luu_san_pham_moi(SanPham("X", "cái", ["X5"], khoi_luong_gia_tri=-1, khoi_luong_don_vi="kg")), "lớn hơn 0")
phai_bao_loi("khối lượng nhập chữ bị từ chối",
             lambda: luu_san_pham_moi(SanPham("X", "cái", ["X6"], khoi_luong_gia_tri="abc", khoi_luong_don_vi="kg")), "phải là số")
kiem_tra("các lần lỗi không để lại sản phẩm nào", dem("SELECT COUNT(*) FROM san_pham WHERE ten_san_pham = 'X'") == 0)

# Sửa khối lượng rồi xóa khối lượng
d = luu_kl(500, "g", "KL12")
d.khoi_luong_gia_tri, d.khoi_luong_don_vi = 2, "kg"
luu_sua_san_pham(d)
kiem_tra("sửa khối lượng sang 2 kg", doc(d.id).khoi_luong_kg == 2 and doc(d.id).khoi_luong_don_vi == "kg")
d.khoi_luong_gia_tri = None
luu_sua_san_pham(d)
kiem_tra("xóa trống khối lượng khi sửa", doc(d.id).khoi_luong_kg is None and doc(d.id).khoi_luong_don_vi == "")

# ---------------------------------------------------------------- Mã đơn vị quy đổi có thể để trống
a = SanPham("Sữa A", "chai", ["SA01"], [DonViChuyenDoi("", "lốc", 4), DonViChuyenDoi("", "thùng", 24)])
b = SanPham("Sữa B", "chai", ["SB01"], [DonViChuyenDoi("", "thùng", 12), DonViChuyenDoi("SB-L", "lốc", 6)])
luu_san_pham_moi(a)
luu_san_pham_moi(b)
da, db = doc(a.id), doc(b.id)
kiem_tra("lưu được đơn vị quy đổi không mã; hai sản phẩm cùng bỏ trống mã không đụng nhau",
         [(x.ma_don_vi, x.ten_don_vi, x.he_so_quy_doi) for x in da.don_vi_chuyen_doi] == [("", "lốc", 4), ("", "thùng", 24)]
         and [x.ma_don_vi for x in db.don_vi_chuyen_doi] == ["", "SB-L"])
kiem_tra("mã trống được lưu là NULL trong cơ sở dữ liệu",
         dem("SELECT COUNT(*) FROM don_vi_chuyen_doi WHERE ma_don_vi IS NULL") == 3)
kiem_tra("quét mã đơn vị có mã vẫn ra đúng đơn vị; quét mã rỗng không khớp gì",
         tim_theo_ma(mo_ket_noi(), "SB-L").ten_don_vi == "lốc" and tim_theo_ma(mo_ket_noi(), "") is None)
kiem_tra("tìm kiếm hàng hóa và tìm để bán vẫn chạy khi có đơn vị không mã",
         len(tim_kiem_san_pham(mo_ket_noi(), "sữa")) == 2 and len(tim_san_pham_de_ban(mo_ket_noi(), "SA01")) == 1)
phai_bao_loi("mã đơn vị có nhập thì vẫn không được trùng sản phẩm khác",
             lambda: luu_san_pham_moi(SanPham("Y", "cái", ["Y1"], [DonViChuyenDoi("SB-L", "lốc", 2)])), "đã được dùng")
phai_bao_loi("mã đơn vị nhập lặp trong cùng sản phẩm vẫn báo lỗi",
             lambda: luu_san_pham_moi(SanPham("Y", "cái", ["Y1"], [DonViChuyenDoi("Z9", "lốc", 2), DonViChuyenDoi("Z9", "thùng", 4)])), "nhập lặp")
phai_bao_loi("không có tên đơn vị thì vẫn báo lỗi (tên mới là bắt buộc)",
             lambda: luu_san_pham_moi(SanPham("Y", "cái", ["Y1"], [DonViChuyenDoi("Z1", "", 2)])), "tên đơn vị")
phai_bao_loi("không mã nên tên đơn vị không được trùng nhau trong cùng sản phẩm",
             lambda: luu_san_pham_moi(SanPham("Y", "cái", ["Y1"], [DonViChuyenDoi("", "thùng", 2), DonViChuyenDoi("", "Thùng", 4)])), "nhập lặp")
phai_bao_loi("tên đơn vị quy đổi không được trùng đơn vị chính",
             lambda: luu_san_pham_moi(SanPham("Y", "cái", ["Y1"], [DonViChuyenDoi("", "Cái", 2)])), "nhập lặp")
# Sửa sản phẩm: bỏ mã của một đơn vị, giữ nguyên các đơn vị khác
b.don_vi_chuyen_doi[1].ma_don_vi = ""
luu_sua_san_pham(b)
kiem_tra("sửa: xóa trống mã đơn vị đang có", [x.ma_don_vi for x in doc(b.id).don_vi_chuyen_doi] == ["", ""])
kiem_tra("mã đã bỏ thì quét không ra nữa và dùng lại được cho sản phẩm khác",
         tim_theo_ma(mo_ket_noi(), "SB-L") is None
         and luu_san_pham_moi(SanPham("Dùng lại mã", "cái", ["DL1"], [DonViChuyenDoi("SB-L", "lốc", 2)])) > 0)

# ---------------------------------------------------------------- Thuế suất chọn sẵn
for nhap, mong_doi in [("5%", "5%"), ("8%", "8%"), ("10%", "10%"), ("KCT", "KCT"), ("KKKNT", "KKKNT"), ("Khác", "Khác"),
                       ("", ""), ("  10 %  ", "10%"), ("kct", "KCT"), ("kkknt", "KKKNT"), ("khac", "Khác"), ("8", "8%")]:
    san_pham = SanPham("Thuế " + repr(nhap), "cái", thue_suat=nhap)
    luu_san_pham_moi(san_pham)
    kiem_tra(f"thuế suất {nhap!r} lưu thành {mong_doi!r}", doc(san_pham.id).thue_suat == mong_doi)
for sai in ["12%", "abc", "0%", "10%%"]:
    phai_bao_loi(f"thuế suất {sai!r} bị từ chối", lambda sai=sai: luu_san_pham_moi(SanPham("Thuế sai", "cái", thue_suat=sai)), "Thuế suất")
d = doc(sp.id)
d.thue_suat = "KKKNT"
luu_sua_san_pham(d)
kiem_tra("sửa thuế suất", doc(sp.id).thue_suat == "KKKNT")

# ---------------------------------------------------------------- Xóa sản phẩm
# Sản phẩm sạch: có barcode, đơn vị quy đổi, giá trong bảng giá
sach = SanPham("Sản phẩm sạch", "cái", ["SACH1"], [DonViChuyenDoi("SACH-T", "thùng", 10)])
luu_san_pham_moi(sach)
dat_gia_don_vi(BAN_LE, sach.id, "", 5000)
dat_gia_don_vi(BAN_LE, sach.id, "thùng", 45000)
kiem_tra("trước khi xóa: có barcode, đơn vị, dòng giá",
         dem("SELECT COUNT(*) FROM ma_san_pham WHERE san_pham_id = ?", (sach.id,)) == 1
         and dem("SELECT COUNT(*) FROM bang_gia_dong WHERE san_pham_id = ?", (sach.id,)) == 2)
xoa_san_pham(sach.id)
kiem_tra("xóa sản phẩm chưa phát sinh: biến mất hẳn", doc(sach.id) is None
         and dem("SELECT COUNT(*) FROM san_pham WHERE id = ?", (sach.id,)) == 0)
kiem_tra("xóa luôn barcode, đơn vị quy đổi và dòng giá của nó",
         dem("SELECT COUNT(*) FROM ma_san_pham WHERE san_pham_id = ?", (sach.id,)) == 0
         and dem("SELECT COUNT(*) FROM don_vi_chuyen_doi WHERE san_pham_id = ?", (sach.id,)) == 0
         and dem("SELECT COUNT(*) FROM bang_gia_dong WHERE san_pham_id = ?", (sach.id,)) == 0)
kiem_tra("mã của sản phẩm đã xóa dùng lại được",
         luu_san_pham_moi(SanPham("Dùng mã cũ", "cái", ["SACH1"], [DonViChuyenDoi("SACH-T", "thùng", 10)])) > 0)
phai_bao_loi("xóa sản phẩm không tồn tại thì báo lỗi", lambda: xoa_san_pham(99999), "Không tìm thấy")

# Sản phẩm đã nhập hàng
ncc = DoiTac("Nhà cung cấp thử", la_nha_cung_cap=True, tab="nha_cung_cap")
luu_doi_tac_moi(ncc)
da_nhap = SanPham("Đã nhập", "cái", ["DN1"])
luu_san_pham_moi(da_nhap)
luu_phieu_moi(PhieuNhap(nha_cung_cap_id=ncc.id, cac_dong=[DongPhieuNhap(da_nhap.id, 5, "cái", don_gia=1000)]),
              datetime(2026, 11, 24, 8, 0))
phai_bao_loi("sản phẩm đã có phiếu nhập: không cho xóa, đúng câu thông báo",
             lambda: xoa_san_pham(da_nhap.id), "Không thể xóa dữ liệu đã phát sinh.")
kiem_tra("sau khi bị từ chối, sản phẩm vẫn còn nguyên (kể cả barcode)",
         doc(da_nhap.id) is not None and dem("SELECT COUNT(*) FROM ma_san_pham WHERE san_pham_id = ?", (da_nhap.id,)) == 1)

# Sản phẩm đã bán (kể cả phiếu đã hủy vẫn tính là đã phát sinh)
da_ban = SanPham("Đã bán", "cái", ["DB1"])
luu_san_pham_moi(da_ban)
dat_gia_don_vi(BAN_LE, da_ban.id, "", 7000)
phieu = PhieuBan(cac_dong=[DongPhieuBan(da_ban.id, 1)])
luu_phieu_ban_moi(phieu, datetime(2026, 11, 24, 9, 0))
phai_bao_loi("sản phẩm đã có phiếu bán: không cho xóa", lambda: xoa_san_pham(da_ban.id), "Không thể xóa dữ liệu đã phát sinh.")
huy_phieu_ban(phieu.id)
phai_bao_loi("phiếu bán đã hủy vẫn tính là đã phát sinh", lambda: xoa_san_pham(da_ban.id), "Không thể xóa dữ liệu đã phát sinh.")
kiem_tra("sản phẩm đã bán vẫn còn nguyên sau các lần từ chối", doc(da_ban.id) is not None)

# ---------------------------------------------------------------- Chuyển dữ liệu từ cấu trúc cũ
# Dựng một file dữ liệu theo cấu trúc CŨ (mã đơn vị là khóa chính, sản phẩm chưa có cột mới, thuế suất gõ tự do)
duong_cu = Path(tempfile.mkdtemp()) / "cu.db"
cu = sqlite3.connect(duong_cu)
cu.executescript("""
    CREATE TABLE san_pham (
        id INTEGER PRIMARY KEY AUTOINCREMENT, ten_san_pham TEXT NOT NULL, don_vi_tinh_chinh TEXT NOT NULL,
        dang_ban INTEGER NOT NULL DEFAULT 1, nhan_hang TEXT NOT NULL DEFAULT '', phan_loai TEXT NOT NULL DEFAULT '',
        dinh_muc_ton REAL NOT NULL DEFAULT 0, thue_suat TEXT NOT NULL DEFAULT '');
    CREATE TABLE ma_san_pham (ma TEXT PRIMARY KEY, san_pham_id INTEGER NOT NULL REFERENCES san_pham(id));
    CREATE TABLE don_vi_chuyen_doi (
        ma_don_vi TEXT PRIMARY KEY, san_pham_id INTEGER NOT NULL REFERENCES san_pham(id),
        ten_don_vi TEXT NOT NULL, he_so_quy_doi REAL NOT NULL CHECK (he_so_quy_doi > 0));
    CREATE TABLE bo_dem (ten TEXT PRIMARY KEY, gia_tri INTEGER NOT NULL);
    INSERT INTO san_pham (ten_san_pham, don_vi_tinh_chinh, thue_suat) VALUES
        ('Cũ 1', 'chai', '10'), ('Cũ 2', 'chai', '8%'), ('Cũ 3', 'chai', 'kct'), ('Cũ 4', 'chai', 'thuế đặc biệt'), ('Cũ 5', 'chai', '');
    INSERT INTO ma_san_pham VALUES ('C1', 1), ('C2', 2);
    INSERT INTO don_vi_chuyen_doi VALUES ('C1-T', 1, 'thùng', 12), ('C1-L', 1, 'lốc', 6), ('C2-T', 2, 'thùng', 24);
""")
cu.commit()
cu.close()
co_so_du_lieu.DUONG_DAN_CSDL = duong_cu
tao_bang()
tao_bang()   # chạy lần hai: không được hỏng hay nhân đôi dữ liệu
ket_noi = mo_ket_noi()
cot = {r["name"] for r in ket_noi.execute("PRAGMA table_info(san_pham)")}
kiem_tra("file cũ được thêm cột tính chất và khối lượng",
         {"tinh_chat", "khoi_luong_gia_tri", "khoi_luong_don_vi", "khoi_luong_kg"} <= cot)
cu1, cu2, cu3, cu4, cu5 = (doc_san_pham(ket_noi, i) for i in range(1, 6))
kiem_tra("sản phẩm cũ thành Hàng hóa, chưa có khối lượng",
         all(s.tinh_chat == "hang_hoa" and s.khoi_luong_kg is None for s in (cu1, cu2, cu3, cu4, cu5)))
kiem_tra("thuế suất cũ được đưa về mức chuẩn: 10 -> 10%, 8% giữ, kct -> KCT, chữ lạ -> Khác, trống giữ trống",
         [s.thue_suat for s in (cu1, cu2, cu3, cu4, cu5)] == ["10%", "8%", "KCT", "Khác", ""])
kiem_tra("đơn vị quy đổi cũ giữ nguyên mã, tên, hệ số và thứ tự",
         [(x.ma_don_vi, x.ten_don_vi, x.he_so_quy_doi) for x in cu1.don_vi_chuyen_doi] == [("C1-T", "thùng", 12), ("C1-L", "lốc", 6)]
         and [(x.ma_don_vi, x.ten_don_vi) for x in cu2.don_vi_chuyen_doi] == [("C2-T", "thùng")])
kiem_tra("sau khi chuyển: bảng đơn vị có khóa id, vẫn không nhận mã trùng",
         "id" in {r["name"] for r in ket_noi.execute("PRAGMA table_info(don_vi_chuyen_doi)")})
try:
    ket_noi.execute("INSERT INTO don_vi_chuyen_doi (ma_don_vi, san_pham_id, ten_don_vi, he_so_quy_doi) VALUES ('C1-T', 2, 'x', 1)")
    trung_bi_chan = False
except sqlite3.IntegrityError:
    trung_bi_chan = True
kiem_tra("cơ sở dữ liệu vẫn chặn hai mã đơn vị giống nhau", trung_bi_chan)
ket_noi.execute("INSERT INTO don_vi_chuyen_doi (ma_don_vi, san_pham_id, ten_don_vi, he_so_quy_doi) VALUES (NULL, 2, 'y', 2)")
ket_noi.execute("INSERT INTO don_vi_chuyen_doi (ma_don_vi, san_pham_id, ten_don_vi, he_so_quy_doi) VALUES (NULL, 2, 'z', 3)")
kiem_tra("và cho nhiều đơn vị không mã", True)
ket_noi.close()

print("\nXong: mọi kiểm thử hàng hóa đều đạt.")

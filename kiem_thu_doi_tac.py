"""Kiểm thử đối tác. Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy:  python kiem_thu_doi_tac.py"""
import tempfile
from pathlib import Path

# Trỏ cơ sở dữ liệu sang file tạm TRƯỚC khi dùng bất kỳ hàm nào khác
from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi, luu_sua_doi_tac, doc_doi_tac, tim_kiem_doi_tac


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


def doc_lai(doi_tac_id):
    """Đọc lại một đối tác từ cơ sở dữ liệu."""
    ket_noi = mo_ket_noi()
    doi_tac = doc_doi_tac(ket_noi, doi_tac_id)
    ket_noi.close()
    return doi_tac


def dem():
    """Đếm số đối tác đang có."""
    ket_noi = mo_ket_noi()
    so_dong = ket_noi.execute("SELECT COUNT(*) FROM doi_tac").fetchone()[0]
    ket_noi.close()
    return so_dong


def ten_cua(**bo_loc):
    """Tập hợp tên các đối tác tìm được với bộ lọc đã cho."""
    ket_noi = mo_ket_noi()
    ket_qua = {d.ten_doi_tac for d in tim_kiem_doi_tac(ket_noi, **bo_loc)}
    ket_noi.close()
    return ket_qua


tao_bang()

# ---------------------------------------------------------------- Thêm hồ sơ: mã tự tạo theo tab
ncc1 = DoiTac("Công ty ABC", la_nha_cung_cap=True, tab="nha_cung_cap")
luu_doi_tac_moi(ncc1)
kiem_tra("thêm ở tab nhà cung cấp thì mã là NCC0001", ncc1.ma_doi_tac == "NCC0001")

kh1 = DoiTac("Anh Bình", la_khach_hang=True, tab="khach_hang")
luu_doi_tac_moi(kh1)
kiem_tra("thêm ở tab khách hàng thì mã là KH0001", kh1.ma_doi_tac == "KH0001")
kiem_tra("hai hồ sơ cùng để trống mã số thuế vẫn lưu được", doc_lai(ncc1.id).ma_so_thue == ""
         and doc_lai(kh1.id).ma_so_thue == "")

# Tab nhà cung cấp, tick thêm cả khách hàng và nội bộ: vẫn lấy mã NCC
ca_hai = DoiTac("Công ty Hai Vai", ma_so_thue=" 0300000001 ", la_nha_cung_cap=True,
                la_khach_hang=True, la_noi_bo=True, tab="nha_cung_cap")
luu_doi_tac_moi(ca_hai)
kiem_tra("tab nhà cung cấp, tick thêm khách hàng và nội bộ vẫn lấy mã NCC0002", ca_hai.ma_doi_tac == "NCC0002")
kiem_tra("mã số thuế được cắt khoảng trắng", doc_lai(ca_hai.id).ma_so_thue == "0300000001")

# Tab khách hàng, tick thêm nội bộ: vẫn lấy mã KH
kh_noi_bo = DoiTac("Nhân viên Cường", la_khach_hang=True, la_noi_bo=True, tab="khach_hang")
luu_doi_tac_moi(kh_noi_bo)
kiem_tra("tab khách hàng, tick thêm nội bộ vẫn lấy mã KH0002", kh_noi_bo.ma_doi_tac == "KH0002")

# Tự đặt mã riêng
co_ma_rieng = DoiTac("Có mã riêng", ma_doi_tac="UNI01", la_nha_cung_cap=True)
luu_doi_tac_moi(co_ma_rieng)
kiem_tra("tự đặt mã riêng thì giữ nguyên mã đó", doc_lai(co_ma_rieng.id).ma_doi_tac == "UNI01")

# ---------------------------------------------------------------- Các trường hợp phải báo lỗi
phai_bao_loi("không tick loại nào thì không lưu được",
             lambda: luu_doi_tac_moi(DoiTac("Không loại")),
             "ít nhất một loại")
phai_bao_loi("thiếu tên thì không lưu được",
             lambda: luu_doi_tac_moi(DoiTac("   ", la_khach_hang=True)),
             "Chưa nhập tên")
phai_bao_loi("trùng mã thì không lưu được",
             lambda: luu_doi_tac_moi(DoiTac("Khác", ma_doi_tac="UNI01", la_khach_hang=True)),
             "đã được dùng")
phai_bao_loi("trùng mã số thuế thì không lưu được",
             lambda: luu_doi_tac_moi(DoiTac("Khác", ma_so_thue="0300000001", la_khach_hang=True)),
             "Mã số thuế")
phai_bao_loi("tab không hợp lệ thì không lưu được",
             lambda: luu_doi_tac_moi(DoiTac("Khác", la_khach_hang=True, tab="abc")),
             "Tab không hợp lệ")
kiem_tra("các lần lỗi không để lại hồ sơ nào", dem() == 5)

ncc3 = DoiTac("Công ty Ba", la_nha_cung_cap=True, tab="nha_cung_cap")
luu_doi_tac_moi(ncc3)
kiem_tra("số thứ tự không bị mất sau các lần lỗi (NCC0003)", ncc3.ma_doi_tac == "NCC0003")

# Chỉ tick nội bộ vẫn lưu được (ví dụ chi nhánh)
chi_nhanh = DoiTac("Chi nhánh Q1", la_noi_bo=True, tab="nha_cung_cap")
luu_doi_tac_moi(chi_nhanh)
kiem_tra("chỉ tick nội bộ vẫn lưu được, mã NCC0004", chi_nhanh.ma_doi_tac == "NCC0004")

# ---------------------------------------------------------------- Đọc
kiem_tra("đọc theo id thật", doc_lai(ncc1.id).ten_doi_tac == "Công ty ABC")
kiem_tra("đọc id không tồn tại thì trả về None", doc_lai(999) is None)

# ---------------------------------------------------------------- Sửa
sua = doc_lai(ncc1.id)
sua.ten_doi_tac = "Công ty ABC (mới)"
sua.ma_doi_tac = "ABC01"
sua.ghi_chu = "  Nghỉ trưa 12h-15h  "
sua.la_khach_hang = True
luu_sua_doi_tac(sua)
ket_qua = doc_lai(ncc1.id)
kiem_tra("sửa tên, thay mã, tick thêm khách hàng",
         ket_qua.ten_doi_tac == "Công ty ABC (mới)" and ket_qua.ma_doi_tac == "ABC01" and ket_qua.la_khach_hang)
kiem_tra("ghi chú được cắt khoảng trắng", ket_qua.ghi_chu == "Nghỉ trưa 12h-15h")

# Xóa trắng mã ở tab khách hàng thì tự tạo mã KH
x = doc_lai(kh1.id)
x.ma_doi_tac = ""
x.tab = "khach_hang"
luu_sua_doi_tac(x)
kiem_tra("xóa trắng mã ở tab khách hàng thì tự tạo KH0003", doc_lai(kh1.id).ma_doi_tac == "KH0003")

# Sửa mà giữ nguyên mã và mã số thuế của chính mình thì không bị báo trùng
y = doc_lai(ca_hai.id)
y.ten_doi_tac = "Hai Vai (sửa)"
luu_sua_doi_tac(y)
kiem_tra("giữ nguyên mã và mã số thuế của chính mình thì không báo trùng",
         doc_lai(ca_hai.id).ten_doi_tac == "Hai Vai (sửa)")

# Chuyển sang ngừng giao dịch
w = doc_lai(co_ma_rieng.id)
w.dang_giao_dich = False
luu_sua_doi_tac(w)
kiem_tra("bỏ tick đang giao dịch", doc_lai(co_ma_rieng.id).dang_giao_dich is False)

# Các trường hợp sửa phải báo lỗi
z = doc_lai(kh_noi_bo.id)
z.ma_doi_tac = "ABC01"
phai_bao_loi("sửa sang mã của đối tác khác thì báo lỗi", lambda: luu_sua_doi_tac(z), "đã được dùng")
kiem_tra("sửa bị lỗi thì hồ sơ giữ nguyên như cũ", doc_lai(kh_noi_bo.id).ma_doi_tac == "KH0002")

v = doc_lai(kh_noi_bo.id)
v.la_khach_hang = False
v.la_noi_bo = False
phai_bao_loi("sửa bỏ hết các loại thì báo lỗi", lambda: luu_sua_doi_tac(v), "ít nhất một loại")

phai_bao_loi("sửa id không tồn tại thì báo lỗi",
             lambda: luu_sua_doi_tac(DoiTac("X", la_khach_hang=True, id=999)),
             "Không tìm thấy")
phai_bao_loi("sửa hồ sơ chưa lưu (chưa có id) thì báo lỗi",
             lambda: luu_sua_doi_tac(DoiTac("X", la_khach_hang=True)),
             "chưa được lưu")

# ---------------------------------------------------------------- Tìm kiếm và bộ lọc
# Hiện có 7 đối tác:
#   Công ty ABC (mới): nhà cung cấp + khách hàng      Anh Bình: khách hàng
#   Hai Vai (sửa): cả 3 loại                          Nhân viên Cường: khách hàng + nội bộ
#   Có mã riêng: nhà cung cấp (đã ngừng giao dịch)    Công ty Ba: nhà cung cấp
#   Chi nhánh Q1: chỉ nội bộ
kiem_tra("tìm theo tên (không phân biệt hoa thường)", ten_cua(tu_khoa="abc") == {"Công ty ABC (mới)"})
kiem_tra("tìm theo mã số thuế", ten_cua(tu_khoa="0300000001") == {"Hai Vai (sửa)"})
kiem_tra("tìm theo một phần mã", ten_cua(tu_khoa="kh000") == {"Anh Bình", "Nhân viên Cường"})
kiem_tra("không gõ từ khóa thì lấy tất cả", len(ten_cua()) == 7)

kiem_tra("lọc nhà cung cấp", ten_cua(la_nha_cung_cap=True)
         == {"Công ty ABC (mới)", "Hai Vai (sửa)", "Có mã riêng", "Công ty Ba"})
kiem_tra("lọc khách hàng", ten_cua(la_khach_hang=True)
         == {"Công ty ABC (mới)", "Anh Bình", "Hai Vai (sửa)", "Nhân viên Cường"})
kiem_tra("lọc cả hai thì chỉ lấy đối tác có cả hai vai",
         ten_cua(la_nha_cung_cap=True, la_khach_hang=True) == {"Công ty ABC (mới)", "Hai Vai (sửa)"})
kiem_tra("chỉ lấy đối tác đang giao dịch", len(ten_cua(chi_dang_giao_dich=True)) == 6)
kiem_tra("lọc kết hợp với từ khóa",
         ten_cua(tu_khoa="công ty ba", la_nha_cung_cap=True) == {"Công ty Ba"})

print("\nTất cả kiểm thử đều đạt.")
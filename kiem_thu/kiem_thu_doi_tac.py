"""Kiểm thử đối tác. Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_doi_tac"""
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

# ---------------------------------------------------------------- Mã số thuế, số điện thoại phải là chuỗi số
phai_bao_loi("mã số thuế có chữ bị chặn",
             lambda: luu_doi_tac_moi(DoiTac("X1", ma_so_thue="03A0001", la_khach_hang=True)), "Mã số thuế chỉ được gồm các chữ số")
phai_bao_loi("mã số thuế có dấu gạch bị chặn",
             lambda: luu_doi_tac_moi(DoiTac("X2", ma_so_thue="0300-001", la_khach_hang=True)), "Mã số thuế chỉ được gồm các chữ số")
phai_bao_loi("số điện thoại có chữ bị chặn",
             lambda: luu_doi_tac_moi(DoiTac("X3", so_dien_thoai="09xx", la_khach_hang=True)), "Số điện thoại chỉ được gồm các chữ số")
phai_bao_loi("số điện thoại có dấu cách giữa chừng bị chặn",
             lambda: luu_doi_tac_moi(DoiTac("X4", so_dien_thoai="0901 234", la_khach_hang=True)), "Số điện thoại chỉ được gồm các chữ số")
phai_bao_loi("số điện thoại có dấu + bị chặn",
             lambda: luu_doi_tac_moi(DoiTac("X5", so_dien_thoai="+8490123", la_nha_cung_cap=True)), "Số điện thoại chỉ được gồm các chữ số")
so = DoiTac("Có số điện thoại", so_dien_thoai=" 0901234567 ", ma_so_thue="0311111111", la_khach_hang=True, tab="khach_hang")
luu_doi_tac_moi(so)
kiem_tra("số điện thoại hợp lệ được lưu (cắt khoảng trắng hai đầu)", doc_lai(so.id).so_dien_thoai == "0901234567")
kiem_tra("để trống số điện thoại và mã số thuế vẫn được", doc_lai(ncc1.id).so_dien_thoai == "")
phai_bao_loi("sửa thành số điện thoại sai bị chặn",
             lambda: luu_sua_doi_tac(DoiTac("Có số điện thoại", so_dien_thoai="abc", la_khach_hang=True, id=so.id)),
             "Số điện thoại chỉ được gồm các chữ số")

# ---------------------------------------------------------------- Nhóm khách hàng
nhom = DoiTac("Đại lý Nam", la_khach_hang=True, nhom_khach_hang="dai_ly", tab="khach_hang")
luu_doi_tac_moi(nhom)
kiem_tra("nhóm khách hàng được lưu", doc_lai(nhom.id).nhom_khach_hang == "dai_ly")
kiem_tra("để trống nhóm khách hàng vẫn được", doc_lai(kh1.id).nhom_khach_hang == "")
phai_bao_loi("nhóm khách hàng ngoài danh sách bị chặn",
             lambda: luu_doi_tac_moi(DoiTac("Nhóm lạ", la_khach_hang=True, nhom_khach_hang="vip")),
             "Nhóm khách hàng phải chọn một trong")
phai_bao_loi("nhà cung cấp (không phải khách hàng) không có nhóm khách hàng",
             lambda: luu_doi_tac_moi(DoiTac("NCC có nhóm", la_nha_cung_cap=True, nhom_khach_hang="khach_si")),
             "Chỉ khách hàng mới có nhóm khách hàng")
nhom.nhom_khach_hang = "cua_hang"
luu_sua_doi_tac(nhom)
kiem_tra("sửa được nhóm khách hàng", doc_lai(nhom.id).nhom_khach_hang == "cua_hang")
kiem_tra("công nợ để trống (chưa làm)", doc_lai(nhom.id).cong_no is None)

# ---------------------------------------------------------------- Tổng giao dịch (chỉ tính phiếu đã hoàn thành)
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu
from nghiep_vu.phieu_ban import PhieuBan, DongPhieuBan, luu_phieu_ban_moi

sp = SanPham("Hàng thử", "cái", ["GD001"])
luu_san_pham_moi(sp)


def tong_cua(doi_tac_id):
    ket_noi = mo_ket_noi()
    try:
        return doc_doi_tac(ket_noi, doi_tac_id, kem_tong_giao_dich=True).tong_giao_dich
    finally:
        ket_noi.close()


def tong_trong_danh_sach(doi_tac_id):
    ket_noi = mo_ket_noi()
    try:
        return {d.id: d.tong_giao_dich for d in tim_kiem_doi_tac(ket_noi)}[doi_tac_id]
    finally:
        ket_noi.close()


kiem_tra("chưa có phiếu nào thì tổng giao dịch bằng 0", tong_cua(ncc3.id) == 0 and tong_trong_danh_sach(ncc3.id) == 0)

# Phiếu nhập: 10 x 1.000 = 10.000, chiết khấu tổng 10% -> 9.000
pn = PhieuNhap(ncc3.id, [DongPhieuNhap(sp.id, 10, "cái", 1, 1000)], "phan_tram", 10)
luu_phieu_moi(pn)
kiem_tra("phiếu nhập đang đặt hàng chưa tính vào tổng giao dịch", tong_cua(ncc3.id) == 0)
doi_trang_thai_phieu(pn.id, "hoan_thanh")
kiem_tra("phiếu nhập hoàn thành tính theo thành tiền sau chiết khấu", tong_cua(ncc3.id) == 9000)
kiem_tra("danh sách đối tác cũng có tổng giao dịch", tong_trong_danh_sach(ncc3.id) == 9000)

pn2 = PhieuNhap(ncc3.id, [DongPhieuNhap(sp.id, 1, "cái", 1, 5000)])
luu_phieu_moi(pn2)
doi_trang_thai_phieu(pn2.id, "da_huy")
kiem_tra("phiếu nhập đã hủy không tính", tong_cua(ncc3.id) == 9000)

# Phiếu bán (chưa có chức năng hoàn thành phiếu bán trên giao diện nên đổi trạng thái bằng SQL)
pb = PhieuBan(kh1.id, "thử", cac_dong=[DongPhieuBan(sp.id, 2, don_gia=50000)])
luu_phieu_ban_moi(pb)
kiem_tra("phiếu bán đặt hàng chưa tính", tong_cua(kh1.id) == 0)
ket_noi = mo_ket_noi()
ket_noi.execute("UPDATE phieu_ban SET trang_thai = 'hoan_thanh' WHERE id = ?", (pb.id,))
ket_noi.commit()
ket_noi.close()
kiem_tra("phiếu bán hoàn thành tính vào tổng giao dịch của khách", tong_cua(kh1.id) == 100000)
kiem_tra("tổng giao dịch của đối tác khác không bị lẫn", tong_cua(ncc3.id) == 9000 and tong_cua(nhom.id) == 0)

# ---------------------------------------------------------------- Xóa đối tác (xóa cứng)
from nghiep_vu.doi_tac import xoa_doi_tac

phai_bao_loi("xóa đối tác không tồn tại báo lỗi", lambda: xoa_doi_tac(99999), "Không tìm thấy đối tác cần xóa")
phai_bao_loi("xóa nhà cung cấp đã có phiếu nhập bị chặn", lambda: xoa_doi_tac(ncc3.id),
             "Không thể xóa dữ liệu đã phát sinh.")
phai_bao_loi("xóa khách hàng đã có phiếu bán bị chặn", lambda: xoa_doi_tac(kh1.id),
             "Không thể xóa dữ liệu đã phát sinh.")
kiem_tra("đối tác bị chặn xóa vẫn còn nguyên", doc_lai(ncc3.id) is not None and doc_lai(kh1.id) is not None)

# Phiếu đã hủy vẫn là dữ liệu đã phát sinh
ncc_huy = DoiTac("NCC chỉ có phiếu hủy", la_nha_cung_cap=True)
luu_doi_tac_moi(ncc_huy)
p_huy = PhieuNhap(ncc_huy.id, [DongPhieuNhap(sp.id, 1, "cái", 1, 1000)])
luu_phieu_moi(p_huy)
doi_trang_thai_phieu(p_huy.id, "da_huy")
phai_bao_loi("đối tác chỉ có phiếu đã hủy vẫn không xóa được", lambda: xoa_doi_tac(ncc_huy.id),
             "Không thể xóa dữ liệu đã phát sinh.")

chua_dung = DoiTac("Chưa phát sinh gì", la_khach_hang=True, la_nha_cung_cap=True)
luu_doi_tac_moi(chua_dung)
so_luong_truoc = dem()
xoa_doi_tac(chua_dung.id)
kiem_tra("đối tác chưa phát sinh xóa được (xóa cứng)", doc_lai(chua_dung.id) is None and dem() == so_luong_truoc - 1)
phai_bao_loi("xóa lần hai báo không tìm thấy", lambda: xoa_doi_tac(chua_dung.id), "Không tìm thấy đối tác cần xóa")

print("\nTất cả kiểm thử đều đạt.")

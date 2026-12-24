"""Kiểm thử lưu phiếu nhập. Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_phieu_nhap"""
import tempfile
from datetime import datetime
from pathlib import Path

# Trỏ cơ sở dữ liệu sang file tạm TRƯỚC khi dùng bất kỳ hàm nào khác
from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, DonViChuyenDoi, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi, luu_sua_doi_tac
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doc_phieu, tim_kiem_phieu
from nghiep_vu.phieu_nhap import doi_trang_thai_phieu, luu_sua_phieu
from nghiep_vu.ton_kho import tinh_ton_kho, ton_cua_san_pham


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


def dem(bang):
    """Đếm số dòng của một bảng."""
    ket_noi = mo_ket_noi()
    so_dong = ket_noi.execute(f"SELECT COUNT(*) FROM {bang}").fetchone()[0]
    ket_noi.close()
    return so_dong


# ---------------------------------------------------------------- Dữ liệu mẫu
tao_bang()
ncc = DoiTac("NCC A", la_nha_cung_cap=True)
luu_doi_tac_moi(ncc)
ncc_ngung = DoiTac("NCC Ngừng", la_nha_cung_cap=True, dang_giao_dich=False)
luu_doi_tac_moi(ncc_ngung)
sp = SanPham("Nước xả Comfort túi", "túi", ["893001"], [DonViChuyenDoi("893099", "thùng", 12)])
luu_san_pham_moi(sp)

# ---------------------------------------------------------------- Lưu phiếu thành công
# Cố tình gõ đơn vị sai hoa thường và hệ số sai (999): máy phải sửa lại theo sản phẩm
p1 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 10, "THÙNG", 999, 275004)])
luu_phieu_moi(p1, datetime(2026, 11, 25, 9, 30))
kiem_tra("mã phiếu đầu tiên của ngày", p1.ma_phieu == "NK251126-0001")
kiem_tra("ngày giờ được ghi đúng", p1.ngay_gio == "2026-11-25 09:30:00")
kiem_tra("phiếu mới ở trạng thái đặt hàng", p1.trang_thai == "dat_hang")
kiem_tra("tên đơn vị lấy theo sản phẩm", p1.cac_dong[0].ten_don_vi == "thùng")
kiem_tra("hệ số quy đổi lấy theo sản phẩm (12)", p1.cac_dong[0].he_so_quy_doi == 12)
kiem_tra("tên sản phẩm được điền vào dòng", p1.cac_dong[0].ten_san_pham == "Nước xả Comfort túi")

ket_noi = mo_ket_noi()
cac_dong_db = ket_noi.execute(
    "SELECT * FROM chi_tiet_phieu_nhap WHERE phieu_nhap_id = ?", (p1.id,)
).fetchall()
ket_noi.close()
kiem_tra("ghi đúng 1 dòng hàng vào cơ sở dữ liệu", len(cac_dong_db) == 1)
kiem_tra("dòng lưu hệ số 12 và đơn giá 275004",
         cac_dong_db[0]["he_so_quy_doi"] == 12 and cac_dong_db[0]["don_gia"] == 275004)

# Phiếu thứ hai cùng ngày, có chiết khấu tổng theo số tiền, cố tình truyền trạng thái hoàn thành
p2 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 3, "túi", 1, 100000, 10)], "so_tien", 20000, trang_thai="hoan_thanh")
luu_phieu_moi(p2, datetime(2026, 11, 25, 15, 0))
kiem_tra("phiếu thứ hai cùng ngày có số 0002", p2.ma_phieu == "NK251126-0002")
kiem_tra("phiếu mới luôn là đặt hàng dù truyền hoàn thành", p2.trang_thai == "dat_hang")
ket_noi = mo_ket_noi()
dong_phieu = ket_noi.execute("SELECT * FROM phieu_nhap WHERE id = ?", (p2.id,)).fetchone()
ket_noi.close()
kiem_tra("lưu đúng chiết khấu tổng (số tiền, 20000)",
         dong_phieu["loai_chiet_khau"] == "so_tien" and dong_phieu["gia_tri_chiet_khau"] == 20000)

# Phiếu ngày khác thì số đếm lại từ 0001
p3 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 1, "túi")])
luu_phieu_moi(p3, datetime(2026, 11, 26, 8, 0))
kiem_tra("sang ngày mới thì số đếm lại từ 0001", p3.ma_phieu == "NK261126-0001")

# ---------------------------------------------------------------- Các trường hợp phải báo lỗi
dong_hop_le = DongPhieuNhap(sp.id, 1, "túi")
phai_bao_loi("nhà cung cấp ngừng giao dịch thì không lưu được",
             lambda: luu_phieu_moi(PhieuNhap(ncc_ngung.id, [DongPhieuNhap(sp.id, 1, "túi")])),
             "ngừng giao dịch")
phai_bao_loi("nhà cung cấp không tồn tại thì không lưu được",
             lambda: luu_phieu_moi(PhieuNhap(999, [DongPhieuNhap(sp.id, 1, "túi")])),
             "Không tìm thấy nhà cung cấp")
phai_bao_loi("sản phẩm không tồn tại thì không lưu được",
             lambda: luu_phieu_moi(PhieuNhap(ncc.id, [DongPhieuNhap(999, 1, "túi")])),
             "không tồn tại")
phai_bao_loi("đơn vị không thuộc sản phẩm thì không lưu được",
             lambda: luu_phieu_moi(PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 1, "lốc")])),
             "không có đơn vị")

# Các lần lỗi không được để lại phiếu nào và không được làm mất số thứ tự
kiem_tra("các lần lỗi không để lại phiếu nào", dem("phieu_nhap") == 3)
kiem_tra("các lần lỗi không để lại dòng hàng nào", dem("chi_tiet_phieu_nhap") == 3)
p4 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 1, "túi")])
luu_phieu_moi(p4, datetime(2026, 11, 25, 17, 0))
kiem_tra("số thứ tự không bị mất sau các lần lỗi (0003)", p4.ma_phieu == "NK251126-0003")

# ---------------------------------------------------------------- Đọc phiếu
ket_noi = mo_ket_noi()

doc = doc_phieu(ket_noi, p1.id)
kiem_tra("đọc phiếu: đúng mã phiếu và tên nhà cung cấp",
         doc.ma_phieu == "NK251126-0001" and doc.ten_nha_cung_cap == "NCC A")
kiem_tra("đọc phiếu: có 1 dòng, kèm tên sản phẩm",
         len(doc.cac_dong) == 1 and doc.cac_dong[0].ten_san_pham == "Nước xả Comfort túi")
kiem_tra("tính đúng thành tiền dòng và cộng tiền hàng (2.750.040)",
         doc.cac_dong[0].thanh_tien() == 2750040 and doc.cong_tien_hang() == 2750040)
kiem_tra("số lượng quy ra đơn vị chính là 120", doc.cac_dong[0].so_luong_chinh() == 120)

doc2 = doc_phieu(ket_noi, p2.id)
kiem_tra("phiếu 2: cộng tiền hàng 270.000, chiết khấu 20.000, thành tiền 250.000",
         (doc2.cong_tien_hang(), doc2.chiet_khau_tong(), doc2.thanh_tien()) == (270000, 20000, 250000))
kiem_tra("phiếu không tồn tại thì trả về None", doc_phieu(ket_noi, 999) is None)

# ---------------------------------------------------------------- Tìm kiếm phiếu
kiem_tra("tìm tất cả: phiếu mới nhất xếp trước",
         [x.ma_phieu for x in tim_kiem_phieu(ket_noi)]
         == ["NK261126-0001", "NK251126-0003", "NK251126-0002", "NK251126-0001"])
kiem_tra("tìm theo mã phiếu (không phân biệt hoa thường)",
         [x.ma_phieu for x in tim_kiem_phieu(ket_noi, "nk251126-0002")] == ["NK251126-0002"])
kiem_tra("tìm theo tên nhà cung cấp", len(tim_kiem_phieu(ket_noi, "ncc a")) == 4)
kiem_tra("lọc theo trạng thái",
         len(tim_kiem_phieu(ket_noi, trang_thai="dat_hang")) == 4
         and len(tim_kiem_phieu(ket_noi, trang_thai="hoan_thanh")) == 0)
kiem_tra("từ khóa không khớp thì trả về danh sách rỗng", tim_kiem_phieu(ket_noi, "xyz") == [])

ket_noi.close()

# ---------------------------------------------------------------- Hoàn thành, mở lại, hủy và tồn kho
def ton():
    """Tồn hiện tại của sản phẩm mẫu."""
    ket_noi = mo_ket_noi()
    so_luong = ton_cua_san_pham(ket_noi, sp.id)
    ket_noi.close()
    return so_luong


kiem_tra("chưa có phiếu hoàn thành thì tồn là 0", ton() == 0)

doi_trang_thai_phieu(p1.id, "hoan_thanh")
kiem_tra("hoàn thành phiếu 1 (10 thùng x 12) thì tồn là 120", ton() == 120)
doi_trang_thai_phieu(p2.id, "hoan_thanh")
kiem_tra("hoàn thành thêm phiếu 2 (3 túi) thì tồn là 123", ton() == 123)
doi_trang_thai_phieu(p1.id, "dat_hang")
kiem_tra("mở lại phiếu 1 thì tồn trừ lại còn 3", ton() == 3)
doi_trang_thai_phieu(p3.id, "da_huy")
kiem_tra("hủy phiếu đặt hàng thì tồn không đổi", ton() == 3)

phai_bao_loi("phiếu đã hủy không chuyển trạng thái được nữa",
             lambda: doi_trang_thai_phieu(p3.id, "hoan_thanh"), "không thể chuyển")
phai_bao_loi("phiếu đang hoàn thành thì không hủy trực tiếp được (phải mở lại trước)",
             lambda: doi_trang_thai_phieu(p2.id, "da_huy"), "không thể chuyển")
phai_bao_loi("phiếu đã hoàn thành thì không hoàn thành lần nữa",
             lambda: doi_trang_thai_phieu(p2.id, "hoan_thanh"), "không thể chuyển")
phai_bao_loi("phiếu không tồn tại thì báo lỗi",
             lambda: doi_trang_thai_phieu(999, "hoan_thanh"), "Không tìm thấy")
kiem_tra("các lần báo lỗi không làm tồn thay đổi", ton() == 3)

doi_trang_thai_phieu(p2.id, "dat_hang")
doi_trang_thai_phieu(p1.id, "hoan_thanh")
kiem_tra("mở lại phiếu 2 rồi hoàn thành lại phiếu 1 thì tồn là 120", ton() == 120)

sp_khac = SanPham("Sản phẩm chưa nhập", "chai")
luu_san_pham_moi(sp_khac)
ket_noi = mo_ket_noi()
kiem_tra("sản phẩm chưa có phiếu hoàn thành thì tồn là 0", ton_cua_san_pham(ket_noi, sp_khac.id) == 0)
kiem_tra("bảng tồn chỉ có sản phẩm đã nhập", tinh_ton_kho(ket_noi) == {sp.id: 120})
ket_noi.close()


# ---------------------------------------------------------------- Sửa phiếu
def doc_lai(phieu_id):
    """Đọc lại một phiếu từ cơ sở dữ liệu."""
    ket_noi = mo_ket_noi()
    phieu = doc_phieu(ket_noi, phieu_id)
    ket_noi.close()
    return phieu


# Sửa phiếu 2 (đang đặt hàng): đổi số lượng và đơn giá, thêm một dòng, đổi chiết khấu tổng sang 10%
sua2 = PhieuNhap(
    ncc.id,
    [DongPhieuNhap(sp.id, 5, "túi", 1, 200000), DongPhieuNhap(sp_khac.id, 2, "chai", 1, 5000)],
    "phan_tram", 10, id=p2.id,
)
luu_sua_phieu(sua2)
p2_moi = doc_lai(p2.id)
kiem_tra("sửa phiếu đặt hàng: giờ có 2 dòng", len(p2_moi.cac_dong) == 2)
kiem_tra("sửa phiếu: mã phiếu và ngày giờ giữ nguyên",
         p2_moi.ma_phieu == "NK251126-0002" and p2_moi.ngay_gio == "2026-11-25 15:00:00")
kiem_tra("sửa phiếu: trạng thái vẫn là đặt hàng", p2_moi.trang_thai == "dat_hang")
kiem_tra("sửa phiếu: cộng tiền hàng 1.010.000, chiết khấu 101.000, thành tiền 909.000",
         (p2_moi.cong_tien_hang(), p2_moi.chiet_khau_tong(), p2_moi.thanh_tien()) == (1010000, 101000, 909000))

# Các trường hợp phải báo lỗi
phai_bao_loi("phiếu đã hoàn thành thì không sửa được, cần Mở lại trước",
             lambda: luu_sua_phieu(PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 1, "túi")], id=p1.id)),
             "Mở lại")
phai_bao_loi("phiếu đã hủy thì không sửa được",
             lambda: luu_sua_phieu(PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 1, "túi")], id=p3.id)),
             "đã hủy")
phai_bao_loi("phiếu không tồn tại thì báo lỗi",
             lambda: luu_sua_phieu(PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 1, "túi")], id=999)),
             "Không tìm thấy")
phai_bao_loi("phiếu chưa lưu (chưa có id) thì không sửa được",
             lambda: luu_sua_phieu(PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 1, "túi")])),
             "chưa được lưu")
phai_bao_loi("đổi sang nhà cung cấp đã ngừng giao dịch thì không được",
             lambda: luu_sua_phieu(PhieuNhap(ncc_ngung.id, [DongPhieuNhap(sp.id, 1, "túi")], id=p4.id)),
             "ngừng giao dịch")
phai_bao_loi("sửa có dòng thứ hai dùng đơn vị không có thì báo lỗi",
             lambda: luu_sua_phieu(PhieuNhap(
                 ncc.id, [DongPhieuNhap(sp.id, 9, "túi"), DongPhieuNhap(sp.id, 1, "lốc")], id=p4.id)),
             "không có đơn vị")
p4_sau = doc_lai(p4.id)
kiem_tra("sửa bị lỗi thì phiếu giữ nguyên như cũ",
         len(p4_sau.cac_dong) == 1 and p4_sau.cac_dong[0].so_luong == 1)

# Quy trình đúng khi phiếu hoàn thành bị sai: Mở lại -> Sửa -> Hoàn thành lại
doi_trang_thai_phieu(p1.id, "dat_hang")
luu_sua_phieu(PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 5, "thùng", 12, 275004)], id=p1.id))
kiem_tra("mở lại phiếu 1 thì tồn về 0", ton() == 0)
doi_trang_thai_phieu(p1.id, "hoan_thanh")
kiem_tra("sửa còn 5 thùng rồi hoàn thành lại thì tồn là 60", ton() == 60)

# Nhà cung cấp ngừng giao dịch SAU khi đã lập phiếu: vẫn sửa được phiếu đặt hàng cũ nếu không đổi nhà cung cấp
ncc_b = DoiTac("NCC B", la_nha_cung_cap=True)
luu_doi_tac_moi(ncc_b)
p5 = PhieuNhap(ncc_b.id, [DongPhieuNhap(sp.id, 1, "túi")])
luu_phieu_moi(p5, datetime(2026, 11, 27, 8, 0))
ncc_b.dang_giao_dich = False
luu_sua_doi_tac(ncc_b)
luu_sua_phieu(PhieuNhap(ncc_b.id, [DongPhieuNhap(sp.id, 4, "túi")], id=p5.id))
kiem_tra("nhà cung cấp đã ngừng sau khi lập phiếu thì vẫn sửa được phiếu cũ (không đổi nhà cung cấp)",
         doc_lai(p5.id).cac_dong[0].so_luong == 4)

# ---------------------------------------------------------------- Chỉ đối tác là nhà cung cấp mới lập được phiếu nhập
khach_thuan = DoiTac("Khách thuần", la_khach_hang=True)
luu_doi_tac_moi(khach_thuan)
phai_bao_loi("đối tác không phải nhà cung cấp thì không lập được phiếu nhập",
             lambda: luu_phieu_moi(PhieuNhap(khach_thuan.id, [DongPhieuNhap(sp.id, 1, "túi")])),
             "không phải là nhà cung cấp")

# Đối tác vừa là nhà cung cấp vừa là khách hàng thì lập được phiếu nhập
hai_vai = DoiTac("Đối tác hai vai", la_nha_cung_cap=True, la_khach_hang=True)
luu_doi_tac_moi(hai_vai)
p7 = PhieuNhap(hai_vai.id, [DongPhieuNhap(sp.id, 2, "túi")])
luu_phieu_moi(p7, datetime(2026, 11, 28, 8, 0))
kiem_tra("đối tác vừa là nhà cung cấp vừa là khách hàng thì lập được phiếu nhập",
         doc_lai(p7.id).ten_nha_cung_cap == "Đối tác hai vai")

# Sau khi lập phiếu, đối tác bỏ tick nhà cung cấp: phiếu cũ vẫn sửa được nếu không đổi đối tác
hai_vai.la_nha_cung_cap = False
luu_sua_doi_tac(hai_vai)
luu_sua_phieu(PhieuNhap(hai_vai.id, [DongPhieuNhap(sp.id, 5, "túi")], id=p7.id))
kiem_tra("đối tác bỏ tick nhà cung cấp sau khi lập phiếu thì vẫn sửa được phiếu cũ",
         doc_lai(p7.id).cac_dong[0].so_luong == 5)
phai_bao_loi("nhưng đổi phiếu sang một đối tác không phải nhà cung cấp thì không được",
             lambda: luu_sua_phieu(PhieuNhap(khach_thuan.id, [DongPhieuNhap(sp.id, 5, "túi")], id=p7.id)),
             "không phải là nhà cung cấp")

# ---------------------------------------------------------------- Ngày giờ hoàn thành
def ngay_gio_hoan_thanh(phieu_id):
    """Đọc ngày giờ hoàn thành của một phiếu trực tiếp từ cơ sở dữ liệu."""
    ket_noi = mo_ket_noi()
    gia_tri = ket_noi.execute(
        "SELECT ngay_gio_hoan_thanh FROM phieu_nhap WHERE id = ?", (phieu_id,)
    ).fetchone()[0]
    ket_noi.close()
    return gia_tri

pt = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 1, "túi")])
luu_phieu_moi(pt, datetime(2026, 12, 1, 8, 0))
kiem_tra("phiếu mới chưa có ngày giờ hoàn thành", ngay_gio_hoan_thanh(pt.id) is None)
doi_trang_thai_phieu(pt.id, "hoan_thanh", datetime(2026, 12, 1, 9, 30))
kiem_tra("hoàn thành thì ghi ngày giờ hoàn thành", ngay_gio_hoan_thanh(pt.id) == "2026-12-01 09:30:00")
doi_trang_thai_phieu(pt.id, "dat_hang")
kiem_tra("mở lại thì xóa ngày giờ hoàn thành", ngay_gio_hoan_thanh(pt.id) is None)
doi_trang_thai_phieu(pt.id, "hoan_thanh", datetime(2026, 12, 1, 11, 0))
kiem_tra("hoàn thành lại thì ghi ngày giờ mới", ngay_gio_hoan_thanh(pt.id) == "2026-12-01 11:00:00")

print("\nTất cả kiểm thử đều đạt.")
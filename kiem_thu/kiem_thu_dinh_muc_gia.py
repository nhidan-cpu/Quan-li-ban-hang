"""Kiểm thử bảng định mức giá (mỗi bảng có nhiều công thức theo mức số lượng).
Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_dinh_muc_gia"""
import sqlite3
import tempfile
from pathlib import Path

# Trỏ cơ sở dữ liệu sang file tạm TRƯỚC khi dùng bất kỳ hàm nào khác
from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.dinh_muc_gia import (
    CongThucDinhMuc, DinhMucGia, chon_cong_thuc, doc_cac_nhan_hang_phan_loai, doc_san_pham_cua_phan_loai,
    doc_cac_dinh_muc, doc_mot_dinh_muc, luu_dinh_muc_moi, luu_sua_dinh_muc, xoa_dinh_muc,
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


def doc(ham, *tham_so):
    """Chạy một hàm đọc dữ liệu với một kết nối rồi đóng kết nối."""
    ket_noi = mo_ket_noi()
    try:
        return ham(ket_noi, *tham_so)
    finally:
        ket_noi.close()


def bang_cua_ma(nhan_hang, phan_loai):
    """{mã sản phẩm: id bảng định mức đang chứa nó} của một phân loại."""
    return {s["ma"]: s["bang_dinh_muc_id"] for s in doc(doc_san_pham_cua_phan_loai, nhan_hang, phan_loai)}


def ct(so_luong, phep_tinh="tru", kieu_so="gia_tri", gia_tri=500):
    """Tạo nhanh một công thức (mặc định: trừ 500 giá trị)."""
    return CongThucDinhMuc(so_luong, phep_tinh, kieu_so, gia_tri)


def cac_muc(dinh_muc_id):
    """Danh sách (số lượng, kiểu số, giá trị) các công thức của một bảng, đọc từ cơ sở dữ liệu."""
    b = doc(doc_mot_dinh_muc, dinh_muc_id)
    return [(c["so_luong"], c["kieu_so"], c["gia_tri"]) for c in b["cong_thuc"]]


def dem_cong_thuc(dinh_muc_id):
    """Số dòng công thức của một bảng, đếm trực tiếp trong cơ sở dữ liệu."""
    ket_noi = mo_ket_noi()
    so_dong = ket_noi.execute(
        "SELECT COUNT(*) FROM bang_dinh_muc_cong_thuc WHERE bang_dinh_muc_id = ?", (dinh_muc_id,)
    ).fetchone()[0]
    ket_noi.close()
    return so_dong


# ---------------------------------------------------------------- Dữ liệu mẫu
tao_bang()
NH = "Nước xả COMFORT"
DAY = "Nước xả COMFORT DÂY"
TUI = "Nước xả COMFORT TÚI"
xanh = SanPham("Nước xả COMFORT dây xanh", "dây", ["CDX01"], nhan_hang=NH, phan_loai=DAY)
# Cố ý viết khác hoa thường và có khoảng trắng thừa: phải được gộp chung với phân loại ở trên
hong = SanPham("Nước xả COMFORT dây hồng", "dây", ["CDH01"], nhan_hang="nước xả comfort", phan_loai="  nước xả comfort dây ")
vang = SanPham("Nước xả COMFORT dây vàng", "dây", ["CDV01"], nhan_hang=NH, phan_loai=DAY)
tui = SanPham("Nước xả COMFORT túi", "túi", ["CT01"], nhan_hang=NH, phan_loai=TUI)
khong_nhan = SanPham("Sản phẩm không nhãn hàng", "cái", ["KN01"])
for san_pham in (xanh, hong, vang, tui, khong_nhan):
    luu_san_pham_moi(san_pham)


def dm_tui(**thay_doi):
    """Bảng định mức hợp lệ cho Comfort túi (từ 4 túi, trừ 3.000); mỗi kiểm thử chỉ đổi phần cần thử."""
    tham_so = dict(nhan_hang=NH, phan_loai=TUI, cac_cong_thuc=[ct(4, gia_tri=3000)], san_pham_ids=[tui.id])
    tham_so.update(thay_doi)
    return DinhMucGia(**tham_so)


# ---------------------------------------------------------------- Đọc nhãn hàng, phân loại, sản phẩm
kiem_tra("hai phân loại, cách viết khác hoa thường được gộp, sản phẩm không nhãn hàng bị bỏ",
         [(m["nhan_hang"], m["phan_loai"], m["so_san_pham"]) for m in doc(doc_cac_nhan_hang_phan_loai)]
         == [(NH, DAY, 3), (NH, TUI, 1)])
san_pham_day = doc(doc_san_pham_cua_phan_loai, "nước xả comfort", "NƯỚC XẢ COMFORT DÂY")
kiem_tra("lấy sản phẩm của phân loại không phân biệt hoa thường: 3 sản phẩm, chưa thuộc bảng nào",
         len(san_pham_day) == 3 and all(s["bang_dinh_muc_id"] is None for s in san_pham_day))
kiem_tra("mỗi sản phẩm kèm mã đầu tiên", {s["ma"] for s in san_pham_day} == {"CDX01", "CDH01", "CDV01"})
kiem_tra("phân loại không có sản phẩm hoặc để trống thì trả về danh sách rỗng",
         doc(doc_san_pham_cua_phan_loai, "abc", "xyz") == [] and doc(doc_san_pham_cua_phan_loai, "", DAY) == [])

# ---------------------------------------------------------------- Thêm bảng định mức có nhiều công thức
dm1 = DinhMucGia(NH, DAY, [ct(6, gia_tri=500), ct(12, gia_tri=1000)], [xanh.id, hong.id])
luu_dinh_muc_moi(dm1)
b = doc(doc_mot_dinh_muc, dm1.id)
kiem_tra("thêm bảng định mức: 2 mức (từ 6 trừ 500, từ 12 trừ 1.000), 2 sản phẩm",
         dm1.id == 1 and b["so_san_pham"] == 2 and cac_muc(dm1.id) == [(6, "gia_tri", 500), (12, "gia_tri", 1000)])
kiem_tra("nhãn hàng và phân loại lưu đúng như đã chọn", b["nhan_hang"] == NH and b["phan_loai"] == DAY)

# Mã sản phẩm là khóa: sản phẩm đã có trong bảng khác thì không lưu, báo đúng câu, giữ nguyên dữ liệu
phai_bao_loi("sản phẩm đã có trong bảng định mức khác thì không lưu, báo đúng câu",
             lambda: luu_dinh_muc_moi(DinhMucGia(NH, DAY, [ct(6)], [xanh.id, vang.id])),
             "Mã sản phẩm CDX01 đã tồn tại trong 1 bảng định mức khác.")
kiem_tra("không lưu dở dang: vẫn chỉ có 1 bảng, sản phẩm vàng chưa thuộc bảng nào",
         len(doc(doc_cac_dinh_muc)) == 1 and bang_cua_ma(NH, DAY)["CDV01"] is None)
phai_bao_loi("nhiều mã trùng thì báo đủ các mã",
             lambda: luu_dinh_muc_moi(DinhMucGia(NH, DAY, [ct(6)], [xanh.id, hong.id])), "CDX01, CDH01")

# Bỏ tick sản phẩm trùng thì lưu được; công thức nhập lộn xộn thì được xếp theo số lượng
dm2 = DinhMucGia(NH, DAY, [ct(12, gia_tri=700), ct(6, gia_tri=600)], [vang.id])
luu_dinh_muc_moi(dm2)
kiem_tra("bỏ tick sản phẩm trùng thì lưu thành công (bảng thứ hai cho sản phẩm khác)",
         dm2.id == 2 and len(doc(doc_cac_dinh_muc)) == 2)
kiem_tra("các công thức được xếp theo số lượng tăng dần", cac_muc(dm2.id) == [(6, "gia_tri", 600), (12, "gia_tri", 700)])
kiem_tra("mỗi sản phẩm thuộc đúng bảng của nó", bang_cua_ma(NH, DAY) == {"CDX01": 1, "CDH01": 1, "CDV01": 2})

# ---------------------------------------------------------------- Các trường hợp phải báo lỗi
phai_bao_loi("sản phẩm không thuộc phân loại đã chọn",
             lambda: luu_dinh_muc_moi(dm_tui(phan_loai=DAY)), "không thuộc phân loại")
phai_bao_loi("sản phẩm không tồn tại", lambda: luu_dinh_muc_moi(dm_tui(san_pham_ids=[999])), "Không tìm thấy sản phẩm")
phai_bao_loi("chưa chọn sản phẩm", lambda: luu_dinh_muc_moi(dm_tui(san_pham_ids=[])), "Chưa chọn sản phẩm")
phai_bao_loi("chưa chọn nhãn hàng", lambda: luu_dinh_muc_moi(dm_tui(nhan_hang="")), "Chưa chọn nhãn hàng")
phai_bao_loi("chưa chọn phân loại", lambda: luu_dinh_muc_moi(dm_tui(phan_loai="  ")), "Chưa chọn phân loại")
phai_bao_loi("chưa có công thức nào", lambda: luu_dinh_muc_moi(dm_tui(cac_cong_thuc=[])), "Chưa có công thức")
phai_bao_loi("số lượng bằng 0", lambda: luu_dinh_muc_moi(dm_tui(cac_cong_thuc=[ct(0)])), "lớn hơn 0")
phai_bao_loi("số lượng không phải số", lambda: luu_dinh_muc_moi(dm_tui(cac_cong_thuc=[ct("abc")])), "phải là số")
phai_bao_loi("phép tính không hợp lệ",
             lambda: luu_dinh_muc_moi(dm_tui(cac_cong_thuc=[ct(4, phep_tinh="abc")])), "Phép tính")
phai_bao_loi("phép nhân phải nhập hệ số",
             lambda: luu_dinh_muc_moi(dm_tui(cac_cong_thuc=[ct(4, phep_tinh="nhan")])), "hệ số")
phai_bao_loi("phép trừ không dùng hệ số",
             lambda: luu_dinh_muc_moi(dm_tui(cac_cong_thuc=[ct(4, kieu_so="he_so")])), "hoặc giá trị")
phai_bao_loi("giá trị âm", lambda: luu_dinh_muc_moi(dm_tui(cac_cong_thuc=[ct(4, gia_tri=-1)])), "không được âm")
phai_bao_loi("giảm quá 100%",
             lambda: luu_dinh_muc_moi(dm_tui(cac_cong_thuc=[ct(4, kieu_so="phan_tram", gia_tri=150)])), "100%")
phai_bao_loi("lỗi ở công thức thứ hai thì báo đúng số thứ tự",
             lambda: luu_dinh_muc_moi(dm_tui(cac_cong_thuc=[ct(4), ct(0)])), "Công thức 2")
phai_bao_loi("hai công thức cùng số lượng",
             lambda: luu_dinh_muc_moi(dm_tui(cac_cong_thuc=[ct(6), ct(6, gia_tri=600)])), "cùng số lượng")
kiem_tra("các lần lỗi không để lại bảng nào", len(doc(doc_cac_dinh_muc)) == 2)

dm3 = dm_tui()
luu_dinh_muc_moi(dm3)
kiem_tra("bảng hợp lệ cho Comfort túi (từ 4 túi, trừ 3.000) lưu được", dm3.id == 3 and len(doc(doc_cac_dinh_muc)) == 3)

# ---------------------------------------------------------------- Sửa: thêm, sửa, xóa công thức và sản phẩm
luu_sua_dinh_muc(DinhMucGia(NH, DAY, [ct(12, "tru", "phan_tram", 5)], [xanh.id], id=dm1.id))
b = doc(doc_mot_dinh_muc, dm1.id)
kiem_tra("sửa: thay các công thức bằng một mức (từ 12 trừ 5%) và bỏ bớt một sản phẩm",
         cac_muc(dm1.id) == [(12, "phan_tram", 5)] and b["so_san_pham"] == 1)
kiem_tra("công thức cũ không còn sót lại trong cơ sở dữ liệu", dem_cong_thuc(dm1.id) == 1)
luu_sua_dinh_muc(DinhMucGia(NH, DAY, [ct(6, gia_tri=500), ct(12, "tru", "phan_tram", 5), ct(24, gia_tri=2000)],
                            [xanh.id], id=dm1.id))
kiem_tra("sửa: thêm công thức, giờ có 3 mức xếp theo số lượng", [m[0] for m in cac_muc(dm1.id)] == [6, 12, 24])
luu_sua_dinh_muc(DinhMucGia(NH, DAY, [ct(6, gia_tri=500), ct(24, gia_tri=2000)], [xanh.id], id=dm1.id))
kiem_tra("sửa: xóa bớt công thức, còn 2 mức", [m[0] for m in cac_muc(dm1.id)] == [6, 24] and dem_cong_thuc(dm1.id) == 2)
kiem_tra("sản phẩm bị bỏ khỏi bảng được tự do trở lại", bang_cua_ma(NH, DAY)["CDH01"] is None)
phai_bao_loi("sửa: thêm sản phẩm của bảng khác thì báo trùng",
             lambda: luu_sua_dinh_muc(DinhMucGia(NH, DAY, [ct(6)], [xanh.id, vang.id], id=dm1.id)),
             "Mã sản phẩm CDV01")
kiem_tra("sửa bị lỗi thì bảng giữ nguyên như cũ",
         [m[0] for m in cac_muc(dm1.id)] == [6, 24] and doc(doc_mot_dinh_muc, dm1.id)["so_san_pham"] == 1)
phai_bao_loi("sửa với công thức sai thì báo lỗi và giữ nguyên",
             lambda: luu_sua_dinh_muc(DinhMucGia(NH, DAY, [ct(6), ct(6)], [xanh.id], id=dm1.id)), "cùng số lượng")
kiem_tra("công thức không bị mất sau lần sửa lỗi", dem_cong_thuc(dm1.id) == 2)
luu_sua_dinh_muc(DinhMucGia(NH, DAY, [ct(6, gia_tri=600)], [vang.id, hong.id], id=dm2.id))
kiem_tra("sản phẩm vừa được tự do có thể vào bảng khác", doc(doc_mot_dinh_muc, dm2.id)["so_san_pham"] == 2)
phai_bao_loi("không đổi được phân loại của bảng đã tạo", lambda: luu_sua_dinh_muc(dm_tui(id=dm2.id)), "Không đổi được")
phai_bao_loi("sửa bảng không tồn tại", lambda: luu_sua_dinh_muc(dm_tui(id=999)), "Không tìm thấy bảng định mức")
phai_bao_loi("sửa bảng chưa lưu (chưa có id)", lambda: luu_sua_dinh_muc(dm_tui()), "chưa được lưu")

# ---------------------------------------------------------------- Chọn công thức theo số lượng mua
# Bảng dây xanh hiện có 2 mức: từ 6 trừ 500, từ 24 trừ 2.000
cac = doc(doc_mot_dinh_muc, dm1.id)["cong_thuc"]
kiem_tra("mua 5: chưa đạt mức nào nên không giảm", chon_cong_thuc(cac, 5) is None)
kiem_tra("mua đúng 6: lấy mức 6", chon_cong_thuc(cac, 6)["gia_tri"] == 500)
kiem_tra("mua 23: vẫn mức 6 vì chưa đạt mức 24", chon_cong_thuc(cac, 23)["gia_tri"] == 500)
kiem_tra("mua 24: lấy mức 24 (không cộng dồn với mức 6)", chon_cong_thuc(cac, 24)["gia_tri"] == 2000)
kiem_tra("mua 100: lấy mức cao nhất đã đạt (24)", chon_cong_thuc(cac, 100)["gia_tri"] == 2000)

# ---------------------------------------------------------------- Cơ sở dữ liệu cũng tự chặn trùng
ket_noi = mo_ket_noi()
try:
    ket_noi.execute(
        "INSERT INTO bang_dinh_muc_san_pham (san_pham_id, bang_dinh_muc_id) VALUES (?, ?)", (xanh.id, dm3.id)
    )
    ket_noi.commit()
    da_chan_san_pham = False
except sqlite3.IntegrityError:
    da_chan_san_pham = True
finally:
    ket_noi.close()
kiem_tra("cơ sở dữ liệu cũng tự chặn một sản phẩm nằm trong hai bảng định mức", da_chan_san_pham)

ket_noi = mo_ket_noi()
try:
    ket_noi.execute(
        """INSERT INTO bang_dinh_muc_cong_thuc (bang_dinh_muc_id, so_luong, phep_tinh, kieu_so, gia_tri)
           VALUES (?, 4, 'tru', 'gia_tri', 100)""", (dm3.id,)
    )
    ket_noi.commit()
    da_chan_so_luong = False
except sqlite3.IntegrityError:
    da_chan_so_luong = True
finally:
    ket_noi.close()
kiem_tra("cơ sở dữ liệu cũng tự chặn hai công thức cùng số lượng trong một bảng", da_chan_so_luong)

# ---------------------------------------------------------------- Xóa
xoa_dinh_muc(dm2.id)
kiem_tra("xóa bảng: sản phẩm của nó được tự do, bảng và công thức của nó không còn",
         bang_cua_ma(NH, DAY)["CDV01"] is None and bang_cua_ma(NH, DAY)["CDH01"] is None
         and doc(doc_mot_dinh_muc, dm2.id) is None and dem_cong_thuc(dm2.id) == 0)
kiem_tra("hai bảng còn lại không bị ảnh hưởng", [x["id"] for x in doc(doc_cac_dinh_muc)] == [1, 3])
phai_bao_loi("xóa bảng không tồn tại", lambda: xoa_dinh_muc(999), "Không tìm thấy")

print("\nTất cả kiểm thử đều đạt.")
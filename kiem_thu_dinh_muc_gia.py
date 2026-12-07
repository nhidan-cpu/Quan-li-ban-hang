"""Kiểm thử bảng định mức giá. Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy:  python kiem_thu_dinh_muc_gia.py"""
import sqlite3
import tempfile
from pathlib import Path

# Trỏ cơ sở dữ liệu sang file tạm TRƯỚC khi dùng bất kỳ hàm nào khác
from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.dinh_muc_gia import (
    DinhMucGia, doc_cac_nhan_hang_phan_loai, doc_san_pham_cua_phan_loai, doc_cac_dinh_muc,
    doc_mot_dinh_muc, luu_dinh_muc_moi, luu_sua_dinh_muc, xoa_dinh_muc,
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
    """Bảng định mức hợp lệ cho Comfort túi (4 túi, trừ 3.000); mỗi kiểm thử chỉ đổi phần cần thử."""
    tham_so = dict(nhan_hang=NH, phan_loai=TUI, so_luong=4, phep_tinh="tru", kieu_so="gia_tri",
                   gia_tri=3000, san_pham_ids=[tui.id])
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

# ---------------------------------------------------------------- Thêm bảng định mức
dm1 = DinhMucGia(NH, DAY, 6, "tru", "gia_tri", 500, [xanh.id, hong.id])
luu_dinh_muc_moi(dm1)
b = doc(doc_mot_dinh_muc, dm1.id)
kiem_tra("thêm bảng định mức: 6 dây, trừ 500 giá trị, 2 sản phẩm",
         dm1.id == 1 and b["so_luong"] == 6 and b["phep_tinh"] == "tru" and b["kieu_so"] == "gia_tri"
         and b["gia_tri"] == 500 and b["so_san_pham"] == 2)
kiem_tra("nhãn hàng và phân loại lưu đúng như đã chọn", b["nhan_hang"] == NH and b["phan_loai"] == DAY)

# Mã sản phẩm là khóa: sản phẩm đã có trong bảng khác thì không lưu, báo đúng câu, giữ nguyên dữ liệu
phai_bao_loi("sản phẩm đã có trong bảng định mức khác thì không lưu, báo đúng câu",
             lambda: luu_dinh_muc_moi(DinhMucGia(NH, DAY, 6, "tru", "gia_tri", 600, [xanh.id, vang.id])),
             "Mã sản phẩm CDX01 đã tồn tại trong 1 bảng định mức khác.")
kiem_tra("không lưu dở dang: vẫn chỉ có 1 bảng, sản phẩm vàng vẫn chưa thuộc bảng nào",
         len(doc(doc_cac_dinh_muc)) == 1 and bang_cua_ma(NH, DAY)["CDV01"] is None)
phai_bao_loi("nhiều mã trùng thì báo đủ các mã",
             lambda: luu_dinh_muc_moi(DinhMucGia(NH, DAY, 6, "tru", "gia_tri", 600, [xanh.id, hong.id])),
             "CDX01, CDH01")

# Bỏ tick sản phẩm trùng thì lưu được; cùng phân loại vẫn có thêm bảng cho sản phẩm khác
dm2 = DinhMucGia(NH, DAY, 6, "tru", "gia_tri", 600, [vang.id])
luu_dinh_muc_moi(dm2)
kiem_tra("bỏ tick sản phẩm trùng thì lưu thành công (bảng thứ hai cho sản phẩm khác)",
         dm2.id == 2 and len(doc(doc_cac_dinh_muc)) == 2)
kiem_tra("mỗi sản phẩm thuộc đúng bảng của nó",
         bang_cua_ma(NH, DAY) == {"CDX01": 1, "CDH01": 1, "CDV01": 2})

# ---------------------------------------------------------------- Các trường hợp phải báo lỗi
phai_bao_loi("sản phẩm không thuộc phân loại đã chọn",
             lambda: luu_dinh_muc_moi(dm_tui(phan_loai=DAY)), "không thuộc phân loại")
phai_bao_loi("sản phẩm không tồn tại", lambda: luu_dinh_muc_moi(dm_tui(san_pham_ids=[999])), "Không tìm thấy sản phẩm")
phai_bao_loi("chưa chọn sản phẩm", lambda: luu_dinh_muc_moi(dm_tui(san_pham_ids=[])), "Chưa chọn sản phẩm")
phai_bao_loi("chưa chọn nhãn hàng", lambda: luu_dinh_muc_moi(dm_tui(nhan_hang="")), "Chưa chọn nhãn hàng")
phai_bao_loi("chưa chọn phân loại", lambda: luu_dinh_muc_moi(dm_tui(phan_loai="  ")), "Chưa chọn phân loại")
phai_bao_loi("số lượng bằng 0", lambda: luu_dinh_muc_moi(dm_tui(so_luong=0)), "lớn hơn 0")
phai_bao_loi("số lượng không phải số", lambda: luu_dinh_muc_moi(dm_tui(so_luong="abc")), "phải là số")
phai_bao_loi("phép tính không hợp lệ", lambda: luu_dinh_muc_moi(dm_tui(phep_tinh="abc")), "Phép tính")
phai_bao_loi("phép nhân phải nhập hệ số",
             lambda: luu_dinh_muc_moi(dm_tui(phep_tinh="nhan", kieu_so="gia_tri")), "hệ số")
phai_bao_loi("phép trừ không dùng hệ số", lambda: luu_dinh_muc_moi(dm_tui(kieu_so="he_so")), "hoặc giá trị")
phai_bao_loi("giá trị âm", lambda: luu_dinh_muc_moi(dm_tui(gia_tri=-1)), "không được âm")
phai_bao_loi("giảm quá 100%",
             lambda: luu_dinh_muc_moi(dm_tui(kieu_so="phan_tram", gia_tri=150)), "100%")
kiem_tra("các lần lỗi không để lại bảng nào", len(doc(doc_cac_dinh_muc)) == 2)

dm3 = dm_tui()
luu_dinh_muc_moi(dm3)
kiem_tra("bảng hợp lệ cho Comfort túi (4 túi, trừ 3.000) lưu được", dm3.id == 3 and len(doc(doc_cac_dinh_muc)) == 3)

# ---------------------------------------------------------------- Sửa
luu_sua_dinh_muc(DinhMucGia(NH, DAY, 12, "tru", "phan_tram", 5, [xanh.id], id=dm1.id))
b = doc(doc_mot_dinh_muc, dm1.id)
kiem_tra("sửa: đổi số lượng, công thức và bỏ bớt một sản phẩm (sản phẩm của chính bảng không bị báo trùng)",
         b["so_luong"] == 12 and b["kieu_so"] == "phan_tram" and b["gia_tri"] == 5 and b["so_san_pham"] == 1)
kiem_tra("sản phẩm bị bỏ khỏi bảng được tự do trở lại", bang_cua_ma(NH, DAY)["CDH01"] is None)
phai_bao_loi("sửa: thêm sản phẩm của bảng khác thì báo trùng",
             lambda: luu_sua_dinh_muc(DinhMucGia(NH, DAY, 12, "tru", "phan_tram", 5, [xanh.id, vang.id], id=dm1.id)),
             "Mã sản phẩm CDV01")
b = doc(doc_mot_dinh_muc, dm1.id)
kiem_tra("sửa bị lỗi thì bảng giữ nguyên như cũ", b["so_san_pham"] == 1 and b["so_luong"] == 12)
luu_sua_dinh_muc(DinhMucGia(NH, DAY, 6, "tru", "gia_tri", 600, [vang.id, hong.id], id=dm2.id))
kiem_tra("sản phẩm vừa được tự do có thể vào bảng khác", doc(doc_mot_dinh_muc, dm2.id)["so_san_pham"] == 2)
phai_bao_loi("không đổi được phân loại của bảng đã tạo", lambda: luu_sua_dinh_muc(dm_tui(id=dm2.id)), "Không đổi được")
phai_bao_loi("sửa bảng không tồn tại", lambda: luu_sua_dinh_muc(dm_tui(id=999)), "Không tìm thấy bảng định mức")
phai_bao_loi("sửa bảng chưa lưu (chưa có id)", lambda: luu_sua_dinh_muc(dm_tui()), "chưa được lưu")

# ---------------------------------------------------------------- Cơ sở dữ liệu cũng tự chặn trùng
ket_noi = mo_ket_noi()
try:
    ket_noi.execute(
        "INSERT INTO bang_dinh_muc_san_pham (san_pham_id, bang_dinh_muc_id) VALUES (?, ?)", (xanh.id, dm3.id)
    )
    ket_noi.commit()
    da_chan = False
except sqlite3.IntegrityError:
    da_chan = True
finally:
    ket_noi.close()
kiem_tra("cơ sở dữ liệu cũng tự chặn một sản phẩm nằm trong hai bảng định mức", da_chan)

# ---------------------------------------------------------------- Xóa
xoa_dinh_muc(dm2.id)
kiem_tra("xóa bảng: sản phẩm của nó được tự do, bảng không còn",
         bang_cua_ma(NH, DAY)["CDV01"] is None and bang_cua_ma(NH, DAY)["CDH01"] is None
         and doc(doc_mot_dinh_muc, dm2.id) is None)
kiem_tra("hai bảng còn lại không bị ảnh hưởng", [x["id"] for x in doc(doc_cac_dinh_muc)] == [1, 3])
phai_bao_loi("xóa bảng không tồn tại", lambda: xoa_dinh_muc(999), "Không tìm thấy")

print("\nTất cả kiểm thử đều đạt.")
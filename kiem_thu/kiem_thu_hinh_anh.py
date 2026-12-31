"""Hình ảnh hàng hóa.  Chạy:  python -m kiem_thu.kiem_thu_hinh_anh"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "anh.db"

from nghiep_vu.co_so_du_lieu import tao_bang
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi, xoa_san_pham
from nghiep_vu.hinh_anh import luu_hinh, doc_hinh, xoa_hinh

tao_bang()
sp = SanPham(ten_san_pham="Nước suối", don_vi_tinh_chinh="chai")
luu_san_pham_moi(sp)
anh = b"\xff\xd8\xff" + b"thu"

luu_hinh(sp.id, anh)
assert doc_hinh(sp.id) == anh
print("ĐẠT   lưu rồi đọc lại đúng ảnh")
try:
    luu_hinh(sp.id, b"khong phai anh")
    raise AssertionError("nhận cả file không phải ảnh")
except ValueError:
    print("ĐẠT   từ chối file không phải JPEG")
xoa_hinh(sp.id)
assert doc_hinh(sp.id) is None
luu_hinh(sp.id, anh)
xoa_san_pham(sp.id)
assert doc_hinh(sp.id) is None
print("ĐẠT   xóa ảnh, và xóa sản phẩm thì ảnh mất theo")

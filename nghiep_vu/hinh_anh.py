"""Hình ảnh hàng hóa: mỗi sản phẩm một ảnh JPEG, lưu ngay trong cơ sở dữ liệu nên được sao lưu cùng."""
from nghiep_vu.co_so_du_lieu import mo_ket_noi

TOI_DA = 500 * 1024     # byte; trình duyệt đã thu nhỏ ảnh trước khi gửi nên thường chỉ vài chục KB


def luu_hinh(san_pham_id, du_lieu):
    """Thêm ảnh mới hoặc thay ảnh cũ."""
    if not du_lieu.startswith(b"\xff\xd8\xff"):     # 3 byte đầu của mọi file JPEG
        raise ValueError("File ảnh không hợp lệ.")
    if len(du_lieu) > TOI_DA:
        raise ValueError("Ảnh quá lớn (tối đa 500 KB).")
    ket_noi = mo_ket_noi()
    try:
        if ket_noi.execute("SELECT 1 FROM san_pham WHERE id = ?", (san_pham_id,)).fetchone() is None:
            raise ValueError("Không tìm thấy sản phẩm.")
        ket_noi.execute("INSERT OR REPLACE INTO hinh_san_pham (san_pham_id, du_lieu) VALUES (?, ?)", (san_pham_id, du_lieu))
        ket_noi.commit()
    finally:
        ket_noi.close()


def doc_hinh(san_pham_id):
    """Trả về nội dung ảnh (bytes), chưa có ảnh thì None."""
    ket_noi = mo_ket_noi()
    try:
        dong = ket_noi.execute("SELECT du_lieu FROM hinh_san_pham WHERE san_pham_id = ?", (san_pham_id,)).fetchone()
        return dong["du_lieu"] if dong else None
    finally:
        ket_noi.close()


def xoa_hinh(san_pham_id):
    ket_noi = mo_ket_noi()
    try:
        ket_noi.execute("DELETE FROM hinh_san_pham WHERE san_pham_id = ?", (san_pham_id,))
        ket_noi.commit()
    finally:
        ket_noi.close()

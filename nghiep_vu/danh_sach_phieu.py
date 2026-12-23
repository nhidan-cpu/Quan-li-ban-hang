"""Danh sách phiếu: một nơi xem mọi phiếu phát sinh của toàn hệ thống (hiện gồm phiếu nhập, phiếu bán, phiếu chi và phiếu thu).
Module này chỉ ĐỌC, không lưu thêm dữ liệu: mỗi phiếu vẫn nằm ở bảng của nó (phieu_nhap, phieu_ban), nên
không bao giờ lệch với trang Nhập hàng và trang Bán hàng. Chưa có phiếu nào thì danh sách trống.
Sau này có thêm loại phiếu mới (thu chi, chuyển kho...) thì thêm một hàm đọc rồi đưa vào LOAI_PHIEU."""
from nghiep_vu import phieu_nhap, phieu_ban, phieu_chi, phieu_thu

# Tên hiển thị của các loại phiếu
TEN_LOAI_PHIEU = {"nhap_hang": "Nhập hàng", "ban_le": "Bán lẻ", "phieu_chi": "Phiếu chi", "phieu_thu": "Phiếu thu"}
TEN_TRANG_THAI = {"dat_hang": "Đặt hàng", "hoan_thanh": "Hoàn thành", "da_huy": "Đã hủy"}


def doc_phieu_nhap(ket_noi, tu_khoa, trang_thai):
    """Các phiếu nhập, đổi về dạng chung của danh sách."""
    ket_qua = []
    for phieu in phieu_nhap.tim_kiem_phieu(ket_noi, tu_khoa, trang_thai):
        d = phieu.thanh_dict()
        ket_qua.append({
            "loai": "nhap_hang", "id": d["id"], "ma_phieu": d["ma_phieu"], "ngay_gio": d["ngay_gio"],
            "trang_thai": d["trang_thai"], "doi_tac": d["ten_nha_cung_cap"],
            "so_dong": len(d["cac_dong"]), "thanh_tien": d["thanh_tien"],
            # Tình trạng thanh toán (chỉ phiếu hoàn thành có): để cột "TT thanh toán" và nút "Trả tiền"
            "tt_thanh_toan": d["tt_thanh_toan"], "ten_tt_thanh_toan": d["ten_tt_thanh_toan"],
            "da_tra": d["da_tra"], "con_no": d["con_no"],
        })
    return ket_qua


def doc_phieu_chi(ket_noi, tu_khoa, trang_thai):
    """Các phiếu chi, đổi về dạng chung của danh sách (đối tác là người nhận tiền)."""
    if trang_thai and trang_thai not in phieu_chi.TRANG_THAI:
        return []    # phiếu chi không có trạng thái Đặt hàng
    return [
        {
            "loai": "phieu_chi", "id": p.id, "ma_phieu": p.ma_phieu, "ngay_gio": p.ngay_gio,
            "trang_thai": p.trang_thai, "doi_tac": p.nguoi_nhan_ten, "so_dong": None, "thanh_tien": p.gia_tri,
        }
        for p in phieu_chi.tim_kiem(ket_noi, tu_khoa, trang_thai)
    ]


def doc_phieu_ban(ket_noi, tu_khoa, trang_thai):
    """Các phiếu bán (lẻ và sỉ), đổi về dạng chung của danh sách."""
    ket_qua = []
    for p in phieu_ban.tim_kiem_phieu_ban(ket_noi, tu_khoa, trang_thai):
        ket_qua.append({
            "loai": "ban_le",
            "id": p["id"], "ma_phieu": p["ma_phieu"], "ngay_gio": p["ngay_gio"],
            "trang_thai": p["trang_thai"], "doi_tac": p["ten_khach_hang"],
            "so_dong": p["so_dong"], "thanh_tien": p["tong_thanh_toan"],
            # Tình trạng thu tiền (chỉ phiếu hoàn thành có): để cột "TT thanh toán" và nút "Thu tiền"
            "tt_thanh_toan": p["tt_thanh_toan"], "ten_tt_thanh_toan": p["ten_tt_thanh_toan"],
            "da_tra": p["da_thu"], "con_no": p["con_no"],
        })
    return ket_qua


def doc_phieu_thu(ket_noi, tu_khoa, trang_thai):
    """Các phiếu thu, đổi về dạng chung của danh sách (đối tác là người nộp tiền)."""
    if trang_thai and trang_thai not in phieu_thu.TRANG_THAI:
        return []    # phiếu thu không có trạng thái Đặt hàng
    return [
        {
            "loai": "phieu_thu", "id": p.id, "ma_phieu": p.ma_phieu, "ngay_gio": p.ngay_gio,
            "trang_thai": p.trang_thai, "doi_tac": p.nguoi_nop_ten, "so_dong": None, "thanh_tien": p.gia_tri,
        }
        for p in phieu_thu.tim_kiem(ket_noi, tu_khoa, trang_thai)
    ]


def liet_ke_phieu(ket_noi, tu_khoa="", loai="", trang_thai=""):
    """Mọi phiếu của hệ thống, mới nhất lên trước. loai: nhap_hang, ban_le hoặc trống (tất cả).
    tu_khoa tìm theo mã phiếu và tên đối tác; trang_thai trống là lấy mọi trạng thái."""
    if loai and loai not in TEN_LOAI_PHIEU:
        raise ValueError("Loại phiếu không hợp lệ.")
    if trang_thai and trang_thai not in TEN_TRANG_THAI:
        raise ValueError("Trạng thái phiếu không hợp lệ.")

    danh_sach = []
    if loai in ("", "nhap_hang"):
        danh_sach += doc_phieu_nhap(ket_noi, tu_khoa, trang_thai)
    if loai in ("", "ban_le"):
        danh_sach += [p for p in doc_phieu_ban(ket_noi, tu_khoa, trang_thai) if loai in ("", p["loai"])]

    if loai in ("", "phieu_chi"):
        danh_sach += doc_phieu_chi(ket_noi, tu_khoa, trang_thai)
    if loai in ("", "phieu_thu"):
        danh_sach += doc_phieu_thu(ket_noi, tu_khoa, trang_thai)

    # Thêm tên loại và tên trạng thái để giao diện hiển thị luôn
    for p in danh_sach:
        p["ten_loai"] = TEN_LOAI_PHIEU[p["loai"]]
        p["ten_trang_thai"] = TEN_TRANG_THAI[p["trang_thai"]]
    # Mới nhất trước (ngay_gio có dạng chữ sắp xếp được)
    danh_sach.sort(key=lambda p: (p["ngay_gio"], p["id"]), reverse=True)
    return danh_sach

# Giới hạn phạm vi dữ liệu theo vai trò (nối vào các API có sẵn, không đổi logic nghiệp vụ):
#  1. Ghi người lập phiếu; Nhân viên bán hàng và Thủ kho chỉ thấy/sửa phiếu do chính mình lập.
#  2. Che giá vốn, lợi nhuận, giá trị tồn khỏi vai trò không được xem (chỉ Admin và Kế toán được xem).
import re

from nghiep_vu.co_so_du_lieu import mo_ket_noi

# Vai trò chỉ thấy phiếu của mình
VAI_TRO_CHI_THAY_PHIEU_CUA_MINH = ("ban_hang", "thu_kho")
# Vai trò không được xem giá vốn, lợi nhuận
VAI_TRO_KHONG_XEM_GIA_VON = ("ban_hang", "thu_kho")

# Tiền tố đường dẫn API -> bảng phiếu
BANG_THEO_TIEN_TO = {
    "phieu-ban": "phieu_ban", "phieu-nhap": "phieu_nhap", "phieu-thu": "phieu_thu", "phieu-chi": "phieu_chi",
    "tra-hang": "phieu_tra_hang", "kiem-ke": "phieu_kiem_ke",
}
# Loại phiếu trong "Danh sách phiếu" -> bảng
BANG_THEO_LOAI_DANH_SACH = {"nhap_hang": "phieu_nhap", "ban_le": "phieu_ban", "phieu_chi": "phieu_chi", "phieu_thu": "phieu_thu"}
# Hóa đơn gốc của phiếu trả hàng: loai -> bảng
BANG_THEO_LOAI_TRA_HANG = {"da_ban": "phieu_ban", "da_nhap": "phieu_nhap"}

_MAU_PHIEU_THEO_ID = re.compile(r"^/(phieu-ban|phieu-nhap|phieu-thu|phieu-chi|tra-hang|kiem-ke)/(\d+)(/.*)?$")
_MAU_HOA_DON_TRA_HANG = re.compile(r"^/tra-hang/hoa-don/(da_ban|da_nhap)/(\d+)$")
# API trả về danh sách phiếu (mỗi phần tử có "id")
CAC_API_DANH_SACH = {"/phieu-ban", "/phieu-nhap", "/phieu-thu", "/phieu-chi", "/tra-hang", "/kiem-ke"}
CAC_API_TAO_PHIEU = CAC_API_DANH_SACH     # POST vào chính các đường dẫn này là tạo phiếu mới


def phieu_trong_duong_dan(duong_dan):
    """Nếu đường dẫn là của một phiếu cụ thể (ví dụ /phieu-ban/12/huy) thì trả về (bảng, id); không thì None."""
    khop = _MAU_HOA_DON_TRA_HANG.match(duong_dan)
    if khop:
        return BANG_THEO_LOAI_TRA_HANG[khop.group(1)], int(khop.group(2))
    khop = _MAU_PHIEU_THEO_ID.match(duong_dan)
    if khop:
        return BANG_THEO_TIEN_TO[khop.group(1)], int(khop.group(2))
    return None


def ghi_nguoi_lap(bang, phieu_id, nguoi_dung_id):
    ket_noi = mo_ket_noi()
    try:
        ket_noi.execute(f"UPDATE {bang} SET nguoi_lap_id = ? WHERE id = ? AND nguoi_lap_id IS NULL", (nguoi_dung_id, phieu_id))
        ket_noi.commit()
    finally:
        ket_noi.close()


def ten_nguoi_lap(bang, phieu_id):
    """Tên hiển thị của người lập phiếu; chuỗi rỗng nếu phiếu cũ chưa có người lập."""
    ket_noi = mo_ket_noi()
    try:
        dong = ket_noi.execute(
            f"SELECT n.ten_hien_thi FROM {bang} p JOIN nguoi_dung n ON n.id = p.nguoi_lap_id WHERE p.id = ?", (phieu_id,)).fetchone()
    finally:
        ket_noi.close()
    return dong["ten_hien_thi"] if dong else ""


def la_phieu_cua_toi(bang, phieu_id, nguoi_dung_id):
    """True/False; None nếu không có phiếu này (để API tự báo 404)."""
    ket_noi = mo_ket_noi()
    try:
        dong = ket_noi.execute(f"SELECT nguoi_lap_id FROM {bang} WHERE id = ?", (phieu_id,)).fetchone()
    finally:
        ket_noi.close()
    if dong is None:
        return None
    return dong["nguoi_lap_id"] == nguoi_dung_id


def _id_phieu_cua_toi(bang, nguoi_dung_id):
    ket_noi = mo_ket_noi()
    try:
        return {d["id"] for d in ket_noi.execute(f"SELECT id FROM {bang} WHERE nguoi_lap_id = ?", (nguoi_dung_id,))}
    finally:
        ket_noi.close()


def loc_danh_sach_phieu(duong_dan, du_lieu, nguoi_dung_id, tham_so=None):
    """Giữ lại các phiếu do người này lập trong kết quả của các API danh sách. Trả về dữ liệu đã lọc."""
    if not isinstance(du_lieu, list):
        return du_lieu
    if duong_dan == "/danh-sach-phieu":
        cua_toi = {bang: _id_phieu_cua_toi(bang, nguoi_dung_id) for bang in set(BANG_THEO_LOAI_DANH_SACH.values())}
        return [p for p in du_lieu if p.get("id") in cua_toi.get(BANG_THEO_LOAI_DANH_SACH.get(p.get("loai")), set())]
    if duong_dan == "/tra-hang/hoa-don":
        # Hóa đơn để chọn khi trả hàng: chỉ hóa đơn của mình (loại hóa đơn nằm trong tham số ?loai=)
        bang = BANG_THEO_LOAI_TRA_HANG.get((tham_so or {}).get("loai"))
        cua_toi = _id_phieu_cua_toi(bang, nguoi_dung_id) if bang else set()
        return [p for p in du_lieu if p.get("id") in cua_toi]
    bang = BANG_THEO_TIEN_TO.get(duong_dan.strip("/"))
    if bang is None:
        return du_lieu
    cua_toi = _id_phieu_cua_toi(bang, nguoi_dung_id)
    return [p for p in du_lieu if p.get("id") in cua_toi]


# ---------------------------------------------------------------------------
# Che giá vốn
# ---------------------------------------------------------------------------

# Khóa trong kết quả API -> giá trị thay vào. Thay chứ không xóa, để giao diện không bị lỗi khi thiếu khóa.
_CHE_THANH = {
    "gia_von": None, "gia_von_binh_quan": None, "goi_y": None, "gia_tri_ton": None, "tong_gia_tri_ton": None,
    "gia_tri_lech": None, "tong_gia_tri_lech": None, "thap_hon_gia_von": False, "so_dong_thap_hon_gia_von": 0,
}
# Báo cáo tồn kho: bỏ hẳn các cột này (và dòng tóm tắt "Tổng giá trị tồn")
_COT_GIA_TRI = {"Giá vốn", "Giá trị tồn"}
_TOM_TAT_GIA_TRI = {"Tổng giá trị tồn"}


def che_gia_von(du_lieu):
    if isinstance(du_lieu, dict):
        if isinstance(du_lieu.get("bang"), list) and isinstance(du_lieu.get("tom_tat"), list):
            _che_bao_cao(du_lieu)
        return {khoa: (_CHE_THANH[khoa] if khoa in _CHE_THANH else che_gia_von(gia_tri)) for khoa, gia_tri in du_lieu.items()}
    if isinstance(du_lieu, list):
        return [che_gia_von(phan_tu) for phan_tu in du_lieu]
    return du_lieu


def _che_bao_cao(bao_cao):
    bao_cao["tom_tat"] = [t for t in bao_cao["tom_tat"] if t.get("nhan") not in _TOM_TAT_GIA_TRI]
    for bang in bao_cao["bang"]:
        cot = bang.get("cot")
        if not isinstance(cot, list):
            continue
        bo = {i for i, c in enumerate(cot) if c.get("ten") in _COT_GIA_TRI}
        if bo:
            bang["cot"] = [c for i, c in enumerate(cot) if i not in bo]
            bang["dong"] = [[o for i, o in enumerate(dong) if i not in bo] for dong in bang.get("dong", [])]

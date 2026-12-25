"""Phiếu chi: ghi lại tiền chi ra (trả tiền hàng, chi phí quản lý, tiền nhân công, chi khác).
- Phiếu chi trả tiền hàng có thể gắn với một phiếu nhập đã hoàn thành (phieu_nhap_id). Phiếu nhập được trả nhiều lần;
  số đã trả là tổng các phiếu chi còn hiệu lực (hoàn thành) gắn với phiếu đó, số còn nợ = thành tiền - đã trả.
- Phiếu chi không bị xóa mất dấu: "Xóa" lần đầu là Hủy (chuyển sang Đã hủy); phiếu đã hủy mới xóa hẳn được.
- Người chi (nhân viên) và người nhận (nhà cung cấp): chọn từ danh sách (lưu id) hoặc nhập tay (chỉ lưu tên) hoặc để trống."""
import math
from dataclasses import dataclass
from datetime import datetime

from nghiep_vu.co_so_du_lieu import mo_ket_noi
from nghiep_vu.doi_tac import doc_doi_tac

HANG_MUC = {
    "chi_phi_quan_ly": "Chi phí quản lý doanh nghiệp",
    "tra_tien_hang": "Trả tiền hàng",
    "tra_tien_nhan_cong": "Trả tiền nhân công",
    "chi_khac": "Chi khác",
}
HINH_THUC = {"tien_mat": "Tiền mặt", "chuyen_khoan": "Chuyển khoản"}
TRANG_THAI = {"hoan_thanh": "Hoàn thành", "da_huy": "Đã hủy"}
# "Làm tròn / giảm trừ": phần nhỏ (tối đa ngần này đồng) nhà cung cấp bớt để tất toán phiếu nhập; không vào quỹ
NGUONG_GIAM_TRU = 10000


def tao_ma_phieu(ket_noi):
    """Mã phiếu chi dạng PCxxxx (PC0001, PC0002...), bộ đếm chỉ tăng, không lùi."""
    while True:
        ket_noi.execute("UPDATE bo_dem SET gia_tri = gia_tri + 1 WHERE ten = 'ma_pc'")
        so = ket_noi.execute("SELECT gia_tri FROM bo_dem WHERE ten = 'ma_pc'").fetchone()["gia_tri"]
        ma = f"PC{so:04d}"
        if ket_noi.execute("SELECT 1 FROM phieu_chi WHERE ma_phieu = ?", (ma,)).fetchone() is None:
            return ma


@dataclass
class PhieuChi:
    """Một phiếu chi. Mã phiếu do máy tự tạo; ngày giờ để trống thì lấy giờ hiện tại."""
    hang_muc: str = "chi_khac"
    gia_tri: float = 0
    ngay_gio: str = ""
    dien_giai: str = ""
    hinh_thuc: str = "tien_mat"
    nguoi_chi_id: int = None
    nguoi_chi_ten: str = ""
    nguoi_nhan_id: int = None
    nguoi_nhan_ten: str = ""
    # Phiếu nhập đang được trả tiền (chỉ khi hạng mục là Trả tiền hàng)
    phieu_nhap_id: int = None
    # Làm tròn / giảm trừ: tiền KHÔNG chi nhưng vẫn trừ vào nợ của phiếu nhập (chỉ khi trả nốt để hết nợ, tối đa NGUONG_GIAM_TRU)
    giam_tru: float = 0
    trang_thai: str = "hoan_thanh"
    ma_phieu: str = ""
    id: int = None
    # Chỉ để hiển thị
    ma_phieu_nhap: str = ""

    def kiem_tra(self):
        """Làm sạch và kiểm tra phần không cần đọc cơ sở dữ liệu. Sai thì báo lỗi."""
        if self.hang_muc not in HANG_MUC:
            raise ValueError("Hạng mục chi không hợp lệ.")
        if self.hinh_thuc not in HINH_THUC:
            raise ValueError("Hình thức chi phải là tiền mặt hoặc chuyển khoản.")
        try:
            self.gia_tri = float(self.gia_tri)
        except (TypeError, ValueError):
            raise ValueError("Giá trị phải là số.")
        if not math.isfinite(self.gia_tri) or self.gia_tri <= 0:
            raise ValueError("Giá trị chi phải lớn hơn 0.")
        self.gia_tri = round(self.gia_tri, 2)
        try:
            self.giam_tru = round(float(self.giam_tru or 0), 2)
        except (TypeError, ValueError):
            raise ValueError("Giá trị làm tròn / giảm trừ phải là số.")
        if not math.isfinite(self.giam_tru) or self.giam_tru < 0:
            raise ValueError("Giá trị làm tròn / giảm trừ không được âm.")
        if self.giam_tru > NGUONG_GIAM_TRU:
            raise ValueError(f"Làm tròn / giảm trừ tối đa {NGUONG_GIAM_TRU:,} đ; phần còn lại phải ghi nhận công nợ.".replace(",", "."))
        self.dien_giai = (self.dien_giai or "").strip()
        self.nguoi_chi_ten = (self.nguoi_chi_ten or "").strip()
        self.nguoi_nhan_ten = (self.nguoi_nhan_ten or "").strip()
        self.ngay_gio = chuan_hoa_ngay_gio(self.ngay_gio)

    def thanh_dict(self):
        return {
            "id": self.id, "ma_phieu": self.ma_phieu, "ngay_gio": self.ngay_gio,
            "hang_muc": self.hang_muc, "ten_hang_muc": HANG_MUC[self.hang_muc],
            "dien_giai": self.dien_giai, "gia_tri": self.gia_tri,
            "hinh_thuc": self.hinh_thuc, "ten_hinh_thuc": HINH_THUC[self.hinh_thuc],
            "nguoi_chi_id": self.nguoi_chi_id, "nguoi_chi_ten": self.nguoi_chi_ten,
            "nguoi_nhan_id": self.nguoi_nhan_id, "nguoi_nhan_ten": self.nguoi_nhan_ten,
            "phieu_nhap_id": self.phieu_nhap_id, "ma_phieu_nhap": self.ma_phieu_nhap, "giam_tru": self.giam_tru,
            "trang_thai": self.trang_thai, "ten_trang_thai": TRANG_THAI[self.trang_thai],
        }


def chuan_hoa_ngay_gio(chuoi):
    """Đưa ngày giờ về dạng 'YYYY-MM-DD HH:MM:SS'. Để trống thì lấy giờ hiện tại; sai định dạng thì báo lỗi."""
    chuoi = (chuoi or "").strip()
    if not chuoi:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    chuoi = chuoi.replace("T", " ")
    for kieu in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(chuoi, kieu).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass
    raise ValueError("Ngày giờ chi không hợp lệ.")


# ----------------------------------------------------------------------------------------------------------------
# Thanh toán của phiếu nhập
# ----------------------------------------------------------------------------------------------------------------

def tong_da_tra(ket_noi, phieu_nhap_id, tru_phieu_chi_id=None):
    """Tổng các phiếu chi còn hiệu lực gắn với phiếu nhập (tru_phieu_chi_id: bỏ qua phiếu chi này, dùng khi sửa)."""
    dong = ket_noi.execute(
        """SELECT COALESCE(SUM(gia_tri + giam_tru), 0) AS tong FROM phieu_chi
           WHERE phieu_nhap_id = ? AND trang_thai = 'hoan_thanh' AND id IS NOT ?""",
        (phieu_nhap_id, tru_phieu_chi_id),
    ).fetchone()
    # Phiếu trả hàng đã nhập gắn với phiếu nhập cũng là một khoản trừ vào số phải trả
    from nghiep_vu import tra_hang
    return dong["tong"] + tra_hang.tong_tra_hang(ket_noi, "da_nhap", phieu_nhap_id)


def so_phieu_chi_hieu_luc(ket_noi, phieu_nhap_id):
    return ket_noi.execute(
        "SELECT COUNT(*) AS so FROM phieu_chi WHERE phieu_nhap_id = ? AND trang_thai = 'hoan_thanh'",
        (phieu_nhap_id,),
    ).fetchone()["so"]


def chan_neu_con_phieu_chi(ket_noi, phieu):
    """Phiếu nhập còn phiếu chi hiệu lực thì không được hủy / mở lại: báo lỗi nêu mã phiếu chi cần hủy trước."""
    cac_ma = [
        d["ma_phieu"] for d in ket_noi.execute(
            "SELECT ma_phieu FROM phieu_chi WHERE phieu_nhap_id = ? AND trang_thai = 'hoan_thanh' ORDER BY id",
            (phieu.id,),
        )
    ]
    if cac_ma:
        raise ValueError(f"Phiếu {phieu.ma_phieu} đã có phiếu chi ({', '.join(cac_ma)}). Hãy hủy phiếu chi trước.")


def tt_thanh_toan(trang_thai_phieu, thanh_tien, da_tra):
    """Tình trạng thanh toán của phiếu nhập: chỉ phiếu Hoàn thành mới có công nợ; còn lại trả về chuỗi rỗng."""
    if trang_thai_phieu != "hoan_thanh":
        return ""
    if da_tra <= 0:
        return "chua_thanh_toan"
    if da_tra >= thanh_tien:
        return "da_thanh_toan"
    return "thanh_toan_mot_phan"


TEN_TT_THANH_TOAN = {
    "": "", "chua_thanh_toan": "Chưa thanh toán", "thanh_toan_mot_phan": "Thanh toán một phần",
    "da_thanh_toan": "Đã thanh toán",
}


# ----------------------------------------------------------------------------------------------------------------
# Ghi và đọc
# ----------------------------------------------------------------------------------------------------------------

def _chot_nguoi(ket_noi, phieu):
    """Điền tên theo id khi chọn từ danh sách; id sai thì báo lỗi. Người chi phải là nhân viên (nội bộ),
    người nhận phải là nhà cung cấp."""
    if phieu.nguoi_chi_id is not None:
        dt = doc_doi_tac(ket_noi, phieu.nguoi_chi_id)
        if dt is None or not dt.la_noi_bo:
            raise ValueError("Người chi tiền phải chọn trong danh sách nhân viên.")
        phieu.nguoi_chi_ten = dt.ten_doi_tac
    if phieu.nguoi_nhan_id is not None:
        dt = doc_doi_tac(ket_noi, phieu.nguoi_nhan_id)
        if dt is None or not dt.la_nha_cung_cap:
            raise ValueError("Người nhận tiền phải chọn trong danh sách nhà cung cấp.")
        phieu.nguoi_nhan_ten = dt.ten_doi_tac


def _chot_phieu_nhap(ket_noi, phieu, tru_phieu_chi_id=None):
    """Phiếu chi gắn phiếu nhập: phiếu nhập phải Hoàn thành, hạng mục là Trả tiền hàng, giá trị không vượt số còn nợ."""
    if phieu.phieu_nhap_id is None:
        if phieu.giam_tru > 0:
            raise ValueError("Làm tròn / giảm trừ chỉ dùng khi trả tiền cho một phiếu nhập.")
        return
    from nghiep_vu import phieu_nhap
    pn = phieu_nhap.doc_phieu(ket_noi, phieu.phieu_nhap_id)
    if pn is None:
        raise ValueError("Không tìm thấy phiếu nhập cần trả tiền.")
    if pn.trang_thai != "hoan_thanh":
        raise ValueError(f"Phiếu {pn.ma_phieu} chưa hoàn thành nên chưa trả tiền được.")
    if phieu.hang_muc != "tra_tien_hang":
        raise ValueError('Phiếu chi cho phiếu nhập phải có hạng mục "Trả tiền hàng".')
    con_no = pn.thanh_tien() - tong_da_tra(ket_noi, pn.id, tru_phieu_chi_id)
    # Làm tròn / giảm trừ chỉ để tất toán: tiền chi + giảm trừ phải đúng bằng số còn nợ
    if phieu.giam_tru > 0 and abs(phieu.gia_tri + phieu.giam_tru - con_no) > 0.005:
        raise ValueError("Làm tròn / giảm trừ chỉ dùng khi trả nốt để phiếu hết nợ (tiền chi + giảm trừ = số còn nợ).")
    if phieu.gia_tri + phieu.giam_tru > con_no + 0.005:
        raise ValueError(f"Giá trị chi vượt số còn nợ của phiếu {pn.ma_phieu} ({int(round(con_no)):,} đ).".replace(",", "."))
    phieu.ma_phieu_nhap = pn.ma_phieu


def them_trong(ket_noi, phieu):
    """Ghi một phiếu chi mới bằng kết nối đã mở (không commit). Trả về phiếu đã có id và mã."""
    phieu.kiem_tra()
    _chot_nguoi(ket_noi, phieu)
    _chot_phieu_nhap(ket_noi, phieu)
    phieu.ma_phieu = tao_ma_phieu(ket_noi)
    phieu.trang_thai = "hoan_thanh"
    con_tro = ket_noi.execute(
        """INSERT INTO phieu_chi (ma_phieu, ngay_gio, hang_muc, dien_giai, gia_tri, hinh_thuc, nguoi_chi_id, nguoi_chi_ten,
               nguoi_nhan_id, nguoi_nhan_ten, phieu_nhap_id, giam_tru, trang_thai)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'hoan_thanh')""",
        (phieu.ma_phieu, phieu.ngay_gio, phieu.hang_muc, phieu.dien_giai, phieu.gia_tri, phieu.hinh_thuc,
         phieu.nguoi_chi_id, phieu.nguoi_chi_ten, phieu.nguoi_nhan_id, phieu.nguoi_nhan_ten, phieu.phieu_nhap_id,
         phieu.giam_tru),
    )
    phieu.id = con_tro.lastrowid
    return phieu


def them_phieu_chi(phieu):
    ket_noi = mo_ket_noi()
    try:
        them_trong(ket_noi, phieu)
        ket_noi.commit()
        return phieu
    except Exception:
        ket_noi.rollback()
        phieu.id = None
        phieu.ma_phieu = ""
        raise
    finally:
        ket_noi.close()


def tao_phieu_chi_cho_phieu_nhap(ket_noi, pn, gia_tri, thoi_diem=None):
    """Phiếu chi mặc định khi trả tiền cho một phiếu nhập: diễn giải sẵn, người nhận là nhà cung cấp.
    Dùng cho "Thanh toán ngay" (trả đủ). Không commit."""
    thoi_diem = thoi_diem or datetime.now()
    return them_trong(ket_noi, PhieuChi(
        hang_muc="tra_tien_hang", gia_tri=gia_tri, ngay_gio=thoi_diem.strftime("%Y-%m-%d %H:%M:%S"),
        dien_giai=f"Thanh toán tiền nhập hàng của {pn.ma_phieu}",
        nguoi_nhan_id=pn.nha_cung_cap_id, phieu_nhap_id=pn.id,
    ))


def _tu_dong(d):
    return PhieuChi(
        id=d["id"], ma_phieu=d["ma_phieu"], ngay_gio=d["ngay_gio"], hang_muc=d["hang_muc"], dien_giai=d["dien_giai"],
        gia_tri=d["gia_tri"], hinh_thuc=d["hinh_thuc"], nguoi_chi_id=d["nguoi_chi_id"], nguoi_chi_ten=d["nguoi_chi_ten"],
        nguoi_nhan_id=d["nguoi_nhan_id"], nguoi_nhan_ten=d["nguoi_nhan_ten"], phieu_nhap_id=d["phieu_nhap_id"], giam_tru=d["giam_tru"],
        trang_thai=d["trang_thai"], ma_phieu_nhap=d["ma_phieu_nhap"] or "",
    )


_CAU_DOC = """SELECT phieu_chi.*, phieu_nhap.ma_phieu AS ma_phieu_nhap FROM phieu_chi
              LEFT JOIN phieu_nhap ON phieu_nhap.id = phieu_chi.phieu_nhap_id"""


def doc_phieu_chi(ket_noi, phieu_id):
    d = ket_noi.execute(_CAU_DOC + " WHERE phieu_chi.id = ? AND phieu_chi.da_xoa = 0", (phieu_id,)).fetchone()
    return None if d is None else _tu_dong(d)


def tim_kiem(ket_noi, tu_khoa="", trang_thai="", hang_muc=""):
    """Tìm phiếu chi theo mã, diễn giải, người chi, người nhận, mã phiếu nhập. Mới nhất trước."""
    if trang_thai and trang_thai not in TRANG_THAI:
        raise ValueError("Trạng thái phiếu không hợp lệ.")
    if hang_muc and hang_muc not in HANG_MUC:
        raise ValueError("Hạng mục chi không hợp lệ.")
    tu_khoa = tu_khoa.strip().lower()
    ket_qua = []
    for d in ket_noi.execute(_CAU_DOC + " WHERE phieu_chi.da_xoa = 0 ORDER BY phieu_chi.ngay_gio DESC, phieu_chi.id DESC"):
        if trang_thai and d["trang_thai"] != trang_thai:
            continue
        if hang_muc and d["hang_muc"] != hang_muc:
            continue
        van_ban = " ".join([d["ma_phieu"], d["dien_giai"], d["nguoi_chi_ten"], d["nguoi_nhan_ten"], d["ma_phieu_nhap"] or ""]).lower()
        if tu_khoa in van_ban:
            ket_qua.append(_tu_dong(d))
    return ket_qua


def sua_phieu_chi(phieu):
    """Sửa phiếu chi đang hoàn thành (object có id). Không đổi được phiếu nhập được trả; phiếu đã hủy không sửa."""
    if phieu.id is None:
        raise ValueError("Phiếu chi chưa được lưu nên không thể sửa.")
    ket_noi = mo_ket_noi()
    try:
        cu = ket_noi.execute("SELECT ma_phieu, trang_thai, phieu_nhap_id FROM phieu_chi WHERE id = ?", (phieu.id,)).fetchone()
        if cu is None:
            raise ValueError("Không tìm thấy phiếu chi.")
        if cu["trang_thai"] == "da_huy":
            raise ValueError(f"Phiếu {cu['ma_phieu']} đã hủy nên không sửa được.")
        phieu.phieu_nhap_id = cu["phieu_nhap_id"]    # liên kết giữ nguyên
        phieu.kiem_tra()
        _chot_nguoi(ket_noi, phieu)
        _chot_phieu_nhap(ket_noi, phieu, tru_phieu_chi_id=phieu.id)
        ket_noi.execute(
            """UPDATE phieu_chi SET ngay_gio = ?, hang_muc = ?, dien_giai = ?, gia_tri = ?, hinh_thuc = ?,
                   nguoi_chi_id = ?, nguoi_chi_ten = ?, nguoi_nhan_id = ?, nguoi_nhan_ten = ?, giam_tru = ? WHERE id = ?""",
            (phieu.ngay_gio, phieu.hang_muc, phieu.dien_giai, phieu.gia_tri, phieu.hinh_thuc,
             phieu.nguoi_chi_id, phieu.nguoi_chi_ten, phieu.nguoi_nhan_id, phieu.nguoi_nhan_ten, phieu.giam_tru, phieu.id),
        )
        ket_noi.commit()
        return doc_phieu_chi(ket_noi, phieu.id)
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def xoa_phieu_chi(phieu_id):
    """Xóa phiếu chi: phiếu đang hoàn thành thì chuyển sang Đã hủy (còn dấu vết); phiếu đã hủy thì xóa mềm (ẩn khỏi giao diện, vẫn lưu trong cơ sở dữ liệu).
    Trả về 'da_huy' hoặc 'da_xoa'."""
    ket_noi = mo_ket_noi()
    try:
        cu = ket_noi.execute("SELECT trang_thai FROM phieu_chi WHERE id = ? AND da_xoa = 0", (phieu_id,)).fetchone()
        if cu is None:
            raise ValueError("Không tìm thấy phiếu chi.")
        if cu["trang_thai"] == "hoan_thanh":
            ket_noi.execute("UPDATE phieu_chi SET trang_thai = 'da_huy' WHERE id = ?", (phieu_id,))
            ket = "da_huy"
        else:
            ket_noi.execute("UPDATE phieu_chi SET da_xoa = 1 WHERE id = ?", (phieu_id,))
            ket = "da_xoa"
        ket_noi.commit()
        return ket
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()

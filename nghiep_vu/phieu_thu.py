"""Phiếu thu: ghi lại tiền thu vào (thu tiền hàng của phiếu bán, thu khác). Làm giống phiếu chi.
- Phiếu thu tiền hàng có thể gắn với một phiếu bán đã hoàn thành (phieu_ban_id). Phiếu bán được thu nhiều lần;
  số đã thu là tổng các phiếu thu còn hiệu lực (hoàn thành) gắn với phiếu đó, số còn nợ = tổng thanh toán - đã thu.
- Phiếu thu không bị xóa mất dấu: "Xóa" lần đầu là Hủy (chuyển sang Đã hủy); phiếu đã hủy mới xóa hẳn được.
- Người thu (nhân viên) và người nộp (khách hàng): chọn từ danh sách (lưu id) hoặc nhập tay (chỉ lưu tên) hoặc để trống."""
import math
from dataclasses import dataclass
from datetime import datetime

from nghiep_vu.co_so_du_lieu import mo_ket_noi
from nghiep_vu.doi_tac import doc_doi_tac

HANG_MUC = {
    "thu_tien_hang": "Thu tiền hàng",
    "thu_khac": "Thu khác",
}
HINH_THUC = {"tien_mat": "Tiền mặt", "chuyen_khoan": "Chuyển khoản"}
TRANG_THAI = {"hoan_thanh": "Hoàn thành", "da_huy": "Đã hủy"}
# "Làm tròn / giảm trừ": phần nhỏ (tối đa ngần này đồng) không thu nữa để tất toán phiếu bán; không vào quỹ
NGUONG_GIAM_TRU = 10000


def tao_ma_phieu(ket_noi):
    """Mã phiếu thu dạng PTxxxx (PT0001, PT0002...), bộ đếm chỉ tăng, không lùi."""
    while True:
        ket_noi.execute("UPDATE bo_dem SET gia_tri = gia_tri + 1 WHERE ten = 'ma_pt'")
        so = ket_noi.execute("SELECT gia_tri FROM bo_dem WHERE ten = 'ma_pt'").fetchone()["gia_tri"]
        ma = f"PT{so:04d}"
        if ket_noi.execute("SELECT 1 FROM phieu_thu WHERE ma_phieu = ?", (ma,)).fetchone() is None:
            return ma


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
    raise ValueError("Ngày giờ thu không hợp lệ.")


@dataclass
class PhieuThu:
    """Một phiếu thu. Mã phiếu do máy tự tạo; ngày giờ để trống thì lấy giờ hiện tại."""
    hang_muc: str = "thu_khac"
    gia_tri: float = 0
    ngay_gio: str = ""
    dien_giai: str = ""
    hinh_thuc: str = "tien_mat"
    nguoi_thu_id: int = None
    nguoi_thu_ten: str = ""
    nguoi_nop_id: int = None
    nguoi_nop_ten: str = ""
    # Phiếu bán đang được thu tiền (chỉ khi hạng mục là Thu tiền hàng)
    phieu_ban_id: int = None
    # Làm tròn / giảm trừ: tiền KHÔNG thu nhưng vẫn trừ vào nợ của phiếu bán (chỉ khi thu nốt để hết nợ, tối đa NGUONG_GIAM_TRU)
    giam_tru: float = 0
    trang_thai: str = "hoan_thanh"
    ma_phieu: str = ""
    id: int = None
    # Chỉ để hiển thị
    ma_phieu_ban: str = ""

    def kiem_tra(self):
        """Làm sạch và kiểm tra phần không cần đọc cơ sở dữ liệu. Sai thì báo lỗi."""
        if self.hang_muc not in HANG_MUC:
            raise ValueError("Hạng mục thu không hợp lệ.")
        if self.hinh_thuc not in HINH_THUC:
            raise ValueError("Hình thức thu phải là tiền mặt hoặc chuyển khoản.")
        try:
            self.gia_tri = float(self.gia_tri)
        except (TypeError, ValueError):
            raise ValueError("Giá trị phải là số.")
        if not math.isfinite(self.gia_tri) or self.gia_tri <= 0:
            raise ValueError("Giá trị thu phải lớn hơn 0.")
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
        self.nguoi_thu_ten = (self.nguoi_thu_ten or "").strip()
        self.nguoi_nop_ten = (self.nguoi_nop_ten or "").strip()
        self.ngay_gio = chuan_hoa_ngay_gio(self.ngay_gio)

    def thanh_dict(self):
        return {
            "id": self.id, "ma_phieu": self.ma_phieu, "ngay_gio": self.ngay_gio,
            "hang_muc": self.hang_muc, "ten_hang_muc": HANG_MUC[self.hang_muc],
            "dien_giai": self.dien_giai, "gia_tri": self.gia_tri,
            "hinh_thuc": self.hinh_thuc, "ten_hinh_thuc": HINH_THUC[self.hinh_thuc],
            "nguoi_thu_id": self.nguoi_thu_id, "nguoi_thu_ten": self.nguoi_thu_ten,
            "nguoi_nop_id": self.nguoi_nop_id, "nguoi_nop_ten": self.nguoi_nop_ten,
            "phieu_ban_id": self.phieu_ban_id, "ma_phieu_ban": self.ma_phieu_ban, "giam_tru": self.giam_tru,
            "trang_thai": self.trang_thai, "ten_trang_thai": TRANG_THAI[self.trang_thai],
        }


# ----------------------------------------------------------------------------------------------------------------
# Thanh toán của phiếu bán
# ----------------------------------------------------------------------------------------------------------------

def tong_da_thu(ket_noi, phieu_ban_id, tru_phieu_thu_id=None):
    """Tổng các phiếu thu còn hiệu lực gắn với phiếu bán (tru_phieu_thu_id: bỏ qua phiếu thu này, dùng khi sửa)."""
    dong = ket_noi.execute(
        """SELECT COALESCE(SUM(gia_tri + giam_tru), 0) AS tong FROM phieu_thu
           WHERE phieu_ban_id = ? AND trang_thai = 'hoan_thanh' AND id IS NOT ?""",
        (phieu_ban_id, tru_phieu_thu_id),
    ).fetchone()
    # Phiếu trả hàng đã bán gắn với phiếu bán cũng là một khoản trừ vào số phải thu
    from nghiep_vu import tra_hang
    return dong["tong"] + tra_hang.tong_tra_hang(ket_noi, "da_ban", phieu_ban_id)


def so_phieu_thu_hieu_luc(ket_noi, phieu_ban_id):
    return ket_noi.execute(
        "SELECT COUNT(*) AS so FROM phieu_thu WHERE phieu_ban_id = ? AND trang_thai = 'hoan_thanh'",
        (phieu_ban_id,),
    ).fetchone()["so"]


def chan_neu_con_phieu_thu(ket_noi, phieu_ban_id, ma_phieu):
    """Phiếu bán còn phiếu thu hiệu lực thì không được hủy / mở lại: báo lỗi nêu mã phiếu thu cần hủy trước."""
    cac_ma = [
        d["ma_phieu"] for d in ket_noi.execute(
            "SELECT ma_phieu FROM phieu_thu WHERE phieu_ban_id = ? AND trang_thai = 'hoan_thanh' ORDER BY id",
            (phieu_ban_id,),
        )
    ]
    if cac_ma:
        raise ValueError(f"Phiếu {ma_phieu} đã có phiếu thu ({', '.join(cac_ma)}). Hãy hủy phiếu thu trước.")


def dieu_chinh_theo_phieu_ban(ket_noi, pb, da_thu_du):
    """Gọi sau khi sửa một phiếu bán Hoàn thành (pb: nội dung mới). Không commit.
    - Trước khi sửa đã thu đủ (da_thu_du): phiếu thu tăng / giảm theo tổng mới, tính từ phiếu thu mới nhất;
      phiếu thu bị giảm hết thì chuyển Đã hủy.
    - Chưa thu đủ: giữ nguyên phiếu thu; tổng mới nhỏ hơn số đã thu thì báo lỗi."""
    lech = pb["tong_thanh_toan"] - tong_da_thu(ket_noi, pb["id"])
    if not da_thu_du:
        if lech < -0.005:
            raise ValueError(f"Phiếu {pb['ma_phieu']} đã thu nhiều hơn tổng mới. Hãy sửa phiếu thu trước.")
        return
    cac_phieu = ket_noi.execute(
        """SELECT id, gia_tri, giam_tru FROM phieu_thu
           WHERE phieu_ban_id = ? AND trang_thai = 'hoan_thanh' ORDER BY id DESC""", (pb["id"],)).fetchall()
    for p in cac_phieu:
        if abs(lech) <= 0.005:
            return
        if p["gia_tri"] + lech > 0.005:
            ket_noi.execute("UPDATE phieu_thu SET gia_tri = ? WHERE id = ?", (round(p["gia_tri"] + lech, 2), p["id"]))
            return
        ket_noi.execute("UPDATE phieu_thu SET trang_thai = 'da_huy' WHERE id = ?", (p["id"],))
        lech += p["gia_tri"] + p["giam_tru"]
    if lech > 0.005:
        tao_phieu_thu_cho_phieu_ban(ket_noi, pb, round(lech, 2))


def tt_thanh_toan(trang_thai_phieu, tong_thanh_toan, da_thu):
    """Tình trạng thanh toán của phiếu bán: chỉ phiếu Hoàn thành mới có công nợ; còn lại trả về chuỗi rỗng."""
    if trang_thai_phieu != "hoan_thanh":
        return ""
    if da_thu <= 0:
        return "chua_thanh_toan"
    if da_thu >= tong_thanh_toan:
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
    """Điền tên theo id khi chọn từ danh sách; id sai thì báo lỗi. Người thu phải là nhân viên (nội bộ),
    người nộp phải là khách hàng."""
    if phieu.nguoi_thu_id is not None:
        dt = doc_doi_tac(ket_noi, phieu.nguoi_thu_id)
        if dt is None or not dt.la_noi_bo:
            raise ValueError("Người thu tiền phải chọn trong danh sách nhân viên.")
        phieu.nguoi_thu_ten = dt.ten_doi_tac
    if phieu.nguoi_nop_id is not None:
        dt = doc_doi_tac(ket_noi, phieu.nguoi_nop_id)
        if dt is None or not dt.la_khach_hang:
            raise ValueError("Người nộp tiền phải chọn trong danh sách khách hàng.")
        phieu.nguoi_nop_ten = dt.ten_doi_tac


def _chot_phieu_ban(ket_noi, phieu, tru_phieu_thu_id=None):
    """Phiếu thu gắn phiếu bán: phiếu bán phải Hoàn thành, hạng mục là Thu tiền hàng, giá trị không vượt số còn nợ."""
    if phieu.phieu_ban_id is None:
        if phieu.giam_tru > 0:
            raise ValueError("Làm tròn / giảm trừ chỉ dùng khi thu tiền cho một phiếu bán.")
        return
    from nghiep_vu import phieu_ban
    pb = phieu_ban.doc_phieu_ban(ket_noi, phieu.phieu_ban_id)
    if pb is None:
        raise ValueError("Không tìm thấy phiếu bán cần thu tiền.")
    if pb["trang_thai"] != "hoan_thanh":
        raise ValueError(f"Phiếu {pb['ma_phieu']} chưa hoàn thành nên chưa thu tiền được.")
    if phieu.hang_muc != "thu_tien_hang":
        raise ValueError('Phiếu thu cho phiếu bán phải có hạng mục "Thu tiền hàng".')
    con_no = pb["tong_thanh_toan"] - tong_da_thu(ket_noi, pb["id"], tru_phieu_thu_id)
    # Làm tròn / giảm trừ chỉ để tất toán: tiền thu + giảm trừ phải đúng bằng số còn nợ
    if phieu.giam_tru > 0 and abs(phieu.gia_tri + phieu.giam_tru - con_no) > 0.005:
        raise ValueError("Làm tròn / giảm trừ chỉ dùng khi thu nốt để phiếu hết nợ (tiền thu + giảm trừ = số còn nợ).")
    if phieu.gia_tri + phieu.giam_tru > con_no + 0.005:
        raise ValueError(f"Giá trị thu vượt số còn nợ của phiếu {pb['ma_phieu']} ({int(round(con_no)):,} đ).".replace(",", "."))
    phieu.ma_phieu_ban = pb["ma_phieu"]


def them_trong(ket_noi, phieu):
    """Ghi một phiếu thu mới bằng kết nối đã mở (không commit). Trả về phiếu đã có id và mã."""
    phieu.kiem_tra()
    _chot_nguoi(ket_noi, phieu)
    _chot_phieu_ban(ket_noi, phieu)
    phieu.ma_phieu = tao_ma_phieu(ket_noi)
    phieu.trang_thai = "hoan_thanh"
    con_tro = ket_noi.execute(
        """INSERT INTO phieu_thu (ma_phieu, ngay_gio, hang_muc, dien_giai, gia_tri, hinh_thuc, nguoi_thu_id, nguoi_thu_ten,
               nguoi_nop_id, nguoi_nop_ten, phieu_ban_id, giam_tru, trang_thai)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'hoan_thanh')""",
        (phieu.ma_phieu, phieu.ngay_gio, phieu.hang_muc, phieu.dien_giai, phieu.gia_tri, phieu.hinh_thuc,
         phieu.nguoi_thu_id, phieu.nguoi_thu_ten, phieu.nguoi_nop_id, phieu.nguoi_nop_ten, phieu.phieu_ban_id,
         phieu.giam_tru),
    )
    phieu.id = con_tro.lastrowid
    return phieu


def them_phieu_thu(phieu):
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


def tao_phieu_thu_cho_phieu_ban(ket_noi, pb, gia_tri, thoi_diem=None):
    """Phiếu thu mặc định khi thu tiền cho một phiếu bán (pb: dict của phiếu bán): diễn giải sẵn, người nộp là khách hàng
    của phiếu (khách lẻ thì để trống), hình thức theo hình thức thanh toán của phiếu. Dùng cho "Thu tiền ngay" (thu đủ).
    Không commit."""
    thoi_diem = thoi_diem or datetime.now()
    return them_trong(ket_noi, PhieuThu(
        hang_muc="thu_tien_hang", gia_tri=gia_tri, ngay_gio=thoi_diem.strftime("%Y-%m-%d %H:%M:%S"),
        dien_giai=f"Thu tiền bán hàng của {pb['ma_phieu']}",
        hinh_thuc=pb["hinh_thuc_thanh_toan"] or "tien_mat",
        nguoi_nop_id=pb["khach_hang_id"], phieu_ban_id=pb["id"],
    ))


def _tu_dong(d):
    return PhieuThu(
        id=d["id"], ma_phieu=d["ma_phieu"], ngay_gio=d["ngay_gio"], hang_muc=d["hang_muc"], dien_giai=d["dien_giai"],
        gia_tri=d["gia_tri"], hinh_thuc=d["hinh_thuc"], nguoi_thu_id=d["nguoi_thu_id"], nguoi_thu_ten=d["nguoi_thu_ten"],
        nguoi_nop_id=d["nguoi_nop_id"], nguoi_nop_ten=d["nguoi_nop_ten"], phieu_ban_id=d["phieu_ban_id"], giam_tru=d["giam_tru"],
        trang_thai=d["trang_thai"], ma_phieu_ban=d["ma_phieu_ban"] or "",
    )


_CAU_DOC = """SELECT phieu_thu.*, phieu_ban.ma_phieu AS ma_phieu_ban FROM phieu_thu
              LEFT JOIN phieu_ban ON phieu_ban.id = phieu_thu.phieu_ban_id"""


def doc_phieu_thu(ket_noi, phieu_id):
    d = ket_noi.execute(_CAU_DOC + " WHERE phieu_thu.id = ? AND phieu_thu.da_xoa = 0", (phieu_id,)).fetchone()
    return None if d is None else _tu_dong(d)


def tim_kiem(ket_noi, tu_khoa="", trang_thai="", hang_muc=""):
    """Tìm phiếu thu theo mã, diễn giải, người thu, người nộp, mã phiếu bán. Mới nhất trước."""
    if trang_thai and trang_thai not in TRANG_THAI:
        raise ValueError("Trạng thái phiếu không hợp lệ.")
    if hang_muc and hang_muc not in HANG_MUC:
        raise ValueError("Hạng mục thu không hợp lệ.")
    tu_khoa = tu_khoa.strip().lower()
    ket_qua = []
    for d in ket_noi.execute(_CAU_DOC + " WHERE phieu_thu.da_xoa = 0 ORDER BY phieu_thu.ngay_gio DESC, phieu_thu.id DESC"):
        if trang_thai and d["trang_thai"] != trang_thai:
            continue
        if hang_muc and d["hang_muc"] != hang_muc:
            continue
        van_ban = " ".join([d["ma_phieu"], d["dien_giai"], d["nguoi_thu_ten"], d["nguoi_nop_ten"], d["ma_phieu_ban"] or ""]).lower()
        if tu_khoa in van_ban:
            ket_qua.append(_tu_dong(d))
    return ket_qua


def sua_phieu_thu(phieu):
    """Sửa phiếu thu đang hoàn thành (object có id). Không đổi được phiếu bán được thu; phiếu đã hủy không sửa."""
    if phieu.id is None:
        raise ValueError("Phiếu thu chưa được lưu nên không thể sửa.")
    ket_noi = mo_ket_noi()
    try:
        cu = ket_noi.execute("SELECT ma_phieu, trang_thai, phieu_ban_id FROM phieu_thu WHERE id = ?", (phieu.id,)).fetchone()
        if cu is None:
            raise ValueError("Không tìm thấy phiếu thu.")
        if cu["trang_thai"] == "da_huy":
            raise ValueError(f"Phiếu {cu['ma_phieu']} đã hủy nên không sửa được.")
        phieu.phieu_ban_id = cu["phieu_ban_id"]    # liên kết giữ nguyên
        phieu.kiem_tra()
        _chot_nguoi(ket_noi, phieu)
        _chot_phieu_ban(ket_noi, phieu, tru_phieu_thu_id=phieu.id)
        ket_noi.execute(
            """UPDATE phieu_thu SET ngay_gio = ?, hang_muc = ?, dien_giai = ?, gia_tri = ?, hinh_thuc = ?,
                   nguoi_thu_id = ?, nguoi_thu_ten = ?, nguoi_nop_id = ?, nguoi_nop_ten = ?, giam_tru = ? WHERE id = ?""",
            (phieu.ngay_gio, phieu.hang_muc, phieu.dien_giai, phieu.gia_tri, phieu.hinh_thuc,
             phieu.nguoi_thu_id, phieu.nguoi_thu_ten, phieu.nguoi_nop_id, phieu.nguoi_nop_ten, phieu.giam_tru, phieu.id),
        )
        ket_noi.commit()
        return doc_phieu_thu(ket_noi, phieu.id)
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def xoa_phieu_thu(phieu_id):
    """Xóa phiếu thu: phiếu đang hoàn thành thì chuyển sang Đã hủy (còn dấu vết); phiếu đã hủy thì xóa mềm (ẩn khỏi giao diện, vẫn lưu trong cơ sở dữ liệu).
    Trả về 'da_huy' hoặc 'da_xoa'."""
    ket_noi = mo_ket_noi()
    try:
        cu = ket_noi.execute("SELECT trang_thai FROM phieu_thu WHERE id = ? AND da_xoa = 0", (phieu_id,)).fetchone()
        if cu is None:
            raise ValueError("Không tìm thấy phiếu thu.")
        if cu["trang_thai"] == "hoan_thanh":
            ket_noi.execute("UPDATE phieu_thu SET trang_thai = 'da_huy' WHERE id = ?", (phieu_id,))
            ket = "da_huy"
        else:
            ket_noi.execute("UPDATE phieu_thu SET da_xoa = 1 WHERE id = ?", (phieu_id,))
            ket = "da_xoa"
        ket_noi.commit()
        return ket
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()

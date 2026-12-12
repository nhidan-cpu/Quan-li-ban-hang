"""Phiếu bán, phần 1: đầu phiếu (mã phiếu, ngày giờ, trạng thái, khách hàng, ghi chú).
Dòng hàng, giá, tồn kho, giá vốn và công nợ sẽ thêm ở các phần sau."""
from dataclasses import dataclass
from datetime import datetime

# Hàm mở kết nối cơ sở dữ liệu (viết ở file co_so_du_lieu.py)
from nghiep_vu.co_so_du_lieu import mo_ket_noi

# Tên hiện ra của từng trạng thái
TEN_TRANG_THAI_PHIEU = {"dat_hang": "Đặt hàng", "hoan_thanh": "Hoàn thành", "da_huy": "Đã hủy"}

# Các bước đổi trạng thái được phép. Phần này mới có "Hủy" (chỉ khi đang Đặt hàng; Đã hủy là trạng thái cuối).
# Hoàn thành và Mở lại sẽ thêm ở phần dòng hàng và tồn kho.
CHUYEN_TRANG_THAI = {
    "dat_hang": ("da_huy",),
    "hoan_thanh": (),
    "da_huy": (),
}

# Chữ hiện ra khi phiếu không chọn khách hàng (mã khách hàng để trống)
KHACH_MAC_DINH = "Bán cho người tiêu dùng"


@dataclass
class PhieuBan:
    """Đầu phiếu bán. khach_hang_id để trống (None) nghĩa là bán cho người tiêu dùng."""
    # id nội bộ của khách hàng (đối tác có tick khách hàng); None là bán cho người tiêu dùng
    khach_hang_id: int = None
    # Ghi chú của cả phiếu, có thể để trống (ví dụ: giao buổi sáng)
    ghi_chu: str = ""
    # Các trường dưới đây do chương trình tự điền khi lưu
    id: int = None
    ma_phieu: str = ""
    ngay_gio: str = ""
    trang_thai: str = "dat_hang"

    def kiem_tra(self):
        """Làm sạch dữ liệu nhập. Sai thì báo lỗi."""
        # Khách hàng để trống (None, rỗng hoặc 0) nghĩa là bán cho người tiêu dùng
        if self.khach_hang_id in (None, "", 0):
            self.khach_hang_id = None
        else:
            try:
                self.khach_hang_id = int(self.khach_hang_id)
            except (TypeError, ValueError):
                raise ValueError("Khách hàng không hợp lệ.")
        # Ghi chú: bỏ khoảng trắng thừa ở hai đầu; để trống cũng được
        self.ghi_chu = (self.ghi_chu or "").strip()


def kiem_tra_khach_hang(ket_noi, khach_hang_id):
    """Khách hàng được chọn phải là đối tác có tick khách hàng và đang giao dịch. Để trống thì không kiểm tra."""
    if khach_hang_id is None:
        return
    dong = ket_noi.execute(
        "SELECT ten_doi_tac, la_khach_hang, dang_giao_dich FROM doi_tac WHERE id = ?", (khach_hang_id,)
    ).fetchone()
    if dong is None:
        raise ValueError("Không tìm thấy khách hàng.")
    if not dong["la_khach_hang"]:
        raise ValueError(f'"{dong["ten_doi_tac"]}" chưa được đánh dấu là khách hàng.')
    if not dong["dang_giao_dich"]:
        raise ValueError(f'Khách hàng "{dong["ten_doi_tac"]}" đã ngừng giao dịch.')


def tao_ma_phieu_ban(ket_noi, thoi_diem):
    """Tạo mã phiếu dạng BHddmmyy-xxxx, ví dụ BH241126-0001 (phiếu đầu tiên ngày 24/11/2026).
    Số xxxx đếm lại từ 0001 mỗi ngày và chỉ tăng, không lùi."""
    # Phần ngày của mã, ví dụ 24/11/2026 thành 241126
    ngay = thoi_diem.strftime("%d%m%y")
    # Mỗi ngày có một bộ đếm riêng trong bảng bo_dem (ví dụ bh_241126)
    ten_bo_dem = "bh_" + ngay
    # Ngày mới chưa có bộ đếm thì tạo, bắt đầu từ 0 (có rồi thì bỏ qua)
    ket_noi.execute("INSERT OR IGNORE INTO bo_dem (ten, gia_tri) VALUES (?, 0)", (ten_bo_dem,))
    # Tăng bộ đếm lên 1 rồi đọc số mới
    ket_noi.execute("UPDATE bo_dem SET gia_tri = gia_tri + 1 WHERE ten = ?", (ten_bo_dem,))
    dong = ket_noi.execute("SELECT gia_tri FROM bo_dem WHERE ten = ?", (ten_bo_dem,)).fetchone()
    return f"BH{ngay}-{dong['gia_tri']:04d}"


# Câu lệnh đọc phiếu kèm mã và tên khách hàng (nối với bảng đối tác)
CAU_LENH_DOC_PHIEU = """
    SELECT p.id, p.ma_phieu, p.ngay_gio, p.trang_thai, p.khach_hang_id, p.ghi_chu,
           d.ma_doi_tac, d.ten_doi_tac
    FROM phieu_ban p LEFT JOIN doi_tac d ON d.id = p.khach_hang_id
"""


def dong_thanh_phieu(dong):
    """Đổi một dòng đọc từ cơ sở dữ liệu thành dict của phiếu. Không có khách hàng thì ghi bán cho người tiêu dùng."""
    khach_le = dong["khach_hang_id"] is None
    return {
        "id": dong["id"],
        "ma_phieu": dong["ma_phieu"],
        "ngay_gio": dong["ngay_gio"],
        "trang_thai": dong["trang_thai"],
        "ten_trang_thai": TEN_TRANG_THAI_PHIEU[dong["trang_thai"]],
        "khach_hang_id": dong["khach_hang_id"],
        "ma_khach_hang": "" if khach_le else dong["ma_doi_tac"],
        "ten_khach_hang": KHACH_MAC_DINH if khach_le else dong["ten_doi_tac"],
        "la_nguoi_tieu_dung": khach_le,
        "ghi_chu": dong["ghi_chu"],
    }


def doc_phieu_ban(ket_noi, phieu_id):
    """Một phiếu bán theo id nội bộ; không có thì trả về None."""
    dong = ket_noi.execute(CAU_LENH_DOC_PHIEU + " WHERE p.id = ?", (phieu_id,)).fetchone()
    return None if dong is None else dong_thanh_phieu(dong)


def tim_kiem_phieu_ban(ket_noi, tu_khoa="", trang_thai=""):
    """Danh sách phiếu bán, mới nhất lên trước. tu_khoa tìm trong mã phiếu, mã và tên khách hàng, ghi chú
    (không phân biệt hoa thường); trang_thai để trống là lấy mọi trạng thái."""
    tu_khoa = " ".join((tu_khoa or "").split()).lower()
    cau_lenh = CAU_LENH_DOC_PHIEU
    tham_so = []
    if trang_thai:
        cau_lenh += " WHERE p.trang_thai = ?"
        tham_so.append(trang_thai)
    cau_lenh += " ORDER BY p.ngay_gio DESC, p.id DESC"

    ket_qua = []
    # Lọc từ khóa bằng Python vì chữ hoa chữ thường tiếng Việt cần Python xử lý đúng
    for dong in ket_noi.execute(cau_lenh, tham_so):
        phieu = dong_thanh_phieu(dong)
        van_ban = " ".join(
            [phieu["ma_phieu"], phieu["ma_khach_hang"], phieu["ten_khach_hang"], phieu["ghi_chu"]]
        ).lower()
        if tu_khoa in van_ban:
            ket_qua.append(phieu)
    return ket_qua


def luu_phieu_ban_moi(phieu, thoi_diem=None):
    """Lưu một phiếu bán mới: tự tạo mã phiếu, ghi ngày giờ lúc tạo, trạng thái Đặt hàng.
    Trả về id nội bộ. Có lỗi thì không ghi gì cả."""
    # thoi_diem: để trống thì lấy giờ hiện tại (truyền vào chỉ để kiểm thử)
    if thoi_diem is None:
        thoi_diem = datetime.now()
    phieu.kiem_tra()
    ket_noi = mo_ket_noi()
    try:
        kiem_tra_khach_hang(ket_noi, phieu.khach_hang_id)
        ma_phieu = tao_ma_phieu_ban(ket_noi, thoi_diem)
        ngay_gio = thoi_diem.strftime("%Y-%m-%d %H:%M:%S")
        con_tro = ket_noi.execute(
            """INSERT INTO phieu_ban (ma_phieu, ngay_gio, trang_thai, khach_hang_id, ghi_chu)
               VALUES (?, ?, 'dat_hang', ?, ?)""",
            (ma_phieu, ngay_gio, phieu.khach_hang_id, phieu.ghi_chu),
        )
        ket_noi.commit()
        phieu.id = con_tro.lastrowid
        phieu.ma_phieu = ma_phieu
        phieu.ngay_gio = ngay_gio
        phieu.trang_thai = "dat_hang"
        return phieu.id
    except Exception:
        # Có lỗi thì hủy hết, mã phiếu không bị tốn
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def luu_sua_phieu_ban(phieu):
    """Lưu thay đổi của một phiếu bán đã có (object phải có id). Chỉ sửa được phiếu đang Đặt hàng;
    sửa được khách hàng và ghi chú, mã phiếu và ngày giờ giữ nguyên."""
    if phieu.id is None:
        raise ValueError("Phiếu bán chưa được lưu nên không thể sửa.")
    phieu.kiem_tra()
    ket_noi = mo_ket_noi()
    try:
        cu = doc_phieu_ban(ket_noi, phieu.id)
        if cu is None:
            raise ValueError("Không tìm thấy phiếu bán.")
        if cu["trang_thai"] != "dat_hang":
            raise ValueError(
                f"Phiếu {cu['ma_phieu']} đang ở trạng thái {cu['ten_trang_thai']}, "
                f"chỉ sửa được phiếu ở trạng thái Đặt hàng."
            )
        # Giữ nguyên khách cũ thì không kiểm tra lại (khách ngừng giao dịch sau này không làm phiếu cũ hết sửa được)
        if phieu.khach_hang_id != cu["khach_hang_id"]:
            kiem_tra_khach_hang(ket_noi, phieu.khach_hang_id)
        ket_noi.execute(
            "UPDATE phieu_ban SET khach_hang_id = ?, ghi_chu = ? WHERE id = ?",
            (phieu.khach_hang_id, phieu.ghi_chu, phieu.id),
        )
        ket_noi.commit()
        phieu.ma_phieu = cu["ma_phieu"]
        phieu.ngay_gio = cu["ngay_gio"]
        phieu.trang_thai = cu["trang_thai"]
    except Exception:
        # Có lỗi thì hủy hết, phiếu giữ nguyên như cũ
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def doi_trang_thai_phieu_ban(phieu_id, trang_thai_moi):
    """Đổi trạng thái phiếu bán theo các bước được phép (hiện chỉ có Hủy, khi đang Đặt hàng).
    Trả về phiếu sau khi đổi. Phiếu không bao giờ bị xóa thật."""
    ket_noi = mo_ket_noi()
    try:
        # Phiếu phải tồn tại
        phieu = doc_phieu_ban(ket_noi, phieu_id)
        if phieu is None:
            raise ValueError("Không tìm thấy phiếu bán.")

        # Chỉ cho đổi theo đúng các bước được phép
        if trang_thai_moi not in CHUYEN_TRANG_THAI.get(phieu["trang_thai"], ()):
            raise ValueError(
                f"Phiếu {phieu['ma_phieu']} không thể chuyển từ "
                f"{TEN_TRANG_THAI_PHIEU[phieu['trang_thai']]} sang "
                f"{TEN_TRANG_THAI_PHIEU.get(trang_thai_moi, trang_thai_moi)}."
            )

        # Hủy thì xóa ngày giờ hoàn thành (nếu có)
        ket_noi.execute(
            "UPDATE phieu_ban SET trang_thai = ?, ngay_gio_hoan_thanh = NULL WHERE id = ?",
            (trang_thai_moi, phieu_id),
        )
        ket_noi.commit()
        return doc_phieu_ban(ket_noi, phieu_id)
    except Exception:
        # Có lỗi thì hủy hết, phiếu giữ nguyên như cũ
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def huy_phieu_ban(phieu_id):
    """Hủy phiếu bán (chỉ khi đang Đặt hàng). Phiếu đã hủy vẫn nằm trong danh sách để tra cứu."""
    return doi_trang_thai_phieu_ban(phieu_id, "da_huy")
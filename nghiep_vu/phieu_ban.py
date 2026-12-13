"""Phiếu bán: đầu phiếu (mã phiếu, ngày giờ, loại hình, trạng thái, khách hàng, ghi chú) và dòng hàng.
Phần dòng hàng hiện chỉ có cho phiếu bán cho người tiêu dùng (giá lấy từ bảng giá bán lẻ).
Định mức giá, tồn kho, giá vốn và công nợ sẽ thêm ở các phần sau."""
import math
from dataclasses import dataclass
from datetime import datetime

# Hàm mở kết nối cơ sở dữ liệu (viết ở file co_so_du_lieu.py)
from nghiep_vu.co_so_du_lieu import mo_ket_noi

# Giá vốn bình quân và gợi ý nhập gần nhất (viết ở file gia_von.py)
from nghiep_vu.gia_von import tinh_gia_von, goi_y_nhap_gan_nhat

# Tên hiện ra của từng trạng thái
TEN_TRANG_THAI_PHIEU = {"dat_hang": "Đặt hàng", "hoan_thanh": "Hoàn thành", "da_huy": "Đã hủy"}

# Các bước đổi trạng thái được phép. Hiện mới có "Hủy" (chỉ khi đang Đặt hàng; Đã hủy là trạng thái cuối).
# Hoàn thành và Mở lại sẽ thêm ở phần tồn kho.
CHUYEN_TRANG_THAI = {
    "dat_hang": ("da_huy",),
    "hoan_thanh": (),
    "da_huy": (),
}

# Loại hình phiếu bán: form bán lẻ ghi "Bán cho người tiêu dùng", form bán sỉ ghi "Bán sỉ"
TEN_LOAI_HINH = {"nguoi_tieu_dung": "Bán cho người tiêu dùng", "ban_si": "Bán sỉ"}


@dataclass
class DongPhieuBan:
    """Một dòng hàng gửi lên khi lưu phiếu. Mỗi sản phẩm chỉ một dòng."""
    san_pham_id: int
    so_luong: float
    # Đơn vị bán: để trống là đơn vị chính, còn lại là tên đơn vị quy đổi (thùng, lốc...)
    ten_don_vi: str = ""
    # Đơn giá: để trống (None) là lấy giá bảng giá bán lẻ hiện tại; có số thì dùng đúng số đó
    don_gia: float = None


@dataclass
class PhieuBan:
    """Phiếu bán. khach_hang_id để trống (None) nghĩa là không ghi khách hàng."""
    # id nội bộ của khách hàng (đối tác có tick khách hàng); None là không chọn khách
    khach_hang_id: int = None
    # Ghi chú của cả phiếu, có thể để trống (ví dụ: giao buổi sáng)
    ghi_chu: str = ""
    # Loại hình chọn lúc tạo phiếu ("nguoi_tieu_dung" hoặc "ban_si"), không đổi được sau đó
    loai_hinh: str = "nguoi_tieu_dung"
    # Các trường dưới đây do chương trình tự điền khi lưu
    id: int = None
    ma_phieu: str = ""
    ngay_gio: str = ""
    trang_thai: str = "dat_hang"
    # Danh sách dòng hàng (các DongPhieuBan). None là không đụng đến dòng hàng đã lưu;
    # có danh sách (kể cả rỗng) thì thay toàn bộ dòng hàng của phiếu bằng danh sách này.
    cac_dong: list = None

    def kiem_tra(self):
        """Làm sạch dữ liệu nhập. Sai thì báo lỗi."""
        # Khách hàng để trống (None, rỗng hoặc 0) nghĩa là không chọn khách
        if self.khach_hang_id in (None, "", 0):
            self.khach_hang_id = None
        else:
            try:
                self.khach_hang_id = int(self.khach_hang_id)
            except (TypeError, ValueError):
                raise ValueError("Khách hàng không hợp lệ.")
        # Ghi chú: bỏ khoảng trắng thừa ở hai đầu; để trống cũng được
        self.ghi_chu = (self.ghi_chu or "").strip()
        # Quy tắc: loại hình phải là bán cho người tiêu dùng hoặc bán sỉ
        if self.loai_hinh not in TEN_LOAI_HINH:
            raise ValueError("Loại hình phải là bán cho người tiêu dùng hoặc bán sỉ.")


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


# ---------------------------------------------------------------- Làm tròn

def lam_tron_len(so, so_le=0):
    """Làm tròn đến so_le chữ số thập phân; từ một nửa trở lên thì làm tròn lên (số không âm).
    round(..., 6) bỏ sai số rất nhỏ của số thập phân trước khi làm tròn."""
    he = 10 ** so_le
    return math.floor(round(so * he, 6) + 0.5) / he


def doc_so_thuc(gia_tri, cau_loi):
    """Đổi giá trị gửi lên thành số hữu hạn; sai thì báo lỗi bằng câu cau_loi."""
    try:
        so = float(gia_tri)
    except (TypeError, ValueError):
        raise ValueError(cau_loi)
    if not math.isfinite(so):
        raise ValueError(cau_loi)
    return so


# ---------------------------------------------------------------- Giá bán lẻ hiện tại

def lay_gia_ban_hien_tai(ket_noi, san_pham_id, khoa_don_vi):
    """Giá của một đơn vị trong bảng giá bán lẻ hiện tại: trả về (giá hoặc None, đã tick không bán).
    khoa_don_vi để trống là đơn vị chính, còn lại là tên đơn vị quy đổi (đúng như lưu ở bảng giá)."""
    dong = ket_noi.execute(
        """SELECT g.gia, g.khong_ban
           FROM bang_gia_dong g JOIN bang_gia b ON b.id = g.bang_gia_id
           WHERE b.ma_mac_dinh = 'ban_le' AND g.san_pham_id = ? AND g.ten_don_vi = ?""",
        (san_pham_id, khoa_don_vi),
    ).fetchone()
    return (None, False) if dong is None else (dong["gia"], bool(dong["khong_ban"]))


def lay_gia_dang_ban(ket_noi, san_pham_id, ten_san_pham, la_don_vi_chinh, ten_don_vi):
    """Giá bán lẻ hiện tại để bán một đơn vị. Đơn vị quy đổi chưa có giá hoặc đã tick không bán thì không bán
    được (báo lỗi). Đơn vị chính chưa có giá thì trả về None (người dùng phải nhập tay đơn giá)."""
    gia, khong_ban = lay_gia_ban_hien_tai(ket_noi, san_pham_id, "" if la_don_vi_chinh else ten_don_vi)
    if not la_don_vi_chinh and (gia is None or khong_ban):
        raise ValueError(f'Đơn vị "{ten_don_vi}" của "{ten_san_pham}" chưa có giá bán lẻ hoặc không bán.')
    return gia


# ---------------------------------------------------------------- Dòng hàng

def doc_cac_dong(ket_noi, phieu_id):
    """Các dòng hàng của một phiếu, theo thứ tự trên form. Đọc từ ảnh chụp đã lưu, không tính lại theo giá hiện tại."""
    cac_dong = []
    for dong in ket_noi.execute(
        "SELECT * FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ? ORDER BY thu_tu", (phieu_id,)
    ):
        he_so = dong["he_so_quy_doi"]
        cac_dong.append({
            "stt": dong["thu_tu"],
            "san_pham_id": dong["san_pham_id"],
            "ma_san_pham": dong["ma_san_pham"],
            "ten_san_pham": dong["ten_san_pham"],
            "ten_don_vi": dong["ten_don_vi"],
            "la_don_vi_chinh": bool(dong["la_don_vi_chinh"]),
            "ten_don_vi_chinh": dong["ten_don_vi_chinh"],
            "he_so_quy_doi": he_so,
            "so_luong": dong["so_luong"],
            "don_gia_bang_gia": dong["don_gia_bang_gia"],
            "don_gia": dong["don_gia"],
            "thanh_tien": int(round(dong["thanh_tien"])),
            # Dòng nhỏ cho đơn vị quy đổi: số lượng và giá theo đơn vị chính (ví dụ 12 chai, 20.000)
            "so_luong_don_vi_chinh": round(dong["so_luong"] * he_so, 6),
            "don_gia_don_vi_chinh": round(dong["don_gia"] / he_so, 2),
        })
    return cac_dong


def chuan_bi_cac_dong(ket_noi, phieu_id, cac_dong):
    """Kiểm tra các dòng hàng gửi lên và tính sẵn đơn giá, thành tiền, ảnh chụp của từng dòng. Chưa ghi gì.
    Dòng cùng sản phẩm, cùng đơn vị với dòng đã lưu thì giữ ảnh chụp cũ; dòng mới hoặc đổi đơn vị lấy dữ liệu hiện tại."""
    # Các dòng đã lưu của phiếu, tra theo id sản phẩm
    cu_theo_san_pham = {}
    if phieu_id is not None:
        for dong in ket_noi.execute("SELECT * FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ?", (phieu_id,)):
            cu_theo_san_pham[dong["san_pham_id"]] = dong

    da_co = set()
    ket_qua = []
    for vi_tri, dong in enumerate(cac_dong, start=1):
        # Nhận cả dict (từ giao diện) lẫn object
        if not isinstance(dong, DongPhieuBan):
            dong = DongPhieuBan(**dong)

        # Sản phẩm phải tồn tại, và mỗi sản phẩm chỉ một dòng
        sp = ket_noi.execute(
            "SELECT id, ten_san_pham, don_vi_tinh_chinh FROM san_pham WHERE id = ?", (dong.san_pham_id,)
        ).fetchone()
        if sp is None:
            raise ValueError(f"Dòng {vi_tri}: không tìm thấy sản phẩm.")
        ten_sp = sp["ten_san_pham"]
        if sp["id"] in da_co:
            raise ValueError(f'Sản phẩm "{ten_sp}" xuất hiện ở nhiều dòng, mỗi sản phẩm chỉ được một dòng.')
        da_co.add(sp["id"])

        # Quy tắc: số lượng phải là số lớn hơn 0
        cau_loi_so_luong = f'Số lượng của "{ten_sp}" phải là số lớn hơn 0.'
        so_luong = doc_so_thuc(dong.so_luong, cau_loi_so_luong)
        if so_luong <= 0:
            raise ValueError(cau_loi_so_luong)

        # Quy tắc: đơn giá nếu có thì phải là số không âm (để trống là lấy giá bảng giá)
        don_gia_gui = None
        if dong.don_gia is not None and dong.don_gia != "":
            cau_loi_gia = f'Đơn giá của "{ten_sp}" phải là số không âm.'
            don_gia_gui = doc_so_thuc(dong.don_gia, cau_loi_gia)
            if don_gia_gui < 0:
                raise ValueError(cau_loi_gia)

        # Đơn vị bán: để trống hoặc trùng đơn vị chính là đơn vị chính; còn lại phải là đơn vị quy đổi của sản phẩm
        ten_chinh = sp["don_vi_tinh_chinh"]
        ten_gui = (dong.ten_don_vi or "").strip()
        if ten_gui == "" or ten_gui.lower() == ten_chinh.lower():
            la_chinh, ten_don_vi, he_so = True, ten_chinh, 1.0
        else:
            cac_don_vi = ket_noi.execute(
                "SELECT ten_don_vi, he_so_quy_doi FROM don_vi_chuyen_doi WHERE san_pham_id = ?", (sp["id"],)
            ).fetchall()
            khop = next((d for d in cac_don_vi if d["ten_don_vi"].lower() == ten_gui.lower()), None)
            if khop is None:
                raise ValueError(f'Sản phẩm "{ten_sp}" không có đơn vị "{ten_gui}".')
            la_chinh, ten_don_vi, he_so = False, khop["ten_don_vi"], khop["he_so_quy_doi"]

        cu = cu_theo_san_pham.get(sp["id"])
        giu_nguyen = (
            cu is not None and bool(cu["la_don_vi_chinh"]) == la_chinh
            and cu["ten_don_vi"].lower() == ten_don_vi.lower()
        )
        if giu_nguyen:
            # Dòng không đổi sản phẩm hay đơn vị: giữ ảnh chụp cũ (mã, tên, hệ số, giá bảng giá lúc đó)
            ma_sp, ten_ct, ten_chinh_ct = cu["ma_san_pham"], cu["ten_san_pham"], cu["ten_don_vi_chinh"]
            ten_don_vi, he_so, gia_bang_gia = cu["ten_don_vi"], cu["he_so_quy_doi"], cu["don_gia_bang_gia"]
            if don_gia_gui is None:
                # Xóa trắng đơn giá nghĩa là lấy lại giá bảng giá hiện tại
                gia_bang_gia = lay_gia_dang_ban(ket_noi, sp["id"], ten_sp, la_chinh, ten_don_vi)
                if gia_bang_gia is None:
                    raise ValueError(f'Sản phẩm "{ten_sp}" chưa có giá bán lẻ, hãy nhập đơn giá.')
                don_gia = gia_bang_gia
            else:
                don_gia = don_gia_gui
        else:
            # Dòng mới hoặc đổi đơn vị: chụp lại mã, tên và giá bảng giá hiện tại
            ma_dong = ket_noi.execute(
                "SELECT ma FROM ma_san_pham WHERE san_pham_id = ? ORDER BY rowid LIMIT 1", (sp["id"],)
            ).fetchone()
            ma_sp = ma_dong["ma"] if ma_dong else ""
            ten_ct, ten_chinh_ct = ten_sp, ten_chinh
            gia_bang_gia = lay_gia_dang_ban(ket_noi, sp["id"], ten_sp, la_chinh, ten_don_vi)
            don_gia = don_gia_gui if don_gia_gui is not None else gia_bang_gia
            if don_gia is None:
                raise ValueError(f'Sản phẩm "{ten_sp}" chưa có giá bán lẻ, hãy nhập đơn giá.')

        # Làm tròn: đơn giá 2 số lẻ, thành tiền đến đồng
        don_gia = lam_tron_len(don_gia, 2)
        ket_qua.append({
            "san_pham_id": sp["id"], "ma_san_pham": ma_sp, "ten_san_pham": ten_ct,
            "ten_don_vi_chinh": ten_chinh_ct, "ten_don_vi": ten_don_vi, "la_don_vi_chinh": int(la_chinh),
            "he_so_quy_doi": he_so, "so_luong": so_luong, "don_gia_bang_gia": gia_bang_gia,
            "don_gia": don_gia, "thanh_tien": lam_tron_len(don_gia * so_luong, 0),
        })
    return ket_qua


def ghi_cac_dong(ket_noi, phieu_id, loai_hinh, cac_dong):
    """Thay toàn bộ dòng hàng của phiếu bằng danh sách cac_dong (đã kiểm tra trước khi ghi nên báo lỗi thì chưa ghi gì)."""
    if cac_dong and loai_hinh != "nguoi_tieu_dung":
        raise ValueError("Phiếu bán sỉ chưa có dòng hàng, sẽ làm ở bước sau.")
    cac_dong_chuan_bi = chuan_bi_cac_dong(ket_noi, phieu_id, cac_dong)
    ket_noi.execute("DELETE FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ?", (phieu_id,))
    for thu_tu, d in enumerate(cac_dong_chuan_bi, start=1):
        ket_noi.execute(
            """INSERT INTO chi_tiet_phieu_ban
               (phieu_ban_id, thu_tu, san_pham_id, ma_san_pham, ten_san_pham, ten_don_vi_chinh, ten_don_vi,
                la_don_vi_chinh, he_so_quy_doi, so_luong, don_gia_bang_gia, don_gia, thanh_tien)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (phieu_id, thu_tu, d["san_pham_id"], d["ma_san_pham"], d["ten_san_pham"], d["ten_don_vi_chinh"],
             d["ten_don_vi"], d["la_don_vi_chinh"], d["he_so_quy_doi"], d["so_luong"], d["don_gia_bang_gia"],
             d["don_gia"], d["thanh_tien"]),
        )


# ---------------------------------------------------------------- Đọc phiếu

# Câu lệnh đọc phiếu kèm mã và tên khách hàng, số dòng và tổng thanh toán
CAU_LENH_DOC_PHIEU = """
    SELECT p.id, p.ma_phieu, p.ngay_gio, p.trang_thai, p.loai_hinh, p.khach_hang_id, p.ghi_chu,
           d.ma_doi_tac, d.ten_doi_tac,
           (SELECT COUNT(*) FROM chi_tiet_phieu_ban c WHERE c.phieu_ban_id = p.id) AS so_dong,
           (SELECT COALESCE(SUM(c.thanh_tien), 0) FROM chi_tiet_phieu_ban c WHERE c.phieu_ban_id = p.id)
               AS tong_thanh_toan
    FROM phieu_ban p LEFT JOIN doi_tac d ON d.id = p.khach_hang_id
"""


def dong_thanh_phieu(dong):
    """Đổi một dòng đọc từ cơ sở dữ liệu thành dict của phiếu. Không có khách hàng thì mã và tên khách để trống."""
    co_khach = dong["khach_hang_id"] is not None
    return {
        "id": dong["id"],
        "ma_phieu": dong["ma_phieu"],
        "ngay_gio": dong["ngay_gio"],
        "trang_thai": dong["trang_thai"],
        "ten_trang_thai": TEN_TRANG_THAI_PHIEU[dong["trang_thai"]],
        "loai_hinh": dong["loai_hinh"],
        "ten_loai_hinh": TEN_LOAI_HINH[dong["loai_hinh"]],
        "khach_hang_id": dong["khach_hang_id"],
        "ma_khach_hang": dong["ma_doi_tac"] if co_khach else "",
        "ten_khach_hang": dong["ten_doi_tac"] if co_khach else "",
        "ghi_chu": dong["ghi_chu"],
        "so_dong": dong["so_dong"],
        "tong_thanh_toan": int(round(dong["tong_thanh_toan"])),
    }


def doc_phieu_ban(ket_noi, phieu_id):
    """Một phiếu bán (kèm các dòng hàng) theo id nội bộ; không có thì trả về None."""
    dong = ket_noi.execute(CAU_LENH_DOC_PHIEU + " WHERE p.id = ?", (phieu_id,)).fetchone()
    if dong is None:
        return None
    phieu = dong_thanh_phieu(dong)
    phieu["cac_dong"] = doc_cac_dong(ket_noi, phieu_id)
    return phieu


def tim_kiem_phieu_ban(ket_noi, tu_khoa="", trang_thai=""):
    """Danh sách phiếu bán (không kèm dòng hàng), mới nhất lên trước. tu_khoa tìm trong mã phiếu, loại hình,
    mã và tên khách hàng, ghi chú (không phân biệt hoa thường); trang_thai để trống là lấy mọi trạng thái."""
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
        van_ban = " ".join([
            phieu["ma_phieu"], phieu["ten_loai_hinh"], phieu["ma_khach_hang"], phieu["ten_khach_hang"], phieu["ghi_chu"],
        ]).lower()
        if tu_khoa in van_ban:
            ket_qua.append(phieu)
    return ket_qua


# ---------------------------------------------------------------- Lưu, sửa, hủy

def luu_phieu_ban_moi(phieu, thoi_diem=None):
    """Lưu một phiếu bán mới: tự tạo mã phiếu, ghi ngày giờ lúc tạo, trạng thái Đặt hàng, kèm các dòng hàng
    (nếu có). Trả về id nội bộ. Có lỗi thì không ghi gì cả."""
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
            """INSERT INTO phieu_ban (ma_phieu, ngay_gio, trang_thai, loai_hinh, khach_hang_id, ghi_chu)
               VALUES (?, ?, 'dat_hang', ?, ?, ?)""",
            (ma_phieu, ngay_gio, phieu.loai_hinh, phieu.khach_hang_id, phieu.ghi_chu),
        )
        phieu_id = con_tro.lastrowid
        if phieu.cac_dong:
            ghi_cac_dong(ket_noi, phieu_id, phieu.loai_hinh, phieu.cac_dong)
        ket_noi.commit()
        phieu.id = phieu_id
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
    sửa được khách hàng, ghi chú và dòng hàng (nếu phieu.cac_dong khác None); mã phiếu, ngày giờ và loại hình giữ nguyên."""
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
        # Loại hình không đổi: bỏ qua loại hình trong dữ liệu gửi lên, giữ loại hình đã lưu
        ket_noi.execute(
            "UPDATE phieu_ban SET khach_hang_id = ?, ghi_chu = ? WHERE id = ?",
            (phieu.khach_hang_id, phieu.ghi_chu, phieu.id),
        )
        # Có gửi danh sách dòng hàng thì thay toàn bộ dòng hàng; không gửi (None) thì giữ nguyên
        if phieu.cac_dong is not None:
            ghi_cac_dong(ket_noi, phieu.id, cu["loai_hinh"], phieu.cac_dong)
        ket_noi.commit()
        phieu.ma_phieu = cu["ma_phieu"]
        phieu.ngay_gio = cu["ngay_gio"]
        phieu.trang_thai = cu["trang_thai"]
        phieu.loai_hinh = cu["loai_hinh"]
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


# ---------------------------------------------------------------- Tìm sản phẩm để bán

def tim_san_pham_de_ban(ket_noi, tu_khoa, so_ket_qua_toi_da=20):
    """Tìm sản phẩm để thêm vào dòng hàng của phiếu bán lẻ. tu_khoa tìm trong tên và mã (mã sản phẩm hoặc mã
    đơn vị quy đổi), không phân biệt hoa thường; chỉ lấy sản phẩm đang bán. Khớp đúng nguyên mã (quét máy)
    thì xếp lên đầu và ghi khop_ma_chinh_xac. Mỗi sản phẩm kèm các đơn vị bán được: đơn vị chính (giá có thể trống)
    và các đơn vị quy đổi đã có giá bán lẻ, chưa tick không bán."""
    tu_khoa = " ".join((tu_khoa or "").split()).lower()
    if tu_khoa == "":
        return []

    # Mã sản phẩm và mã của các đơn vị quy đổi, theo từng sản phẩm
    ma_san_pham = {}
    for dong in ket_noi.execute("SELECT san_pham_id, ma FROM ma_san_pham ORDER BY rowid"):
        ma_san_pham.setdefault(dong["san_pham_id"], []).append(dong["ma"])
    don_vi_quy_doi = {}
    ma_don_vi = {}
    for dong in ket_noi.execute(
        "SELECT san_pham_id, ma_don_vi, ten_don_vi, he_so_quy_doi FROM don_vi_chuyen_doi ORDER BY rowid"
    ):
        don_vi_quy_doi.setdefault(dong["san_pham_id"], []).append(dong)
        ma_don_vi.setdefault(dong["san_pham_id"], []).append(dong["ma_don_vi"])

    # Giá của mọi đơn vị trong bảng giá bán lẻ: {(id sản phẩm, tên đơn vị quy đổi hoặc "" là đơn vị chính): (giá, không bán)}
    bang_gia = {}
    for dong in ket_noi.execute(
        """SELECT g.san_pham_id, g.ten_don_vi, g.gia, g.khong_ban
           FROM bang_gia_dong g JOIN bang_gia b ON b.id = g.bang_gia_id
           WHERE b.ma_mac_dinh = 'ban_le'"""
    ):
        bang_gia[(dong["san_pham_id"], dong["ten_don_vi"])] = (dong["gia"], bool(dong["khong_ban"]))

    ket_qua = []
    for sp in ket_noi.execute("SELECT id, ten_san_pham, don_vi_tinh_chinh FROM san_pham WHERE dang_ban = 1"):
        cac_ma = ma_san_pham.get(sp["id"], []) + ma_don_vi.get(sp["id"], [])
        khop_chinh_xac = any(ma.lower() == tu_khoa for ma in cac_ma)
        khop_mot_phan = tu_khoa in sp["ten_san_pham"].lower() or any(tu_khoa in ma.lower() for ma in cac_ma)
        if not (khop_chinh_xac or khop_mot_phan):
            continue

        # Đơn vị bán được: đơn vị chính luôn có; đơn vị quy đổi chỉ có khi đã có giá và chưa tick không bán
        cac_don_vi = [{
            "ten_don_vi": sp["don_vi_tinh_chinh"], "la_don_vi_chinh": True, "he_so_quy_doi": 1,
            "gia": bang_gia.get((sp["id"], ""), (None, False))[0],
        }]
        for dv in don_vi_quy_doi.get(sp["id"], []):
            gia, khong_ban = bang_gia.get((sp["id"], dv["ten_don_vi"]), (None, False))
            if gia is not None and not khong_ban:
                cac_don_vi.append({
                    "ten_don_vi": dv["ten_don_vi"], "la_don_vi_chinh": False,
                    "he_so_quy_doi": dv["he_so_quy_doi"], "gia": gia,
                })
        ket_qua.append({
            "san_pham_id": sp["id"],
            "ma_san_pham": (ma_san_pham.get(sp["id"]) or [""])[0],
            "ten_san_pham": sp["ten_san_pham"],
            "don_vi_chinh": sp["don_vi_tinh_chinh"],
            "khop_ma_chinh_xac": khop_chinh_xac,
            "cac_don_vi": cac_don_vi,
        })

    # Khớp đúng nguyên mã lên đầu, rồi xếp theo tên
    ket_qua.sort(key=lambda s: (not s["khop_ma_chinh_xac"], s["ten_san_pham"].lower()))
    return ket_qua[:so_ket_qua_toi_da]


# ---------------------------------------------------------------- Giá vốn cho dòng hàng

def doc_gia_von_cac_san_pham(ket_noi, cac_san_pham_id):
    """Giá vốn bình quân (tính cho 1 đơn vị chính) và gợi ý nhập gần nhất của các sản phẩm đã cho, để trang
    phiếu bán hiện gợi ý khi di chuột và cảnh báo giá bán thấp hơn giá vốn. Sản phẩm chưa nhập hàng hoặc không
    có thì cả hai để trống (None). Trả về {id sản phẩm: {"gia_von": ..., "goi_y": ...}}."""
    gia_von = tinh_gia_von(ket_noi)
    goi_y = goi_y_nhap_gan_nhat(ket_noi)
    return {
        san_pham_id: {"gia_von": gia_von.get(san_pham_id), "goi_y": goi_y.get(san_pham_id)}
        for san_pham_id in cac_san_pham_id
    }
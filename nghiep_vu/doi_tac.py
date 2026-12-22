# dataclass: giúp tạo class chứa dữ liệu gọn hơn (tự viết sẵn phần khởi tạo)
import re
from dataclasses import dataclass

# Hàm mở kết nối cơ sở dữ liệu (viết ở file co_so_du_lieu.py)
from nghiep_vu.co_so_du_lieu import mo_ket_noi

# Ba tab thêm hồ sơ: mỗi tab có tiền tố mã và bộ đếm riêng trong bảng bo_dem.
# Thêm ở tab nhà cung cấp thì mã tự tạo là NCCxxxx, thêm ở tab khách hàng thì là KHxxxx,
# thêm ở tab nhân viên thì là NVxxxx, bất kể các ô tick còn lại.
TIEN_TO_MA = {
    "nha_cung_cap": ("NCC", "ma_ncc"),
    "khach_hang": ("KH", "ma_kh"),
    "nhan_vien": ("NV", "ma_nv"),
}


# Chức danh của nhân viên (chỉ dành cho đối tượng nội bộ): mã lưu trong cơ sở dữ liệu -> tên hiển thị.
# Hiện chỉ mang tính tượng trưng, chưa dùng để phân quyền. Để trống cũng được.
CHUC_DANH = {
    "ke_toan": "Kế toán",
    "admin": "Admin",
    "nhan_vien_ban_hang": "Nhân viên bán hàng",
}


# Nhóm khách hàng (chỉ dành cho khách hàng): mã lưu trong cơ sở dữ liệu -> tên hiển thị.
# Để trống cũng được.
NHOM_KHACH_HANG = {
    "khach_si": "Khách sỉ",
    "doanh_nghiep": "Doanh nghiệp",
    "dai_ly": "Đại lý",
    "cua_hang": "Cửa hàng",
    "tieu_dung": "Tiêu dùng",
}


def la_chuoi_so(chuoi):
    """Đúng khi chuỗi chỉ gồm các chữ số 0-9 (chuỗi rỗng không tính)."""
    return re.fullmatch(r"[0-9]+", chuoi) is not None


@dataclass
class DoiTac:
    """Một đối tác: nhà cung cấp, khách hàng hoặc đối tượng nội bộ (có thể thuộc nhiều loại).
    Mỗi đối tác chỉ có MỘT hồ sơ và MỘT mã. Chỉ tên là bắt buộc,
    mã để trống thì lúc lưu sẽ tự tạo NCCxxxx hoặc KHxxxx theo tab."""
    ten_doi_tac: str
    # Mã duy nhất của đối tác (khác với id nội bộ)
    ma_doi_tac: str = ""
    # Không được trùng giữa các đối tác; để trống được
    ma_so_thue: str = ""
    dia_chi: str = ""
    so_dien_thoai: str = ""
    email: str = ""
    ghi_chu: str = ""
    # Các ô tick: đang giao dịch (bỏ tick là ngừng giao dịch) và các loại của đối tác.
    # Phải tick ít nhất một trong ba ô khách hàng, nhà cung cấp, nội bộ.
    dang_giao_dich: bool = True
    la_khach_hang: bool = False
    la_nha_cung_cap: bool = False
    la_noi_bo: bool = False
    # Nhóm khách hàng (mã trong NHOM_KHACH_HANG) hoặc để trống; chỉ khách hàng mới có nhóm
    nhom_khach_hang: str = ""
    # Chỉ dành cho nhân viên (đối tượng nội bộ): đơn vị (nơi đang làm việc, nhập tự do) và chức danh (mã trong CHUC_DANH).
    # Để trống được
    don_vi: str = ""
    chuc_danh: str = ""
    # id nội bộ trong cơ sở dữ liệu; là None khi chưa được lưu
    id: int = None
    # Chỉ để hiển thị, không lưu: tổng giá trị các phiếu đã hoàn thành của đối tác này
    # (phiếu nhập từ nhà cung cấp + phiếu bán cho khách hàng). Tính lúc đọc.
    tong_giao_dich: int = 0
    # Công nợ: chưa làm nên luôn để trống (None)
    cong_no: float = None
    # Tab đang thêm hoặc sửa hồ sơ. Chỉ dùng để chọn tiền tố khi tự tạo mã, không lưu vào cơ sở dữ liệu
    tab: str = "nha_cung_cap"

    def kiem_tra(self):
        """Làm sạch và kiểm tra. Sai thì báo lỗi."""
        # Quy tắc: bắt buộc có tên đối tác
        self.ten_doi_tac = self.ten_doi_tac.strip()
        if not self.ten_doi_tac:
            raise ValueError("Chưa nhập tên đối tác.")

        # Cắt khoảng trắng thừa ở các trường chữ còn lại
        self.ma_doi_tac = self.ma_doi_tac.strip()
        self.ma_so_thue = self.ma_so_thue.strip()
        self.dia_chi = self.dia_chi.strip()
        self.so_dien_thoai = self.so_dien_thoai.strip()
        self.email = self.email.strip()
        self.ghi_chu = self.ghi_chu.strip()

        # Quy tắc: mã số thuế và số điện thoại (nếu có) phải là chuỗi số
        if self.ma_so_thue and not la_chuoi_so(self.ma_so_thue):
            raise ValueError("Mã số thuế chỉ được gồm các chữ số.")
        if self.so_dien_thoai and not la_chuoi_so(self.so_dien_thoai):
            raise ValueError("Số điện thoại chỉ được gồm các chữ số.")

        # Đảm bảo các ô tick là đúng/sai
        self.dang_giao_dich = bool(self.dang_giao_dich)
        self.la_khach_hang = bool(self.la_khach_hang)
        self.la_nha_cung_cap = bool(self.la_nha_cung_cap)
        self.la_noi_bo = bool(self.la_noi_bo)

        # Quy tắc: phải thuộc ít nhất một loại
        if not (self.la_khach_hang or self.la_nha_cung_cap or self.la_noi_bo):
            raise ValueError("Phải chọn ít nhất một loại: khách hàng, nhà cung cấp hoặc đối tượng nội bộ.")

        # Quy tắc: nhóm khách hàng để trống hoặc là một trong các nhóm có sẵn, và chỉ dành cho khách hàng
        self.nhom_khach_hang = (self.nhom_khach_hang or "").strip()
        if self.nhom_khach_hang:
            if self.nhom_khach_hang not in NHOM_KHACH_HANG:
                raise ValueError("Nhóm khách hàng phải chọn một trong: " + ", ".join(NHOM_KHACH_HANG.values()) + ".")
            if not self.la_khach_hang:
                raise ValueError("Chỉ khách hàng mới có nhóm khách hàng.")

        # Quy tắc: đơn vị và chức danh chỉ dành cho đối tượng nội bộ; chức danh để trống hoặc là một trong các chức danh có sẵn
        self.don_vi = (self.don_vi or "").strip()
        self.chuc_danh = (self.chuc_danh or "").strip()
        if self.chuc_danh and self.chuc_danh not in CHUC_DANH:
            raise ValueError("Chức danh phải chọn một trong: " + ", ".join(CHUC_DANH.values()) + ".")
        if (self.don_vi or self.chuc_danh) and not self.la_noi_bo:
            raise ValueError("Chỉ đối tượng nội bộ (nhân viên) mới có đơn vị và chức danh.")

        # Quy tắc: tab phải là một trong các tab
        if self.tab not in TIEN_TO_MA:
            raise ValueError("Tab không hợp lệ.")


def kiem_tra_khong_trung(ket_noi, doi_tac):
    """Báo lỗi nếu mã hoặc mã số thuế đã được dùng cho đối tác khác.
    Đối tác mới (id là None) thì so với tất cả; đang sửa thì bỏ qua chính nó.
    Mã hoặc mã số thuế để trống thì không cần kiểm tra."""
    # Kiểm tra mã đối tác
    if doi_tac.ma_doi_tac:
        dong = ket_noi.execute(
            "SELECT ten_doi_tac FROM doi_tac WHERE ma_doi_tac = ? AND id IS NOT ?",
            (doi_tac.ma_doi_tac, doi_tac.id),
        ).fetchone()
        if dong is not None:
            raise ValueError(
                f'Mã {doi_tac.ma_doi_tac} đã được dùng cho đối tác "{dong["ten_doi_tac"]}".'
            )

    # Kiểm tra mã số thuế
    if doi_tac.ma_so_thue:
        dong = ket_noi.execute(
            "SELECT ten_doi_tac FROM doi_tac WHERE ma_so_thue = ? AND id IS NOT ?",
            (doi_tac.ma_so_thue, doi_tac.id),
        ).fetchone()
        if dong is not None:
            raise ValueError(
                f'Mã số thuế {doi_tac.ma_so_thue} đã được dùng cho đối tác "{dong["ten_doi_tac"]}".'
            )


def tao_ma_doi_tac_moi(ket_noi, tab):
    """Lấy số tiếp theo từ bộ đếm của tab và tạo mã dạng NCC0001 hoặc KH0001.
    Bộ đếm chỉ tăng, không lùi."""
    tien_to, ten_bo_dem = TIEN_TO_MA[tab]
    while True:
        # Tăng bộ đếm lên 1 rồi đọc số mới
        ket_noi.execute("UPDATE bo_dem SET gia_tri = gia_tri + 1 WHERE ten = ?", (ten_bo_dem,))
        dong = ket_noi.execute("SELECT gia_tri FROM bo_dem WHERE ten = ?", (ten_bo_dem,)).fetchone()
        # Ghép thành mã đủ 4 chữ số, ví dụ 1 thành NCC0001
        ma = f"{tien_to}{dong['gia_tri']:04d}"
        # Nếu mã này chưa ai dùng thì lấy luôn; đã dùng (ai đó tự gõ) thì thử số kế tiếp
        da_dung = ket_noi.execute(
            "SELECT 1 FROM doi_tac WHERE ma_doi_tac = ?", (ma,)
        ).fetchone()
        if da_dung is None:
            return ma


def luu_doi_tac_moi(doi_tac):
    """Lưu một đối tác mới vào cơ sở dữ liệu. Trả về id nội bộ."""
    # Kiểm tra và làm sạch dữ liệu (sai thì báo lỗi và dừng ngay tại đây)
    doi_tac.kiem_tra()

    # Nhớ lại là mã có do máy tự tạo không, để trả về như cũ nếu việc lưu bị lỗi
    tu_tao_ma = not doi_tac.ma_doi_tac

    ket_noi = mo_ket_noi()
    try:
        # Kiểm tra trùng mã và mã số thuế (chỉ làm lúc lưu)
        kiem_tra_khong_trung(ket_noi, doi_tac)

        # Mã để trống thì tự tạo theo tab; có rồi thì giữ nguyên
        if tu_tao_ma:
            doi_tac.ma_doi_tac = tao_ma_doi_tac_moi(ket_noi, doi_tac.tab)

        # Ghi vào bảng. Mã số thuế để trống thì lưu NULL (không lưu chuỗi rỗng,
        # vì chuỗi rỗng của hai đối tác sẽ bị coi là trùng nhau)
        con_tro = ket_noi.execute(
            """INSERT INTO doi_tac
               (ma_doi_tac, ten_doi_tac, ma_so_thue, dia_chi, so_dien_thoai, email, ghi_chu,
                dang_giao_dich, la_khach_hang, la_nha_cung_cap, la_noi_bo, nhom_khach_hang, don_vi, chuc_danh)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (doi_tac.ma_doi_tac, doi_tac.ten_doi_tac, doi_tac.ma_so_thue or None, doi_tac.dia_chi,
             doi_tac.so_dien_thoai, doi_tac.email, doi_tac.ghi_chu, int(doi_tac.dang_giao_dich),
             int(doi_tac.la_khach_hang), int(doi_tac.la_nha_cung_cap), int(doi_tac.la_noi_bo),
             doi_tac.nhom_khach_hang, doi_tac.don_vi, doi_tac.chuc_danh),
        )
        # Ghi nhớ id vào object để nơi gọi hàm dùng được ngay
        doi_tac.id = con_tro.lastrowid

        # Mọi bước thành công thì mới lưu thật vào file
        ket_noi.commit()
        return doi_tac.id
    except Exception:
        # Có lỗi thì hủy hết; đồng thời trả id và mã tự tạo về như cũ vì chưa lưu thật
        ket_noi.rollback()
        doi_tac.id = None
        if tu_tao_ma:
            doi_tac.ma_doi_tac = ""
        raise
    finally:
        # Dù thành công hay lỗi đều đóng kết nối
        ket_noi.close()


def luu_sua_doi_tac(doi_tac):
    """Lưu thay đổi của một đối tác đã có trong cơ sở dữ liệu (object phải có id)."""
    # Đối tác chưa từng được lưu thì chưa có id, không thể sửa
    if doi_tac.id is None:
        raise ValueError("Đối tác chưa được lưu nên không thể sửa.")

    # Kiểm tra và làm sạch dữ liệu (sai thì báo lỗi và dừng ngay tại đây)
    doi_tac.kiem_tra()

    # Nhớ lại là mã có đang để trống không, để trả về như cũ nếu việc lưu bị lỗi
    tu_tao_ma = not doi_tac.ma_doi_tac

    ket_noi = mo_ket_noi()
    try:
        # Đối tác cần sửa phải còn tồn tại
        con_ton_tai = ket_noi.execute(
            "SELECT 1 FROM doi_tac WHERE id = ?", (doi_tac.id,)
        ).fetchone()
        if con_ton_tai is None:
            raise ValueError("Không tìm thấy đối tác cần sửa.")

        # Kiểm tra trùng mã và mã số thuế với đối tác KHÁC (của chính nó thì bỏ qua)
        kiem_tra_khong_trung(ket_noi, doi_tac)

        # Mã để trống thì tự tạo theo tab; có rồi thì giữ nguyên
        if tu_tao_ma:
            doi_tac.ma_doi_tac = tao_ma_doi_tac_moi(ket_noi, doi_tac.tab)

        # Cập nhật dòng của đối tác (mã số thuế để trống thì lưu NULL)
        ket_noi.execute(
            """UPDATE doi_tac SET ma_doi_tac = ?, ten_doi_tac = ?, ma_so_thue = ?, dia_chi = ?,
               so_dien_thoai = ?, email = ?, ghi_chu = ?, dang_giao_dich = ?,
               la_khach_hang = ?, la_nha_cung_cap = ?, la_noi_bo = ?, nhom_khach_hang = ?,
               don_vi = ?, chuc_danh = ? WHERE id = ?""",
            (doi_tac.ma_doi_tac, doi_tac.ten_doi_tac, doi_tac.ma_so_thue or None, doi_tac.dia_chi,
             doi_tac.so_dien_thoai, doi_tac.email, doi_tac.ghi_chu, int(doi_tac.dang_giao_dich),
             int(doi_tac.la_khach_hang), int(doi_tac.la_nha_cung_cap), int(doi_tac.la_noi_bo),
             doi_tac.nhom_khach_hang, doi_tac.don_vi, doi_tac.chuc_danh, doi_tac.id),
        )

        # Mọi bước thành công thì mới lưu thật vào file
        ket_noi.commit()
    except Exception:
        # Có lỗi thì hủy hết, đối tác giữ nguyên như cũ; mã tự tạo được trả về trống
        ket_noi.rollback()
        if tu_tao_ma:
            doi_tac.ma_doi_tac = ""
        raise
    finally:
        # Dù thành công hay lỗi đều đóng kết nối
        ket_noi.close()


def tao_doi_tac_tu_dong(dong):
    """Đổi một dòng đọc từ cơ sở dữ liệu thành object DoiTac."""
    return DoiTac(
        id=dong["id"],
        ma_doi_tac=dong["ma_doi_tac"],
        ten_doi_tac=dong["ten_doi_tac"],
        # Mã số thuế để trống được lưu là NULL (None), đổi lại thành chuỗi rỗng cho thống nhất
        ma_so_thue=dong["ma_so_thue"] or "",
        dia_chi=dong["dia_chi"],
        so_dien_thoai=dong["so_dien_thoai"],
        email=dong["email"],
        ghi_chu=dong["ghi_chu"],
        # Trong cơ sở dữ liệu ô tick lưu là 1 hoặc 0, đổi lại thành đúng/sai
        dang_giao_dich=bool(dong["dang_giao_dich"]),
        la_khach_hang=bool(dong["la_khach_hang"]),
        la_nha_cung_cap=bool(dong["la_nha_cung_cap"]),
        la_noi_bo=bool(dong["la_noi_bo"]),
        nhom_khach_hang=dong["nhom_khach_hang"],
        don_vi=dong["don_vi"],
        chuc_danh=dong["chuc_danh"],
    )


def tinh_tong_giao_dich(ket_noi):
    """Tổng giá trị các phiếu ĐÃ HOÀN THÀNH của từng đối tác, trả về dict {id đối tác: tổng (đồng)}.
    Gồm phiếu nhập (đối tác là nhà cung cấp, thành tiền sau chiết khấu tổng) và phiếu bán
    (đối tác là khách hàng, tổng thanh toán các dòng). Phiếu đặt hàng hoặc đã hủy không tính.
    Số này luôn tính lại từ phiếu, không lưu, nên không bao giờ bị lệch."""
    # Nhập ở đây (không nhập đầu file) vì phieu_nhap.py cũng nhập từ file doi_tac.py
    from nghiep_vu.phieu_nhap import doc_phieu

    tong = {}
    # Phiếu nhập: dùng đúng cách tính thành tiền của phiếu (đã trừ chiết khấu dòng và chiết khấu tổng)
    for dong in ket_noi.execute("SELECT id, nha_cung_cap_id FROM phieu_nhap WHERE trang_thai = 'hoan_thanh'"):
        phieu = doc_phieu(ket_noi, dong["id"])
        tong[dong["nha_cung_cap_id"]] = tong.get(dong["nha_cung_cap_id"], 0) + phieu.thanh_tien()
    # Phiếu bán: cộng thành tiền các dòng; phiếu bán cho người tiêu dùng (không có khách) bỏ qua
    for dong in ket_noi.execute(
        """SELECT p.khach_hang_id, COALESCE(SUM(c.thanh_tien), 0) AS tong
           FROM phieu_ban p JOIN chi_tiet_phieu_ban c ON c.phieu_ban_id = p.id
           WHERE p.trang_thai = 'hoan_thanh' AND p.khach_hang_id IS NOT NULL
           GROUP BY p.khach_hang_id"""
    ):
        tong[dong["khach_hang_id"]] = tong.get(dong["khach_hang_id"], 0) + dong["tong"]
    return {doi_tac_id: int(round(so_tien)) for doi_tac_id, so_tien in tong.items()}


def doc_doi_tac(ket_noi, doi_tac_id, kem_tong_giao_dich=False):
    """Đọc một đối tác theo id nội bộ. Không có thì trả về None.
    kem_tong_giao_dich=True thì điền thêm tổng giao dịch (mặc định không, để các nơi chỉ cần kiểm tra
    đối tác như phiếu nhập, phiếu bán khỏi phải tính)."""
    dong = ket_noi.execute(
        "SELECT * FROM doi_tac WHERE id = ?", (doi_tac_id,)
    ).fetchone()
    if dong is None:
        return None
    doi_tac = tao_doi_tac_tu_dong(dong)
    if kem_tong_giao_dich:
        doi_tac.tong_giao_dich = tinh_tong_giao_dich(ket_noi).get(doi_tac_id, 0)
    return doi_tac


def tim_kiem_doi_tac(ket_noi, tu_khoa="", la_nha_cung_cap=False, la_khach_hang=False,
                     chi_dang_giao_dich=False, la_noi_bo=False):
    """Tìm đối tác theo tên, mã, mã số thuế hoặc số điện thoại. Từ khóa trống thì lấy tất cả.
    Bộ lọc loại: tick nhà cung cấp thì chỉ lấy nhà cung cấp, tick khách hàng thì chỉ lấy khách hàng,
    tick cả hai thì chỉ lấy đối tác có cả hai vai, không tick gì thì lấy tất cả.
    la_noi_bo=True thì chỉ lấy đối tượng nội bộ (nhân viên).
    chi_dang_giao_dich=True: bỏ qua đối tác đã ngừng giao dịch. Kết quả xếp theo tên."""
    # Đổi từ khóa sang chữ thường để tìm không phân biệt hoa thường
    tu_khoa = tu_khoa.strip().lower()

    cac_dong = ket_noi.execute("SELECT * FROM doi_tac").fetchall()
    tong_giao_dich = tinh_tong_giao_dich(ket_noi)

    danh_sach = []
    for dong in cac_dong:
        doi_tac = tao_doi_tac_tu_dong(dong)
        doi_tac.tong_giao_dich = tong_giao_dich.get(doi_tac.id, 0)
        # Cần chỉ lấy đối tác đang giao dịch thì bỏ qua các đối tác đã ngừng
        if chi_dang_giao_dich and not doi_tac.dang_giao_dich:
            continue
        # Bộ lọc loại: đã tick loại nào thì đối tác phải có loại đó
        if la_nha_cung_cap and not doi_tac.la_nha_cung_cap:
            continue
        if la_khach_hang and not doi_tac.la_khach_hang:
            continue
        if la_noi_bo and not doi_tac.la_noi_bo:
            continue
        # Gộp các trường cần tìm thành một chuỗi để tìm từ khóa trong đó
        van_ban = (f"{doi_tac.ten_doi_tac} {doi_tac.ma_doi_tac} "
                   f"{doi_tac.ma_so_thue} {doi_tac.so_dien_thoai}").lower()
        # Từ khóa trống thì luôn khớp
        if tu_khoa in van_ban:
            danh_sach.append(doi_tac)

    # Xếp theo tên đối tác (không phân biệt hoa thường)
    danh_sach.sort(key=lambda d: d.ten_doi_tac.lower())
    return danh_sach


def xoa_doi_tac(doi_tac_id):
    """Xóa cứng một đối tác. Đối tác đã có phiếu nhập hoặc phiếu bán (kể cả phiếu đã hủy)
    thì không cho xóa. Không tìm thấy thì báo lỗi."""
    ket_noi = mo_ket_noi()
    try:
        if ket_noi.execute("SELECT 1 FROM doi_tac WHERE id = ?", (doi_tac_id,)).fetchone() is None:
            raise ValueError("Không tìm thấy đối tác cần xóa.")
        da_phat_sinh = ket_noi.execute(
            """SELECT 1 FROM phieu_nhap WHERE nha_cung_cap_id = ?
               UNION ALL SELECT 1 FROM phieu_ban WHERE khach_hang_id = ?""",
            (doi_tac_id, doi_tac_id),
        ).fetchone()
        if da_phat_sinh is not None:
            raise ValueError("Không thể xóa dữ liệu đã phát sinh.")
        ket_noi.execute("DELETE FROM doi_tac WHERE id = ?", (doi_tac_id,))
        ket_noi.commit()
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()

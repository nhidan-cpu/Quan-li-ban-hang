# dataclass: giúp tạo class chứa dữ liệu gọn hơn (tự viết sẵn phần khởi tạo)
from dataclasses import dataclass

# Hàm mở kết nối cơ sở dữ liệu (viết ở file co_so_du_lieu.py)
from nghiep_vu.co_so_du_lieu import mo_ket_noi

# Hai tab thêm hồ sơ: mỗi tab có tiền tố mã và bộ đếm riêng trong bảng bo_dem.
# Thêm ở tab nhà cung cấp thì mã tự tạo là NCCxxxx, thêm ở tab khách hàng thì là KHxxxx,
# bất kể các ô tick còn lại.
TIEN_TO_MA = {
    "nha_cung_cap": ("NCC", "ma_ncc"),
    "khach_hang": ("KH", "ma_kh"),
}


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
    # id nội bộ trong cơ sở dữ liệu; là None khi chưa được lưu
    id: int = None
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

        # Đảm bảo các ô tick là đúng/sai
        self.dang_giao_dich = bool(self.dang_giao_dich)
        self.la_khach_hang = bool(self.la_khach_hang)
        self.la_nha_cung_cap = bool(self.la_nha_cung_cap)
        self.la_noi_bo = bool(self.la_noi_bo)

        # Quy tắc: phải thuộc ít nhất một loại
        if not (self.la_khach_hang or self.la_nha_cung_cap or self.la_noi_bo):
            raise ValueError("Phải chọn ít nhất một loại: khách hàng, nhà cung cấp hoặc đối tượng nội bộ.")

        # Quy tắc: tab phải là một trong hai tab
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
                dang_giao_dich, la_khach_hang, la_nha_cung_cap, la_noi_bo)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (doi_tac.ma_doi_tac, doi_tac.ten_doi_tac, doi_tac.ma_so_thue or None, doi_tac.dia_chi,
             doi_tac.so_dien_thoai, doi_tac.email, doi_tac.ghi_chu, int(doi_tac.dang_giao_dich),
             int(doi_tac.la_khach_hang), int(doi_tac.la_nha_cung_cap), int(doi_tac.la_noi_bo)),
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
               la_khach_hang = ?, la_nha_cung_cap = ?, la_noi_bo = ? WHERE id = ?""",
            (doi_tac.ma_doi_tac, doi_tac.ten_doi_tac, doi_tac.ma_so_thue or None, doi_tac.dia_chi,
             doi_tac.so_dien_thoai, doi_tac.email, doi_tac.ghi_chu, int(doi_tac.dang_giao_dich),
             int(doi_tac.la_khach_hang), int(doi_tac.la_nha_cung_cap), int(doi_tac.la_noi_bo),
             doi_tac.id),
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
    )


def doc_doi_tac(ket_noi, doi_tac_id):
    """Đọc một đối tác theo id nội bộ. Không có thì trả về None."""
    dong = ket_noi.execute(
        "SELECT * FROM doi_tac WHERE id = ?", (doi_tac_id,)
    ).fetchone()
    if dong is None:
        return None
    return tao_doi_tac_tu_dong(dong)


def tim_kiem_doi_tac(ket_noi, tu_khoa="", la_nha_cung_cap=False, la_khach_hang=False,
                     chi_dang_giao_dich=False):
    """Tìm đối tác theo tên, mã, mã số thuế hoặc số điện thoại. Từ khóa trống thì lấy tất cả.
    Bộ lọc loại: tick nhà cung cấp thì chỉ lấy nhà cung cấp, tick khách hàng thì chỉ lấy khách hàng,
    tick cả hai thì chỉ lấy đối tác có cả hai vai, không tick gì thì lấy tất cả.
    chi_dang_giao_dich=True: bỏ qua đối tác đã ngừng giao dịch. Kết quả xếp theo tên."""
    # Đổi từ khóa sang chữ thường để tìm không phân biệt hoa thường
    tu_khoa = tu_khoa.strip().lower()

    cac_dong = ket_noi.execute("SELECT * FROM doi_tac").fetchall()

    danh_sach = []
    for dong in cac_dong:
        doi_tac = tao_doi_tac_tu_dong(dong)
        # Cần chỉ lấy đối tác đang giao dịch thì bỏ qua các đối tác đã ngừng
        if chi_dang_giao_dich and not doi_tac.dang_giao_dich:
            continue
        # Bộ lọc loại: đã tick loại nào thì đối tác phải có loại đó
        if la_nha_cung_cap and not doi_tac.la_nha_cung_cap:
            continue
        if la_khach_hang and not doi_tac.la_khach_hang:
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
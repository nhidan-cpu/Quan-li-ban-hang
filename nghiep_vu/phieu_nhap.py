# math: dùng hàm làm tròn
import math
# dataclass: giúp tạo class chứa dữ liệu gọn hơn (tự viết sẵn phần khởi tạo)
from dataclasses import dataclass, field

# datetime: lấy ngày giờ hiện tại
from datetime import datetime

# Hàm mở kết nối cơ sở dữ liệu (viết ở file co_so_du_lieu.py)
from nghiep_vu.co_so_du_lieu import mo_ket_noi

# Hàm đọc nhà cung cấp (viết ở file nha_cung_cap.py)
# Hàm đọc đối tác (viết ở file doi_tac.py)
from nghiep_vu.doi_tac import doc_doi_tac

# Phiếu chi: trả tiền cho phiếu nhập (số đã trả, còn nợ, thanh toán ngay)
from nghiep_vu import chung_tu, phieu_chi, tra_hang


def lam_tron_dong(so_tien):
    """Làm tròn tiền đến đồng. Từ .5 trở lên thì làm tròn lên
    (khác round() của Python, vốn làm tròn 500.5 thành 500)."""
    # round(..., 6) bỏ sai số rất nhỏ của số thập phân trước khi làm tròn
    return math.floor(round(so_tien, 6) + 0.5)


def _doc_so(gia_tri, ten_truong):
    """Đổi giá trị sang số thực; nhập chữ hoặc để trống thì báo lỗi."""
    try:
        return float(gia_tri)
    except (TypeError, ValueError):
        raise ValueError(f"{ten_truong} phải là số.")


@dataclass
class DongPhieuNhap:
    """Một dòng hàng của phiếu nhập."""
    # id nội bộ của sản phẩm (không phải mã, vì mã có thể bị đổi sau này)
    san_pham_id: int
    so_luong: float
    # Tên đơn vị và hệ số quy đổi tại lúc nhập; đơn vị chính thì hệ số là 1
    ten_don_vi: str
    he_so_quy_doi: float = 1
    don_gia: float = 0
    # Chiết khấu của dòng, tính theo % (giá "chia thẳng" thì để 0)
    chiet_khau_phan_tram: float = 0
    # Chỉ để hiển thị khi đọc phiếu, không lưu vào cơ sở dữ liệu
    ten_san_pham: str = ""

    def kiem_tra(self):
        """Làm sạch và kiểm tra. Sai thì báo lỗi."""
        # Quy tắc: dòng phải có sản phẩm
        if self.san_pham_id is None:
            raise ValueError("Có dòng chưa chọn sản phẩm.")

        # Quy tắc: dòng phải có đơn vị tính
        self.ten_don_vi = self.ten_don_vi.strip()
        if not self.ten_don_vi:
            raise ValueError("Có dòng chưa có đơn vị tính.")

        # Quy tắc: số lượng và hệ số quy đổi phải lớn hơn 0
        self.so_luong = _doc_so(self.so_luong, "Số lượng")
        if self.so_luong <= 0:
            raise ValueError("Số lượng phải lớn hơn 0.")
        self.he_so_quy_doi = _doc_so(self.he_so_quy_doi, "Hệ số quy đổi")
        if self.he_so_quy_doi <= 0:
            raise ValueError("Hệ số quy đổi phải lớn hơn 0.")

        # Quy tắc: đơn giá không âm
        self.don_gia = _doc_so(self.don_gia, "Đơn giá")
        if self.don_gia < 0:
            raise ValueError("Đơn giá không được âm.")

        # Quy tắc: chiết khấu dòng từ 0 đến 100%
        self.chiet_khau_phan_tram = _doc_so(self.chiet_khau_phan_tram, "Chiết khấu")
        if not 0 <= self.chiet_khau_phan_tram <= 100:
            raise ValueError("Chiết khấu dòng phải từ 0 đến 100%.")

    def so_luong_chinh(self):
        """Số lượng quy ra đơn vị chính (ví dụ 10 thùng x 12 = 120 chai).
        Đây là số làm tồn tăng khi phiếu hoàn thành."""
        return self.so_luong * self.he_so_quy_doi

    def don_gia_sau_chiet_khau(self):
        """Đơn giá sau chiết khấu = đơn giá x (1 - chiết khấu %). Chia thẳng thì chiết khấu là 0."""
        return self.don_gia * (100 - self.chiet_khau_phan_tram) / 100

    def thanh_tien(self):
        """Thành tiền của dòng = số lượng x đơn giá sau chiết khấu, làm tròn đến đồng."""
        return lam_tron_dong(self.so_luong * self.don_gia_sau_chiet_khau())

    def don_gia_chinh(self):
        """Đơn giá sau chiết khấu tính theo 1 đơn vị chính (ví dụ 275.004 / 12 = 22.917 đồng một chai)."""
        return self.don_gia_sau_chiet_khau() / self.he_so_quy_doi

    def thanh_dict(self):
        """Dòng hàng dưới dạng dict để gửi cho giao diện, kèm các số đã tính."""
        return {
            "san_pham_id": self.san_pham_id,
            "ten_san_pham": self.ten_san_pham,
            "so_luong": self.so_luong,
            "ten_don_vi": self.ten_don_vi,
            "he_so_quy_doi": self.he_so_quy_doi,
            "don_gia": self.don_gia,
            "chiet_khau_phan_tram": self.chiet_khau_phan_tram,
            "so_luong_chinh": self.so_luong_chinh(),
            "don_gia_sau_chiet_khau": self.don_gia_sau_chiet_khau(),
            "don_gia_chinh": self.don_gia_chinh(),
            "thanh_tien": self.thanh_tien(),
        }


# Ba trạng thái của phiếu nhập: đặt hàng, hoàn thành, đã hủy
TRANG_THAI_PHIEU_HOP_LE = ("dat_hang", "hoan_thanh", "da_huy")

# Chiết khấu của cả phiếu tính theo % hoặc theo số tiền
LOAI_CHIET_KHAU_HOP_LE = ("phan_tram", "so_tien")


@dataclass
class PhieuNhap:
    """Một phiếu nhập hàng. Mã phiếu và ngày giờ do máy tự tạo lúc lưu."""
    # id nội bộ của nhà cung cấp (không phải mã nhà cung cấp)
    nha_cung_cap_id: int
    # Danh sách các object DongPhieuNhap (mỗi phiếu có list riêng)
    cac_dong: list = field(default_factory=list)
    # Chiết khấu của cả phiếu: loại (phần trăm hoặc số tiền) và giá trị
    loai_chiet_khau: str = "phan_tram"
    gia_tri_chiet_khau: float = 0
    trang_thai: str = "dat_hang"
    ma_phieu: str = ""
    ngay_gio: str = ""
    # id nội bộ trong cơ sở dữ liệu; là None khi chưa được lưu
    id: int = None
    # Chỉ để hiển thị khi đọc phiếu, không lưu vào bảng phiếu
    ten_nha_cung_cap: str = ""
    # id nội bộ của kho nhận hàng. Để trống (None): phiếu mới vào kho mặc định, phiếu đang sửa giữ kho cũ
    kho_id: int = None
    # Chọn "Thanh toán ngay" ở đầu phiếu (False là "Chưa thanh toán"): khi phiếu hoàn thành thì tự tạo phiếu chi trả đủ
    thanh_toan_ngay: bool = False
    # Chỉ để hiển thị: tổng các phiếu chi còn hiệu lực đã trả cho phiếu này (tính lúc đọc, không lưu)
    da_tra: float = 0

    def kiem_tra(self):
        """Làm sạch và kiểm tra. Sai thì báo lỗi."""
        # Quy tắc: phiếu phải có nhà cung cấp
        if self.nha_cung_cap_id is None:
            raise ValueError("Chưa chọn nhà cung cấp.")

        # Quy tắc: trạng thái chỉ được là một trong ba trạng thái
        if self.trang_thai not in TRANG_THAI_PHIEU_HOP_LE:
            raise ValueError("Trạng thái phiếu không hợp lệ.")

        # Quy tắc: chiết khấu tổng tính theo % hoặc số tiền, không âm; nếu theo % thì tối đa 100
        if self.loai_chiet_khau not in LOAI_CHIET_KHAU_HOP_LE:
            raise ValueError("Chiết khấu phải tính theo % hoặc theo số tiền.")
        self.gia_tri_chiet_khau = _doc_so(self.gia_tri_chiet_khau, "Chiết khấu tổng")
        if self.gia_tri_chiet_khau < 0:
            raise ValueError("Chiết khấu tổng không được âm.")
        if self.loai_chiet_khau == "phan_tram" and self.gia_tri_chiet_khau > 100:
            raise ValueError("Chiết khấu tổng phải từ 0 đến 100%.")

        # Quy tắc: phiếu cần ít nhất một dòng hàng; mỗi dòng tự kiểm tra chính nó
        if not self.cac_dong:
            raise ValueError("Phiếu nhập cần ít nhất một dòng hàng.")
        for dong in self.cac_dong:
            dong.kiem_tra()

        # Quy tắc: chiết khấu tổng không được lớn hơn cộng tiền hàng
        if self.chiet_khau_tong() > self.cong_tien_hang():
            raise ValueError("Chiết khấu không được lớn hơn cộng tiền hàng.")

    def cong_tien_hang(self):
        """Cộng tiền hàng = tổng thành tiền của các dòng."""
        return sum(dong.thanh_tien() for dong in self.cac_dong)

    def chiet_khau_tong(self):
        """Chiết khấu của cả phiếu, đã làm tròn đến đồng. Theo % thì tính trên cộng tiền hàng."""
        if self.loai_chiet_khau == "phan_tram":
            return lam_tron_dong(self.cong_tien_hang() * self.gia_tri_chiet_khau / 100)
        return lam_tron_dong(self.gia_tri_chiet_khau)

    def thanh_tien(self):
        """Thành tiền của phiếu = cộng tiền hàng - chiết khấu."""
        return self.cong_tien_hang() - self.chiet_khau_tong()

    def thanh_dict(self):
        """Phiếu dưới dạng dict để gửi cho giao diện, kèm các số đã tính."""
        return {
            "id": self.id,
            "ma_phieu": self.ma_phieu,
            "ngay_gio": self.ngay_gio,
            "trang_thai": self.trang_thai,
            "nha_cung_cap_id": self.nha_cung_cap_id,
            "ten_nha_cung_cap": self.ten_nha_cung_cap,
            "kho_id": self.kho_id,
            "loai_chiet_khau": self.loai_chiet_khau,
            "gia_tri_chiet_khau": self.gia_tri_chiet_khau,
            "cac_dong": [dong.thanh_dict() for dong in self.cac_dong],
            "cong_tien_hang": self.cong_tien_hang(),
            "chiet_khau_tong": self.chiet_khau_tong(),
            "thanh_tien": self.thanh_tien(),
            "thanh_toan_ngay": bool(self.thanh_toan_ngay),
            "da_tra": self.da_tra,
            "con_no": max(0, self.thanh_tien() - self.da_tra) if self.trang_thai == "hoan_thanh" else 0,
            "tt_thanh_toan": phieu_chi.tt_thanh_toan(self.trang_thai, self.thanh_tien(), self.da_tra),
            "ten_tt_thanh_toan": phieu_chi.TEN_TT_THANH_TOAN[
                phieu_chi.tt_thanh_toan(self.trang_thai, self.thanh_tien(), self.da_tra)],
        }


def tao_ma_phieu(ket_noi, thoi_diem):
    """Tạo mã phiếu dạng NKddmmyy-xxxx, ví dụ NK251126-0001 (phiếu đầu tiên ngày 25/11/2026).
    Số xxxx đếm lại từ 0001 mỗi ngày và chỉ tăng, không lùi."""
    # Phần ngày của mã, ví dụ 25/11/2026 thành 251126
    ngay = thoi_diem.strftime("%d%m%y")

    # Mỗi ngày có một bộ đếm riêng trong bảng bo_dem (ví dụ nk_251126)
    ten_bo_dem = "nk_" + ngay
    # Ngày mới chưa có bộ đếm thì tạo, bắt đầu từ 0 (đã có rồi thì bỏ qua)
    ket_noi.execute("INSERT OR IGNORE INTO bo_dem (ten, gia_tri) VALUES (?, 0)", (ten_bo_dem,))
    # Tăng bộ đếm lên 1 rồi đọc số mới
    ket_noi.execute("UPDATE bo_dem SET gia_tri = gia_tri + 1 WHERE ten = ?", (ten_bo_dem,))
    dong = ket_noi.execute("SELECT gia_tri FROM bo_dem WHERE ten = ?", (ten_bo_dem,)).fetchone()

    # Ghép thành mã, số thứ tự đủ 4 chữ số
    return f"NK{ngay}-{dong['gia_tri']:04d}"


def chot_don_vi_dong(ket_noi, dong):
    """Kiểm tra sản phẩm và đơn vị của một dòng, rồi lấy hệ số quy đổi từ chính sản phẩm.
    Nhờ vậy dòng luôn lưu đúng hệ số tại lúc nhập, dù giao diện gửi lên số nào."""
    # Sản phẩm của dòng phải tồn tại
    san_pham = ket_noi.execute(
        "SELECT ten_san_pham, don_vi_tinh_chinh FROM san_pham WHERE id = ?", (dong.san_pham_id,)
    ).fetchone()
    if san_pham is None:
        raise ValueError("Có dòng chọn sản phẩm không tồn tại.")
    dong.ten_san_pham = san_pham["ten_san_pham"]

    # Đơn vị là đơn vị chính thì hệ số là 1
    if dong.ten_don_vi.lower() == san_pham["don_vi_tinh_chinh"].lower():
        dong.ten_don_vi = san_pham["don_vi_tinh_chinh"]
        dong.he_so_quy_doi = 1
        return

    # Không phải đơn vị chính thì tìm trong các đơn vị chuyển đổi của sản phẩm (thùng, lốc...)
    cac_don_vi = ket_noi.execute(
        "SELECT ten_don_vi, he_so_quy_doi FROM don_vi_chuyen_doi WHERE san_pham_id = ?",
        (dong.san_pham_id,),
    ).fetchall()
    for don_vi in cac_don_vi:
        if don_vi["ten_don_vi"].lower() == dong.ten_don_vi.lower():
            dong.ten_don_vi = don_vi["ten_don_vi"]
            dong.he_so_quy_doi = don_vi["he_so_quy_doi"]
            return

    # Đơn vị không thuộc sản phẩm này
    raise ValueError(f'Sản phẩm "{dong.ten_san_pham}" không có đơn vị "{dong.ten_don_vi}".')


def ghi_cac_dong(ket_noi, phieu):
    """Ghi các dòng hàng của phiếu vào cơ sở dữ liệu (phiếu phải đã có id)."""
    for dong in phieu.cac_dong:
        ket_noi.execute(
            """INSERT INTO chi_tiet_phieu_nhap
               (phieu_nhap_id, san_pham_id, so_luong, ten_don_vi, he_so_quy_doi, don_gia, chiet_khau_phan_tram)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (phieu.id, dong.san_pham_id, dong.so_luong, dong.ten_don_vi,
             dong.he_so_quy_doi, dong.don_gia, dong.chiet_khau_phan_tram),
        )


def kiem_tra_kho_nhan_hang(ket_noi, kho_id):
    """Trả về id kho nhận hàng hợp lệ: để trống (None) thì là kho mặc định;
    có chọn thì kho phải tồn tại và đang hoạt động, nếu không thì báo lỗi."""
    if kho_id is None:
        return ket_noi.execute("SELECT id FROM kho WHERE la_mac_dinh = 1").fetchone()["id"]
    kho = ket_noi.execute("SELECT ten_kho, trang_thai FROM kho WHERE id = ?", (kho_id,)).fetchone()
    if kho is None:
        raise ValueError("Không tìm thấy kho.")
    if kho["trang_thai"] != "hoat_dong":
        raise ValueError(f'Kho "{kho["ten_kho"]}" đã ngừng hoạt động.')
    return kho_id


TEN_NCC_LE = "Nhà cung cấp lẻ (không ghi tên)"


def lay_ncc_le():
    """Phiếu nhập không chọn nhà cung cấp thì ghi vào một nhà cung cấp chung "Nhà cung cấp lẻ" (tự tạo ở lần dùng đầu tiên).
    Nhờ vậy phiếu, công nợ và phiếu chi vẫn chạy như bình thường. Trả về id của nhà cung cấp đó."""
    ket_noi = mo_ket_noi()
    try:
        dong = ket_noi.execute("SELECT id FROM doi_tac WHERE ma_doi_tac = 'NCCLE'").fetchone()
        if dong is None:
            con_tro = ket_noi.execute(
                """INSERT INTO doi_tac (ma_doi_tac, ten_doi_tac, dang_giao_dich, la_khach_hang, la_nha_cung_cap, la_noi_bo)
                   VALUES ('NCCLE', ?, 1, 0, 1, 0)""", (TEN_NCC_LE,))
            ket_noi.commit()
            return con_tro.lastrowid
        return dong["id"]
    finally:
        ket_noi.close()


def luu_phieu_moi(phieu, thoi_diem=None):
    """Lưu một phiếu nhập mới (luôn ở trạng thái đặt hàng). Trả về id nội bộ của phiếu.
    thoi_diem: để trống thì lấy giờ hiện tại (truyền vào chỉ để kiểm thử)."""
    # Kiểm tra và làm sạch dữ liệu (sai thì báo lỗi và dừng ngay tại đây)
    phieu.kiem_tra()
    # Phiếu mới luôn bắt đầu ở trạng thái đặt hàng; hoàn thành là một thao tác riêng
    phieu.trang_thai = "dat_hang"
    if thoi_diem is None:
        thoi_diem = datetime.now()

    ket_noi = mo_ket_noi()
    try:
                # Đối tác phải tồn tại, là nhà cung cấp và đang giao dịch
        ncc = doc_doi_tac(ket_noi, phieu.nha_cung_cap_id)
        if ncc is None:
            raise ValueError("Không tìm thấy nhà cung cấp.")
        if not ncc.la_nha_cung_cap:
            raise ValueError(f'"{ncc.ten_doi_tac}" không phải là nhà cung cấp.')
        if not ncc.dang_giao_dich:
            raise ValueError(f'Nhà cung cấp "{ncc.ten_doi_tac}" đã ngừng giao dịch.')
        phieu.ten_nha_cung_cap = ncc.ten_doi_tac

        # Kho nhận hàng: để trống thì dùng kho mặc định; có chọn thì kho phải tồn tại và đang hoạt động
        phieu.kho_id = kiem_tra_kho_nhan_hang(ket_noi, phieu.kho_id)

        # Kiểm tra sản phẩm và đơn vị của từng dòng, lấy hệ số quy đổi từ sản phẩm
        for dong in phieu.cac_dong:
            chot_don_vi_dong(ket_noi, dong)

        # Tạo mã phiếu và ghi lại ngày giờ
        phieu.ma_phieu = tao_ma_phieu(ket_noi, thoi_diem)
        phieu.ngay_gio = thoi_diem.strftime("%Y-%m-%d %H:%M:%S")

        # Ghi phần đầu phiếu, rồi lấy id nội bộ vừa được tạo
        con_tro = ket_noi.execute(
            """INSERT INTO phieu_nhap
               (ma_phieu, ngay_gio, trang_thai, nha_cung_cap_id, loai_chiet_khau, gia_tri_chiet_khau, kho_id,
                thanh_toan_ngay)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (phieu.ma_phieu, phieu.ngay_gio, phieu.trang_thai, phieu.nha_cung_cap_id,
             phieu.loai_chiet_khau, phieu.gia_tri_chiet_khau, phieu.kho_id, 1 if phieu.thanh_toan_ngay else 0),
        )
        phieu.id = con_tro.lastrowid

        # Ghi các dòng hàng
        ghi_cac_dong(ket_noi, phieu)

        # Mọi bước thành công thì mới lưu thật vào file
        ket_noi.commit()
        return phieu.id
    except Exception:
        # Có lỗi thì hủy hết; trả id, mã phiếu và ngày giờ về như cũ vì phiếu chưa được lưu thật
        ket_noi.rollback()
        phieu.id = None
        phieu.ma_phieu = ""
        phieu.ngay_gio = ""
        raise
    finally:
        # Dù thành công hay lỗi đều đóng kết nối
        ket_noi.close()


def doc_phieu(ket_noi, phieu_id):
    """Đọc một phiếu nhập kèm các dòng hàng theo id nội bộ. Không có thì trả về None."""
    # Đọc phần đầu phiếu, kèm tên nhà cung cấp để hiển thị
    dong = ket_noi.execute(
        """SELECT phieu_nhap.*, doi_tac.ten_doi_tac AS ten_nha_cung_cap
           FROM phieu_nhap
           JOIN doi_tac ON doi_tac.id = phieu_nhap.nha_cung_cap_id
           WHERE phieu_nhap.id = ? AND phieu_nhap.da_xoa = 0""",
        (phieu_id,),
    ).fetchone()
    if dong is None:
        return None

    # Đọc các dòng hàng theo đúng thứ tự đã lưu, kèm tên sản phẩm để hiển thị
    cac_dong = ket_noi.execute(
        """SELECT chi_tiet_phieu_nhap.*, san_pham.ten_san_pham
           FROM chi_tiet_phieu_nhap
           JOIN san_pham ON san_pham.id = chi_tiet_phieu_nhap.san_pham_id
           WHERE chi_tiet_phieu_nhap.phieu_nhap_id = ?
           ORDER BY chi_tiet_phieu_nhap.id""",
        (phieu_id,),
    ).fetchall()

    # Ghép lại thành một object PhieuNhap chứa list các object DongPhieuNhap
    return PhieuNhap(
        id=dong["id"],
        ma_phieu=dong["ma_phieu"],
        ngay_gio=dong["ngay_gio"],
        trang_thai=dong["trang_thai"],
        nha_cung_cap_id=dong["nha_cung_cap_id"],
        loai_chiet_khau=dong["loai_chiet_khau"],
        gia_tri_chiet_khau=dong["gia_tri_chiet_khau"],
        ten_nha_cung_cap=dong["ten_nha_cung_cap"],
        kho_id=dong["kho_id"],
        thanh_toan_ngay=bool(dong["thanh_toan_ngay"]),
        da_tra=phieu_chi.tong_da_tra(ket_noi, dong["id"]),
        cac_dong=[
            DongPhieuNhap(
                san_pham_id=r["san_pham_id"],
                so_luong=r["so_luong"],
                ten_don_vi=r["ten_don_vi"],
                he_so_quy_doi=r["he_so_quy_doi"],
                don_gia=r["don_gia"],
                chiet_khau_phan_tram=r["chiet_khau_phan_tram"],
                ten_san_pham=r["ten_san_pham"],
            )
            for r in cac_dong
        ],
    )


def tim_kiem_phieu(ket_noi, tu_khoa="", trang_thai=""):
    """Tìm phiếu nhập theo mã phiếu, tên hoặc mã nhà cung cấp. Từ khóa trống thì lấy tất cả.
    trang_thai: để trống thì lấy mọi trạng thái. Kết quả xếp phiếu mới nhất trước."""
    # Đổi từ khóa sang chữ thường để tìm không phân biệt hoa thường
    tu_khoa = tu_khoa.strip().lower()

    # Đọc nhanh phần đầu của mọi phiếu, xếp theo ngày giờ giảm dần (mới nhất trước)
    cac_dong = ket_noi.execute(
        """SELECT phieu_nhap.id, phieu_nhap.ma_phieu, phieu_nhap.trang_thai,
            doi_tac.ten_doi_tac AS ten_nha_cung_cap, doi_tac.ma_doi_tac AS ma_nha_cung_cap
           FROM phieu_nhap
           JOIN doi_tac ON doi_tac.id = phieu_nhap.nha_cung_cap_id
           WHERE phieu_nhap.da_xoa = 0
           ORDER BY phieu_nhap.ngay_gio DESC, phieu_nhap.id DESC"""
    ).fetchall()

    danh_sach = []
    for dong in cac_dong:
        # Có chọn trạng thái thì bỏ qua phiếu ở trạng thái khác
        if trang_thai and dong["trang_thai"] != trang_thai:
            continue
        # Gộp các trường cần tìm thành một chuỗi để tìm từ khóa trong đó
        van_ban = f"{dong['ma_phieu']} {dong['ten_nha_cung_cap']} {dong['ma_nha_cung_cap']}".lower()
        # Từ khóa trống thì luôn khớp; khớp thì đọc đầy đủ phiếu đó
        if tu_khoa in van_ban:
            danh_sach.append(doc_phieu(ket_noi, dong["id"]))
    return danh_sach


# Tên hiển thị của các trạng thái (dùng trong câu báo lỗi)
TEN_TRANG_THAI_PHIEU = {"dat_hang": "Đặt hàng", "hoan_thanh": "Hoàn thành", "da_huy": "Đã hủy"}

# Các bước chuyển trạng thái được phép: {trạng thái hiện tại: các trạng thái được chuyển tới}
#   Đặt hàng -> Hoàn thành hoặc Hủy; Hoàn thành -> Đặt hàng (mở lại); Đã hủy là trạng thái cuối
CHUYEN_TRANG_THAI = {
    "dat_hang": ("hoan_thanh", "da_huy"),
    "hoan_thanh": ("dat_hang",),
    "da_huy": (),
}


def xoa_phieu(phieu_id, xoa_kem_chung_tu=False):
    """Xóa (xóa mềm) một phiếu nhập: phiếu và các dòng hàng vẫn nằm trong cơ sở dữ liệu nhưng không còn hiện
    ở đâu trên giao diện. Chỉ xóa được phiếu đang Đặt hàng hoặc đã Hủy
    (hai trạng thái này không làm tồn kho thay đổi). Phiếu Hoàn thành phải mở lại rồi mới xóa được,
    để tồn kho và giá vốn không bị đổi mà người dùng không biết."""
    ket_noi = mo_ket_noi()
    try:
        phieu = doc_phieu(ket_noi, phieu_id)
        if phieu is None:
            raise ValueError("Không tìm thấy phiếu nhập cần xóa.")
        if phieu.trang_thai == "hoan_thanh":
            raise ValueError(
                f"Phiếu {phieu.ma_phieu} đã hoàn thành nên chưa xóa được. "
                "Hãy mở lại phiếu (về Đặt hàng) rồi hủy hoặc xóa."
            )
        # Còn phiếu chi liên quan (đã hủy) thì phải được đồng ý xóa kèm
        chung_tu.xoa_kem_chung_tu(ket_noi, "phieu_nhap", phieu_id, phieu.ma_phieu, xoa_kem_chung_tu)
        ket_noi.execute("UPDATE phieu_nhap SET da_xoa = 1 WHERE id = ?", (phieu_id,))
        ket_noi.commit()
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def doi_trang_thai_phieu(phieu_id, trang_thai_moi, thoi_diem=None):
    """Đổi trạng thái phiếu: Hoàn thành, Mở lại hoặc Hủy. Trả về phiếu sau khi đổi.
    Tồn kho tự thay đổi theo vì tồn được tính từ các phiếu đang hoàn thành."""

    # thoi_diem: để trống thì lấy giờ hiện tại (truyền vào chỉ để kiểm thử)
    if thoi_diem is None:
        thoi_diem = datetime.now()

    ket_noi = mo_ket_noi()
    try:
        # Phiếu phải tồn tại
        phieu = doc_phieu(ket_noi, phieu_id)
        if phieu is None:
            raise ValueError("Không tìm thấy phiếu nhập.")

        # Chỉ cho đổi theo đúng các bước được phép
        if trang_thai_moi not in CHUYEN_TRANG_THAI.get(phieu.trang_thai, ()):
            raise ValueError(
                f"Phiếu {phieu.ma_phieu} không thể chuyển từ "
                f"{TEN_TRANG_THAI_PHIEU[phieu.trang_thai]} sang "
                f"{TEN_TRANG_THAI_PHIEU.get(trang_thai_moi, trang_thai_moi)}."
            )

        # Hoàn thành thì kiểm tra lại toàn bộ phiếu một lần nữa trước khi tồn tăng
        if trang_thai_moi == "hoan_thanh":
            phieu.kiem_tra()
        # Phiếu đã trả tiền (còn phiếu chi hiệu lực) thì phải hủy phiếu chi trước khi mở lại
        if phieu.trang_thai == "hoan_thanh":
            phieu_chi.chan_neu_con_phieu_chi(ket_noi, phieu)
            tra_hang.chan_neu_con_phieu_tra_hang(ket_noi, "da_nhap", phieu.id, phieu.ma_phieu)

        # Ghi trạng thái mới. Hoàn thành thì ghi lại ngày giờ hoàn thành; mở lại hoặc hủy thì xóa đi
        ngay_gio_hoan_thanh = (
            thoi_diem.strftime("%Y-%m-%d %H:%M:%S") if trang_thai_moi == "hoan_thanh" else None
        )
        ket_noi.execute(
            "UPDATE phieu_nhap SET trang_thai = ?, ngay_gio_hoan_thanh = ? WHERE id = ?",
            (trang_thai_moi, ngay_gio_hoan_thanh, phieu_id),
        )

        # Chọn "Thanh toán ngay": hoàn thành xong thì tự tạo phiếu chi trả đủ tiền hàng (nếu có tiền để trả)
        if trang_thai_moi == "hoan_thanh" and phieu.thanh_toan_ngay and phieu.thanh_tien() > 0:
            phieu_chi.tao_phieu_chi_cho_phieu_nhap(ket_noi, phieu, phieu.thanh_tien(), thoi_diem)

        ket_noi.commit()
        return doc_phieu(ket_noi, phieu_id)
    except Exception:
        # Có lỗi thì hủy hết, phiếu giữ nguyên như cũ
        ket_noi.rollback()
        raise
    finally:
        # Dù thành công hay lỗi đều đóng kết nối
        ket_noi.close()


def luu_sua_phieu(phieu):
    """Lưu thay đổi của một phiếu nhập (object phải có id).
    Chỉ sửa được phiếu đang ở trạng thái đặt hàng; phiếu hoàn thành thì phải Mở lại trước.
    Mã phiếu, ngày giờ và trạng thái giữ nguyên."""
    # Phiếu chưa từng được lưu thì chưa có id, không thể sửa
    if phieu.id is None:
        raise ValueError("Phiếu chưa được lưu nên không thể sửa.")

    # Kiểm tra và làm sạch dữ liệu (sai thì báo lỗi và dừng ngay tại đây)
    phieu.kiem_tra()

    ket_noi = mo_ket_noi()
    try:
        # Đọc phiếu hiện có trong cơ sở dữ liệu; phải còn tồn tại
        cu = ket_noi.execute(
            "SELECT ma_phieu, ngay_gio, trang_thai, nha_cung_cap_id, kho_id FROM phieu_nhap WHERE id = ?",
            (phieu.id,),
        ).fetchone()
        if cu is None:
            raise ValueError("Không tìm thấy phiếu nhập.")

        # Quy tắc: chỉ sửa phiếu đặt hàng
        if cu["trang_thai"] == "hoan_thanh":
            raise ValueError(f"Phiếu {cu['ma_phieu']} đã hoàn thành. Hãy Mở lại phiếu trước khi sửa.")
        if cu["trang_thai"] == "da_huy":
            raise ValueError(f"Phiếu {cu['ma_phieu']} đã hủy nên không sửa được.")

        # Đối tác phải tồn tại. Chỉ khi ĐỔI sang đối tác khác thì mới bắt buộc phải là nhà cung cấp
        # và đang giao dịch (phiếu cũ vẫn sửa được dù sau đó đối tác ngừng giao dịch)
        ncc = doc_doi_tac(ket_noi, phieu.nha_cung_cap_id)
        if ncc is None:
            raise ValueError("Không tìm thấy nhà cung cấp.")
        if phieu.nha_cung_cap_id != cu["nha_cung_cap_id"]:
            if not ncc.la_nha_cung_cap:
                raise ValueError(f'"{ncc.ten_doi_tac}" không phải là nhà cung cấp.')
            if not ncc.dang_giao_dich:
                raise ValueError(f'Nhà cung cấp "{ncc.ten_doi_tac}" đã ngừng giao dịch.')
        phieu.ten_nha_cung_cap = ncc.ten_doi_tac

        # Kho nhận hàng: để trống thì giữ kho cũ; ĐỔI sang kho khác thì kho đó phải đang hoạt động
        if phieu.kho_id is None:
            phieu.kho_id = cu["kho_id"]
        elif phieu.kho_id != cu["kho_id"]:
            phieu.kho_id = kiem_tra_kho_nhan_hang(ket_noi, phieu.kho_id)

        # Kiểm tra sản phẩm và đơn vị của từng dòng, lấy hệ số quy đổi từ sản phẩm
        for dong in phieu.cac_dong:
            chot_don_vi_dong(ket_noi, dong)

        # Cập nhật phần đầu phiếu
        ket_noi.execute(
            """UPDATE phieu_nhap SET nha_cung_cap_id = ?, loai_chiet_khau = ?, gia_tri_chiet_khau = ?, kho_id = ?,
                   thanh_toan_ngay = ?
               WHERE id = ?""",
            (phieu.nha_cung_cap_id, phieu.loai_chiet_khau, phieu.gia_tri_chiet_khau, phieu.kho_id,
             1 if phieu.thanh_toan_ngay else 0, phieu.id),
        )

        # Xóa các dòng hàng cũ rồi ghi lại đúng theo danh sách mới
        ket_noi.execute("DELETE FROM chi_tiet_phieu_nhap WHERE phieu_nhap_id = ?", (phieu.id,))
        ghi_cac_dong(ket_noi, phieu)

        # Giữ nguyên mã phiếu, ngày giờ và trạng thái trên object
        phieu.ma_phieu = cu["ma_phieu"]
        phieu.ngay_gio = cu["ngay_gio"]
        phieu.trang_thai = "dat_hang"

        # Mọi bước thành công thì mới lưu thật vào file
        ket_noi.commit()
    except Exception:
        # Có lỗi ở bất kỳ bước nào thì hủy hết, phiếu giữ nguyên như cũ
        ket_noi.rollback()
        raise
    finally:
        # Dù thành công hay lỗi đều đóng kết nối
        ket_noi.close()
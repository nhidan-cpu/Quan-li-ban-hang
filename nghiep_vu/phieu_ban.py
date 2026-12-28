"""Phiếu bán: đầu phiếu (mã phiếu, ngày giờ, trạng thái, bảng giá, khách hàng, ghi chú, kho), dòng hàng và
khối định mức. Giá các dòng hàng lấy từ bảng giá được chọn cho phiếu (mặc định là bảng giá bán lẻ);
khối định mức chỉ áp dụng khi phiếu dùng bảng giá bán lẻ mặc định.
Trừ tồn kho khi hoàn thành, giá vốn hàng bán và công nợ sẽ thêm ở các phần sau."""
import json
import math
from dataclasses import dataclass
from datetime import datetime

# Hàm mở kết nối cơ sở dữ liệu (viết ở file co_so_du_lieu.py)
from nghiep_vu.co_so_du_lieu import mo_ket_noi
# Giá vốn bình quân và gợi ý nhập gần nhất (viết ở file gia_von.py)
from nghiep_vu.gia_von import tinh_gia_von, tinh_gia_von_kho, goi_y_nhap_gan_nhat, khoa_gia_von
from nghiep_vu.ton_kho import tinh_ton_kho
# Công thức tính giá (cộng, trừ, nhân theo % hoặc giá trị) và cách chọn mức định mức theo số lượng
from nghiep_vu.bang_gia import tinh_mot_gia
from nghiep_vu.dinh_muc_gia import chon_cong_thuc
# Phiếu thu: thu tiền cho phiếu bán (số đã thu, còn nợ, thu tiền ngay)
from nghiep_vu import chung_tu, phieu_thu, tra_hang
# Kiểm tra kho được chọn (tồn tại, đang hoạt động; để trống là kho mặc định) dùng chung với phiếu nhập
from nghiep_vu.phieu_nhap import kiem_tra_kho_nhan_hang
from nghiep_vu.kho import cac_id_trong_kho

# Tên hiện ra của từng trạng thái
TEN_TRANG_THAI_PHIEU = {"dat_hang": "Đặt hàng", "hoan_thanh": "Hoàn thành", "da_huy": "Đã hủy"}

# Các bước đổi trạng thái được phép: Đặt hàng sang Hoàn thành hoặc Hủy; Hoàn thành mở lại về Đặt hàng
# (để sửa tiếp) hoặc Hủy (tồn kho được tính lại, trả số lượng đã trừ); Đã hủy là trạng thái cuối.
CHUYEN_TRANG_THAI = {
    "dat_hang": ("hoan_thanh", "da_huy"),
    "hoan_thanh": ("dat_hang", "da_huy"),
    "da_huy": (),
}

# Loại hình phiếu bán: "ban_si" (bán sỉ, form mặc định: không áp dụng định mức giá/khối) và "nguoi_tieu_dung"
# (bán cho người tiêu dùng: có định mức giá nếu dùng bảng giá bán lẻ mặc định).
TEN_LOAI_HINH = {"nguoi_tieu_dung": "Bán cho người tiêu dùng", "ban_si": "Bán sỉ"}


@dataclass
class DongPhieuBan:
    """Một dòng hàng gửi lên khi lưu phiếu. Mỗi sản phẩm chỉ một dòng."""
    san_pham_id: int
    so_luong: float
    # Đơn vị bán: để trống là đơn vị chính, còn lại là tên đơn vị quy đổi (thùng, lốc...)
    ten_don_vi: str = ""
    # Đơn giá: có số là GIÁ GÕ TAY (giá cuối của dòng, dòng này ra khỏi khối định mức).
    # Để trống (None) là giá bảng giá: dòng đã lưu giữ giá bảng giá cũ, dòng mới lấy giá bảng giá hiện tại.
    don_gia: float = None
    # True là lấy lại giá bảng giá hiện tại cho dòng này (xóa trắng ô giá, nút Cập nhật)
    lam_moi_gia: bool = False
    # Chiết khấu của dòng, tính trên mỗi đơn vị: "phan_tram" (% của đơn giá, tối đa 100) hoặc "gia_tri" (số tiền trừ
    # vào đơn giá, giá sau chiết khấu không thấp hơn 0). Ghi chú riêng của dòng.
    chiet_khau_kieu: str = "phan_tram"
    chiet_khau_gia_tri: float = 0
    ghi_chu: str = ""


@dataclass
class PhieuBan:
    """Phiếu bán. khach_hang_id để trống (None) nghĩa là không ghi khách hàng."""
    # id nội bộ của khách hàng (đối tác có tick khách hàng); None là không chọn khách
    khach_hang_id: int = None
    # Ghi chú của cả phiếu, có thể để trống (ví dụ: giao buổi sáng)
    ghi_chu: str = ""
    # Loại hình: chỉ còn "nguoi_tieu_dung" (đã bỏ phiếu bán sỉ)
    # Trống (None): phiếu mới là "nguoi_tieu_dung"; khi sửa thì giữ loại hình cũ
    loai_hinh: str | None = None
    # Kho chung cho cả phiếu (để trống là kho mặc định; khi sửa để trống là giữ kho cũ)
    kho_id: int = None
    # Gửi True để bỏ chọn kho xuất (về "chưa chọn"); kho_id để trống mà không bỏ chọn thì khi sửa là giữ như cũ
    bo_chon_kho: bool = False
    # Bảng giá của phiếu: giá các dòng hàng lấy từ bảng này. Để trống là bảng giá bán lẻ mặc định
    # (khi sửa để trống là giữ bảng cũ). Đổi sang bảng khác thì các dòng lấy lại giá theo bảng mới.
    bang_gia_id: int = None
    # Thanh toán: hình thức "tien_mat" hoặc "chuyen_khoan" và số tiền khách trả (không âm).
    # Để trống: phiếu mới là tiền mặt và 0 đồng, khi sửa giữ như cũ.
    hinh_thuc_thanh_toan: str = None
    khach_tra: float = None
    # True là "Thu tiền ngay" (khi phiếu hoàn thành thì tự tạo phiếu thu thu đủ), False là "Chưa thu tiền".
    # Để trống: phiếu mới là chưa thu, khi sửa giữ như cũ.
    thu_tien_ngay: bool = None
    # Chiết khấu cả hóa đơn: kiểu "phan_tram" (% của cộng tiền hàng, tối đa 100) hoặc "gia_tri" (số tiền, không vượt
    # cộng tiền hàng). Để trống: phiếu mới không chiết khấu, khi sửa giữ như cũ.
    chiet_khau_kieu: str = None
    chiet_khau_gia_tri: float = None
    # Ngày giờ của phiếu, sửa được: "2026-12-19 11:30" hoặc "2026-12-19T11:30" (có hoặc không có giây).
    # Để trống: phiếu mới lấy giờ hiện tại, khi sửa giữ ngày giờ cũ.
    ngay_gio: str = ""
    # Trạng thái muốn có sau khi lưu: "dat_hang" hoặc "hoan_thanh". Để trống: phiếu mới là Đặt hàng,
    # khi sửa giữ trạng thái cũ. Hủy phiếu dùng huy_phieu_ban.
    trang_thai: str = None
    # Các trường dưới đây do chương trình tự điền khi lưu
    id: int = None
    ma_phieu: str = ""
    # Danh sách dòng hàng (các DongPhieuBan). None là không đụng đến dòng hàng đã lưu;
    # có danh sách (kể cả rỗng) thì thay toàn bộ dòng hàng của phiếu bằng danh sách này.
    cac_dong: list = None
    # id các bảng định mức đang được tick "không áp dụng" (khối vẫn giữ nhưng không giảm giá)
    cac_khoi_khong_ap_dung: list = None
    # True là làm mới cả các mức định mức theo bảng định mức hiện tại (nút Cập nhật)
    lam_moi_dinh_muc: bool = False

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
        # Loại hình: trống là không đổi (phiếu mới sẽ là bán cho người tiêu dùng như trước đây)
        if self.loai_hinh in ("", 0):
            self.loai_hinh = None
        if self.loai_hinh is not None and self.loai_hinh not in TEN_LOAI_HINH:
            raise ValueError("Loại hình phiếu bán không hợp lệ.")
        # Bảng giá để trống (None, rỗng hoặc 0) là không chọn
        if self.bang_gia_id in (None, "", 0):
            self.bang_gia_id = None
        else:
            try:
                self.bang_gia_id = int(self.bang_gia_id)
            except (TypeError, ValueError):
                raise ValueError("Bảng giá không hợp lệ.")
        # Thanh toán
        if self.hinh_thuc_thanh_toan in ("", None):
            self.hinh_thuc_thanh_toan = None
        elif self.hinh_thuc_thanh_toan not in ("tien_mat", "chuyen_khoan"):
            raise ValueError("Hình thức thanh toán phải là tiền mặt hoặc chuyển khoản.")
        if self.khach_tra in ("", None):
            self.khach_tra = None
        else:
            try:
                self.khach_tra = float(self.khach_tra)
            except (TypeError, ValueError):
                raise ValueError("Tiền khách trả phải là số không âm.")
            if not math.isfinite(self.khach_tra) or self.khach_tra < 0:
                raise ValueError("Tiền khách trả phải là số không âm.")
        # Chiết khấu cả hóa đơn
        if self.chiet_khau_kieu in ("", None):
            self.chiet_khau_kieu = None
        elif self.chiet_khau_kieu not in ("phan_tram", "gia_tri"):
            raise ValueError("Kiểu chiết khấu phải là phần trăm hoặc số tiền.")
        if self.chiet_khau_gia_tri in ("", None):
            self.chiet_khau_gia_tri = None
        else:
            try:
                self.chiet_khau_gia_tri = float(self.chiet_khau_gia_tri)
            except (TypeError, ValueError):
                raise ValueError("Chiết khấu cả hóa đơn phải là số không âm.")
            if not math.isfinite(self.chiet_khau_gia_tri) or self.chiet_khau_gia_tri < 0:
                raise ValueError("Chiết khấu cả hóa đơn phải là số không âm.")
            if self.chiet_khau_kieu == "phan_tram" and self.chiet_khau_gia_tri > 100:
                raise ValueError("Chiết khấu cả hóa đơn tối đa 100%.")
        # Ngày giờ: đọc được thì đổi về dạng chuẩn "YYYY-MM-DD HH:MM:SS"
        self.ngay_gio = chuan_hoa_ngay_gio(self.ngay_gio)
        # Trạng thái sau khi lưu chỉ có thể là Đặt hàng hoặc Hoàn thành
        if self.trang_thai in ("", None):
            self.trang_thai = None
        elif self.trang_thai not in ("dat_hang", "hoan_thanh"):
            raise ValueError("Trạng thái khi lưu phải là Đặt hàng hoặc Hoàn thành (muốn hủy thì dùng nút Hủy phiếu).")


def tinh_chiet_khau_hoa_don(cong_tien_hang, kieu, gia_tri):
    """Số tiền chiết khấu cả hóa đơn (nguyên đồng, không vượt cộng tiền hàng): theo % thì làm tròn lên từ một nửa,
    theo giá trị thì lấy đúng số tiền (đúng cách tính trên form bán hàng)."""
    if not gia_tri or cong_tien_hang <= 0:
        return 0
    if kieu == "phan_tram":
        giam = lam_tron_len(cong_tien_hang * min(gia_tri, 100) / 100, 0)
    else:
        giam = gia_tri
    return int(round(min(giam, cong_tien_hang)))


def chot_thanh_toan(phieu, cu=None):
    """(hình thức thanh toán, tiền khách trả) để lưu: không gửi thì giữ như cũ (phiếu mới là tiền mặt, 0 đồng)."""
    hinh_thuc_cu = cu["hinh_thuc_thanh_toan"] if cu is not None else "tien_mat"
    khach_tra_cu = cu["khach_tra"] if cu is not None else 0
    return (phieu.hinh_thuc_thanh_toan or hinh_thuc_cu), (khach_tra_cu if phieu.khach_tra is None else phieu.khach_tra)


def chot_chiet_khau(phieu, cu=None):
    """(kiểu, giá trị) chiết khấu cả hóa đơn để lưu: không gửi thì giữ như cũ (phiếu mới là không chiết khấu)."""
    kieu_cu = cu["chiet_khau_kieu"] if cu is not None else "phan_tram"
    gia_tri_cu = cu["chiet_khau_gia_tri"] if cu is not None else 0
    kieu = phieu.chiet_khau_kieu or kieu_cu
    gia_tri = gia_tri_cu if phieu.chiet_khau_gia_tri is None else phieu.chiet_khau_gia_tri
    if kieu == "phan_tram" and gia_tri > 100:
        raise ValueError("Chiết khấu cả hóa đơn tối đa 100%.")
    return kieu, gia_tri


def chot_kho_phieu(ket_noi, kho_id, kho_cu=None, dang_sua=False):
    """Kho chung của phiếu để lưu vào phieu_ban.kho_id: để trống là kho mặc định (khi sửa: giữ kho cũ kho_cu);
    có chọn thì kho phải tồn tại và đang hoạt động (khi sửa mà giữ nguyên kho cũ thì không kiểm tra lại,
    kho ngừng hoạt động sau này không làm phiếu cũ hết sửa được)."""
    if dang_sua and kho_cu is not None and (kho_id is None or kho_id == kho_cu):
        return kho_cu
    return kiem_tra_kho_nhan_hang(ket_noi, kho_id)


def chot_kho_xuat(ket_noi, kho_id, bo_chon_kho=False, cu=None):
    """Kho xuất của phiếu: trả về (id kho dùng để trừ tồn, đã chọn kho hay chưa).
    Chưa chọn kho: tồn vẫn trừ ở kho mặc định nhưng không kiểm tra sản phẩm có thuộc kho hay không.
    Khi sửa (cu là dòng phiếu cũ): bo_chon_kho là về "chưa chọn"; kho_id để trống là giữ như cũ."""
    if cu is not None:
        if bo_chon_kho:
            return kiem_tra_kho_nhan_hang(ket_noi, None), False
        if kho_id is None:
            return cu["kho_id"], bool(cu["kho_da_chon"])
        if kho_id == cu["kho_id"] and cu["kho_da_chon"]:
            return kho_id, True
        return kiem_tra_kho_nhan_hang(ket_noi, kho_id), True
    if kho_id is None or bo_chon_kho:
        return kiem_tra_kho_nhan_hang(ket_noi, None), False
    return kiem_tra_kho_nhan_hang(ket_noi, kho_id), True


def kiem_tra_san_pham_trong_kho(ket_noi, phieu_id, kho_id):
    """Phiếu đã chọn kho xuất thì mọi sản phẩm trên phiếu phải thuộc kho đó, nếu không báo lỗi (không cho lưu)."""
    kho = ket_noi.execute("SELECT ten_kho FROM kho WHERE id = ?", (kho_id,)).fetchone()
    trong_kho = cac_id_trong_kho(ket_noi, kho_id, bo_phieu_ban_id=phieu_id)
    if trong_kho is None:       # kho mặc định có mọi sản phẩm
        return
    ngoai_kho = [
        dong["ten_san_pham"] for dong in ket_noi.execute(
            "SELECT DISTINCT san_pham_id, ten_san_pham FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ?", (phieu_id,))
        if dong["san_pham_id"] not in trong_kho
    ]
    if ngoai_kho:
        ten = ", ".join(f'"{t}"' for t in ngoai_kho)
        raise ValueError(f'Sản phẩm {ten} không tồn tại trong kho {kho["ten_kho"]}.')


def chuan_hoa_ngay_gio(chuoi):
    """Đổi ngày giờ người dùng nhập về dạng "YYYY-MM-DD HH:MM:SS"; để trống thì trả về chuỗi rỗng."""
    chuoi = (chuoi or "").strip()
    if chuoi == "":
        return ""
    chuoi = chuoi.replace("T", " ")
    for kieu in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(chuoi, kieu).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass
    raise ValueError("Ngày giờ không hợp lệ (dạng đúng: 2026-12-19 11:30).")


def chot_bang_gia(ket_noi, bang_gia_id, bang_cu_id=None, dang_sua=False):
    """Bảng giá của phiếu: trả về (id, mã mặc định hoặc None). Để trống là bảng giá bán lẻ mặc định
    (khi sửa: giữ bảng cũ). Bảng phải tồn tại."""
    if bang_gia_id is None:
        bang_gia_id = bang_cu_id if dang_sua and bang_cu_id is not None else None
    if bang_gia_id is None:
        dong = ket_noi.execute("SELECT id, ma_mac_dinh FROM bang_gia WHERE ma_mac_dinh = 'ban_le'").fetchone()
    else:
        dong = ket_noi.execute("SELECT id, ma_mac_dinh FROM bang_gia WHERE id = ?", (bang_gia_id,)).fetchone()
        if dong is None:
            raise ValueError("Không tìm thấy bảng giá.")
    return dong["id"], dong["ma_mac_dinh"]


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

def lay_gia_ban_hien_tai(ket_noi, san_pham_id, khoa_don_vi, bang_gia_id):
    """Giá của một đơn vị trong bảng giá được chọn cho phiếu: trả về (giá hoặc None, đã tick không bán).
    khoa_don_vi để trống là đơn vị chính, còn lại là tên đơn vị quy đổi (đúng như lưu ở bảng giá)."""
    dong = ket_noi.execute(
        "SELECT gia, khong_ban FROM bang_gia_dong WHERE bang_gia_id = ? AND san_pham_id = ? AND ten_don_vi = ?",
        (bang_gia_id, san_pham_id, khoa_don_vi),
    ).fetchone()
    return (None, False) if dong is None else (dong["gia"], bool(dong["khong_ban"]))


def lay_gia_dang_ban(ket_noi, san_pham_id, ten_san_pham, la_don_vi_chinh, ten_don_vi, bang_gia_id):
    """Giá trong bảng giá của phiếu để bán một đơn vị. Đơn vị quy đổi chưa có giá hoặc đã tick không bán thì không
    bán được (báo lỗi). Đơn vị chính chưa có giá thì trả về None (người dùng phải nhập tay đơn giá)."""
    gia, khong_ban = lay_gia_ban_hien_tai(ket_noi, san_pham_id, "" if la_don_vi_chinh else ten_don_vi, bang_gia_id)
    if not la_don_vi_chinh and (gia is None or khong_ban):
        raise ValueError(f'Đơn vị "{ten_don_vi}" của "{ten_san_pham}" chưa có giá trong bảng giá đã chọn hoặc không bán.')
    return gia


# ---------------------------------------------------------------- Bảng định mức hiện tại và ảnh chụp đã lưu

def tim_bang_dinh_muc_hien_tai(ket_noi, san_pham_id):
    """id bảng định mức hiện đang chứa sản phẩm (None nếu sản phẩm không thuộc bảng nào)."""
    dong = ket_noi.execute(
        "SELECT bang_dinh_muc_id FROM bang_dinh_muc_san_pham WHERE san_pham_id = ?", (san_pham_id,)
    ).fetchone()
    return None if dong is None else dong["bang_dinh_muc_id"]


def doc_quy_tac_hien_tai(ket_noi, bang_dinh_muc_id):
    """Nhãn hàng, phân loại và các mức (xếp theo số lượng tăng dần) hiện tại của một bảng định mức;
    bảng không còn thì trả về None."""
    bang = ket_noi.execute(
        "SELECT nhan_hang, phan_loai FROM bang_dinh_muc WHERE id = ?", (bang_dinh_muc_id,)
    ).fetchone()
    if bang is None:
        return None
    cac_cong_thuc = [
        {"so_luong": d["so_luong"], "phep_tinh": d["phep_tinh"], "kieu_so": d["kieu_so"], "gia_tri": d["gia_tri"]}
        for d in ket_noi.execute(
            """SELECT so_luong, phep_tinh, kieu_so, gia_tri FROM bang_dinh_muc_cong_thuc
               WHERE bang_dinh_muc_id = ? ORDER BY so_luong""",
            (bang_dinh_muc_id,),
        )
    ]
    return {"nhan_hang": bang["nhan_hang"], "phan_loai": bang["phan_loai"], "cac_cong_thuc": cac_cong_thuc}


def doc_khoi_cu(ket_noi, phieu_id):
    """Ảnh chụp các khối định mức đã lưu của một phiếu: {id bảng định mức: nhãn hàng, phân loại, các mức}."""
    ket_qua = {}
    for khoi in ket_noi.execute("SELECT * FROM khoi_dinh_muc_phieu_ban WHERE phieu_ban_id = ?", (phieu_id,)):
        ket_qua[khoi["bang_dinh_muc_id"]] = {
            "nhan_hang": khoi["nhan_hang"],
            "phan_loai": khoi["phan_loai"],
            "cac_cong_thuc": json.loads(khoi["cac_cong_thuc"]),
        }
    return ket_qua


# ---------------------------------------------------------------- Tính dòng hàng và khối định mức

def chuan_bi_cac_dong(ket_noi, phieu_id, cac_dong, cac_khoi_khong_ap_dung=None, lam_moi_dinh_muc=False,
                      bang_gia_id=None, co_dinh_muc=True, doi_bang_gia=False):
    """Kiểm tra các dòng hàng gửi lên rồi tính sẵn khối định mức, đơn giá, thành tiền và ảnh chụp của từng dòng.
    Chưa ghi gì. Trả về (các dòng đã tính, các khối). Quy tắc:
    - Dòng đã lưu (cùng sản phẩm, cùng đơn vị) giữ ảnh chụp cũ: giá bảng giá cũ, bảng định mức đã thuộc về.
      Dòng mới, dòng đổi đơn vị hoặc dòng lam_moi_gia lấy dữ liệu hiện tại.
    - Khối: các dòng đơn vị chính, không gõ tay giá, cùng một bảng định mức, cộng số lượng; đạt mức nào thì
      lấy mức cao nhất không vượt quá số lượng gộp. Khối đã lưu tiếp tục dùng các mức đã lưu (trừ khi
      lam_moi_dinh_muc). Chưa đạt mức nào thì không có khối, giá nguyên.
    - Dòng gõ tay giá và dòng đơn vị quy đổi không vào khối.
    - bang_gia_id: bảng giá của phiếu (đã chốt). co_dinh_muc: chỉ phiếu dùng bảng giá bán lẻ mặc định mới có khối
      định mức; bảng giá khác thì không có khối. doi_bang_gia: phiếu vừa đổi sang bảng giá khác, mọi dòng lấy lại
      giá theo bảng mới (dòng gõ tay giá vẫn giữ giá đã gõ)."""
    # Các dòng và khối đã lưu của phiếu (nếu có)
    dong_cu_theo_san_pham = {}
    khoi_cu = {}
    if phieu_id is not None:
        for dong in ket_noi.execute("SELECT * FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ?", (phieu_id,)):
            dong_cu_theo_san_pham[dong["san_pham_id"]] = dong
        khoi_cu = doc_khoi_cu(ket_noi, phieu_id)
    khong_ap_dung = set(cac_khoi_khong_ap_dung or [])

    da_co = set()
    cac_dong_tinh = []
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

        # Quy tắc: đơn giá gõ tay (nếu có) phải là số không âm
        don_gia_gui = None
        if dong.don_gia is not None and dong.don_gia != "":
            cau_loi_gia = f'Đơn giá của "{ten_sp}" phải là số không âm.'
            don_gia_gui = doc_so_thuc(dong.don_gia, cau_loi_gia)
            if don_gia_gui < 0:
                raise ValueError(cau_loi_gia)

        # Chiết khấu của dòng: kiểu hợp lệ, giá trị không âm, phần trăm tối đa 100
        ck_kieu = dong.chiet_khau_kieu or "phan_tram"
        if ck_kieu not in ("phan_tram", "gia_tri"):
            raise ValueError(f'Kiểu chiết khấu của "{ten_sp}" phải là phần trăm hoặc số tiền.')
        cau_loi_ck = f'Chiết khấu của "{ten_sp}" phải là số không âm.'
        ck_gia_tri = doc_so_thuc(dong.chiet_khau_gia_tri or 0, cau_loi_ck)
        if ck_gia_tri < 0:
            raise ValueError(cau_loi_ck)
        if ck_kieu == "phan_tram" and ck_gia_tri > 100:
            raise ValueError(f'Chiết khấu của "{ten_sp}" tối đa 100%.')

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

        cu = dong_cu_theo_san_pham.get(sp["id"])
        giu_nguyen = (
            cu is not None and bool(cu["la_don_vi_chinh"]) == la_chinh
            and cu["ten_don_vi"].lower() == ten_don_vi.lower()
        )
        # Dòng đã lưu, không đổi sản phẩm hay đơn vị và không làm mới giá: giữ ảnh chụp cũ
        giu_anh_chup = giu_nguyen and not dong.lam_moi_gia and not doi_bang_gia
        if giu_nguyen:
            ma_sp, ten_ct, ten_chinh_ct = cu["ma_san_pham"], cu["ten_san_pham"], cu["ten_don_vi_chinh"]
            ten_don_vi, he_so = cu["ten_don_vi"], cu["he_so_quy_doi"]
        else:
            ma_dong = ket_noi.execute(
                "SELECT ma FROM ma_san_pham WHERE san_pham_id = ? ORDER BY rowid LIMIT 1", (sp["id"],)
            ).fetchone()
            ma_sp = ma_dong["ma"] if ma_dong else ""
            ten_ct, ten_chinh_ct = ten_sp, ten_chinh

        # Giá bảng giá bán lẻ của dòng: giữ giá cũ đã lưu, hoặc lấy giá hiện tại
        if giu_anh_chup and cu["don_gia_bang_gia"] is not None:
            gia_bang_gia = cu["don_gia_bang_gia"]
        else:
            gia_bang_gia = lay_gia_dang_ban(ket_noi, sp["id"], ten_sp, la_chinh, ten_don_vi, bang_gia_id)
        gia_sua_tay = don_gia_gui is not None
        if not gia_sua_tay and gia_bang_gia is None:
            raise ValueError(f'Sản phẩm "{ten_sp}" chưa có giá trong bảng giá đã chọn, hãy nhập đơn giá.')

        # Bảng định mức mà dòng thuộc về: chỉ dòng đơn vị chính và không gõ tay giá.
        # Dòng đã lưu giữ bảng cũ; dòng mới, làm mới giá hoặc làm mới định mức lấy bảng hiện tại.
        bang_id = None
        if co_dinh_muc and la_chinh and not gia_sua_tay:
            if giu_anh_chup and not lam_moi_dinh_muc:
                bang_id = cu["bang_dinh_muc_id"]
            else:
                bang_id = tim_bang_dinh_muc_hien_tai(ket_noi, sp["id"])

        cac_dong_tinh.append({
            "san_pham_id": sp["id"], "ma_san_pham": ma_sp, "ten_san_pham": ten_ct,
            "ten_don_vi_chinh": ten_chinh_ct, "ten_don_vi": ten_don_vi, "la_don_vi_chinh": int(la_chinh),
            "he_so_quy_doi": he_so, "so_luong": so_luong, "don_gia_bang_gia": gia_bang_gia,
            "gia_sua_tay": int(gia_sua_tay), "don_gia_gui": don_gia_gui,
            "bang_dinh_muc_id": bang_id, "trong_khoi": False, "muc_giam": None,
            "chiet_khau_kieu": ck_kieu, "chiet_khau_gia_tri": ck_gia_tri, "ghi_chu": (dong.ghi_chu or "").strip(),
        })

    # Gom các dòng theo bảng định mức rồi xét từng khối
    cac_nhom = {}
    for d in cac_dong_tinh:
        if d["bang_dinh_muc_id"] is not None:
            cac_nhom.setdefault(d["bang_dinh_muc_id"], []).append(d)

    cac_khoi = []
    for bang_id, cac_dong_nhom in cac_nhom.items():
        # Các mức: ảnh chụp đã lưu của khối này (nếu có và không làm mới), không thì các mức hiện tại
        anh_chup = khoi_cu.get(bang_id)
        if anh_chup is not None and not lam_moi_dinh_muc:
            quy_tac = anh_chup
        else:
            quy_tac = doc_quy_tac_hien_tai(ket_noi, bang_id)
        if quy_tac is None or not quy_tac["cac_cong_thuc"]:
            # Bảng đã bị xóa mà không có ảnh chụp: các dòng coi như không thuộc bảng nào
            for d in cac_dong_nhom:
                d["bang_dinh_muc_id"] = None
            continue

        so_luong_gop = sum(d["so_luong"] for d in cac_dong_nhom)
        muc = chon_cong_thuc(quy_tac["cac_cong_thuc"], so_luong_gop)
        if muc is None:
            # Chưa đạt mức nào: không có khối, giá nguyên (dòng vẫn nhớ bảng đã thuộc về)
            continue
        khoi = {
            "bang_dinh_muc_id": bang_id, "nhan_hang": quy_tac["nhan_hang"], "phan_loai": quy_tac["phan_loai"],
            "cac_cong_thuc": quy_tac["cac_cong_thuc"], "so_luong_gop": so_luong_gop, "so_luong_dat": muc["so_luong"],
            "phep_tinh": muc["phep_tinh"], "kieu_so": muc["kieu_so"], "gia_tri": muc["gia_tri"],
            "khong_ap_dung": bang_id in khong_ap_dung,
        }
        cac_khoi.append(khoi)
        for d in cac_dong_nhom:
            d["trong_khoi"] = True
            # Khối đang tick không áp dụng thì vẫn giữ khối nhưng không giảm giá
            d["muc_giam"] = None if khoi["khong_ap_dung"] else muc

    # Tính đơn giá và thành tiền: đơn giá 2 số lẻ, thành tiền đến đồng; giá sau giảm không thấp hơn 0
    for d in cac_dong_tinh:
        if d["gia_sua_tay"]:
            gia = d["don_gia_gui"]
        else:
            gia = d["don_gia_bang_gia"]
            if d["muc_giam"] is not None:
                muc = d["muc_giam"]
                gia = max(0.0, tinh_mot_gia(gia, muc["phep_tinh"], muc["kieu_so"], muc["gia_tri"]))
        d["don_gia"] = lam_tron_len(gia, 2)
        # Chiết khấu dòng tính trên mỗi đơn vị rồi mới nhân số lượng (đúng cách tính trên form)
        if d["chiet_khau_kieu"] == "phan_tram":
            giam = d["don_gia"] * d["chiet_khau_gia_tri"] / 100
        else:
            giam = d["chiet_khau_gia_tri"]
        d["thanh_tien"] = lam_tron_len(d["so_luong"] * max(0.0, d["don_gia"] - giam), 0)
    return cac_dong_tinh, cac_khoi


def dinh_dang_dong(thu_tu, d):
    """Một dòng hàng ở dạng dict để trả về cho trang (từ dòng đã tính hoặc dòng đọc từ cơ sở dữ liệu)."""
    he_so = d["he_so_quy_doi"]
    return {
        "stt": thu_tu,
        "san_pham_id": d["san_pham_id"],
        "ma_san_pham": d["ma_san_pham"],
        "ten_san_pham": d["ten_san_pham"],
        "ten_don_vi": d["ten_don_vi"],
        "la_don_vi_chinh": bool(d["la_don_vi_chinh"]),
        "ten_don_vi_chinh": d["ten_don_vi_chinh"],
        "he_so_quy_doi": he_so,
        "so_luong": d["so_luong"],
        "don_gia_bang_gia": d["don_gia_bang_gia"],
        "don_gia": d["don_gia"],
        "thanh_tien": int(round(d["thanh_tien"])),
        # Dòng nhỏ cho đơn vị quy đổi: số lượng và giá theo đơn vị chính (ví dụ 12 chai, 20.000)
        "so_luong_don_vi_chinh": round(d["so_luong"] * he_so, 6),
        "don_gia_don_vi_chinh": round(d["don_gia"] / he_so, 2),
        "gia_sua_tay": bool(d["gia_sua_tay"]),
        "bang_dinh_muc_id": d["bang_dinh_muc_id"],
        "trong_khoi": bool(d["trong_khoi"]),
        "chiet_khau_kieu": d["chiet_khau_kieu"], "chiet_khau_gia_tri": d["chiet_khau_gia_tri"], "ghi_chu": d["ghi_chu"],
        # Kho xuất của dòng (dòng tính thử chưa có thì để trống)
        "kho_id": d.get("kho_id"),
        "ten_kho": d.get("ten_kho", ""),
    }


def khoi_thanh_dict(khoi, cac_dong):
    """Một khối ở dạng dict để trả về cho trang, kèm id và mã của các sản phẩm trong khối (theo thứ tự dòng)."""
    trong_khoi = [
        d for d in cac_dong if d["trong_khoi"] and d["bang_dinh_muc_id"] == khoi["bang_dinh_muc_id"]
    ]
    ket_qua = dict(khoi)
    ket_qua["san_pham_ids"] = [d["san_pham_id"] for d in trong_khoi]
    ket_qua["cac_ma"] = [d["ma_san_pham"] for d in trong_khoi]
    return ket_qua


def bang_gia_cua_phieu(ket_noi, phieu_id, bang_gia_id, loai_hinh=None):
    """Chốt bảng giá để tính các dòng của một phiếu (phieu_id là None nếu phiếu mới).
    Trả về (id bảng giá, có áp dụng định mức không, vừa đổi sang bảng giá khác không).
    Chỉ bảng giá bán lẻ mặc định mới áp dụng định mức giá, và phiếu bán sỉ thì không bao giờ áp dụng.
    loai_hinh trống: lấy loại hình đã lưu của phiếu (phiếu mới coi là bán cho người tiêu dùng)."""
    bang_cu_id = None
    if phieu_id is not None:
        dong = ket_noi.execute(
            "SELECT bang_gia_id, loai_hinh FROM phieu_ban WHERE id = ?", (phieu_id,)).fetchone()
        bang_cu_id = None if dong is None else dong["bang_gia_id"]
        if not loai_hinh and dong is not None:
            loai_hinh = dong["loai_hinh"]
    bang_id, ma_mac_dinh = chot_bang_gia(ket_noi, bang_gia_id, bang_cu_id, dang_sua=phieu_id is not None)
    doi_bang = phieu_id is not None and bang_cu_id is not None and bang_id != bang_cu_id
    return bang_id, ma_mac_dinh == "ban_le" and loai_hinh != "ban_si", doi_bang


def xem_truoc_dong_hang(ket_noi, phieu_id, cac_dong, cac_khoi_khong_ap_dung=None, lam_moi_dinh_muc=False,
                        bang_gia_id=None, loai_hinh=None):
    """TÍNH THỬ các dòng hàng (giá, khối định mức, tổng) đúng như khi lưu nhưng KHÔNG ghi gì.
    phieu_id là phiếu đang sửa (để giữ ảnh chụp cũ), None nếu là phiếu mới. bang_gia_id: bảng giá đang chọn
    trên form (để trống là bảng giá của phiếu đang sửa, hoặc bảng giá bán lẻ mặc định nếu là phiếu mới)."""
    bang_id, co_dinh_muc, doi_bang = bang_gia_cua_phieu(ket_noi, phieu_id, bang_gia_id, loai_hinh)
    cac_dong_tinh, cac_khoi = chuan_bi_cac_dong(
        ket_noi, phieu_id, cac_dong, cac_khoi_khong_ap_dung, lam_moi_dinh_muc, bang_id, co_dinh_muc, doi_bang
    )
    cac_dong_ket_qua = [dinh_dang_dong(thu_tu, d) for thu_tu, d in enumerate(cac_dong_tinh, start=1)]
    return {
        "bang_gia_id": bang_id,
        "co_dinh_muc": co_dinh_muc,
        "cac_dong": cac_dong_ket_qua,
        "cac_khoi": [khoi_thanh_dict(k, cac_dong_ket_qua) for k in cac_khoi],
        "tong_thanh_toan": int(round(sum(d["thanh_tien"] for d in cac_dong_tinh))),
    }


def ghi_cac_dong(ket_noi, phieu_id, cac_dong, cac_khoi_khong_ap_dung=None, lam_moi_dinh_muc=False,
                 kho_phieu_id=None, bang_gia_id=None, co_dinh_muc=True, doi_bang_gia=False):
    """Thay toàn bộ dòng hàng và khối định mức của phiếu (đã tính và kiểm tra trước khi ghi nên báo lỗi thì chưa ghi gì).
    kho_phieu_id: kho chung của phiếu, mọi dòng hàng đều xuất từ kho này."""
    # Nhận cả dict (từ giao diện) lẫn object
    cac_dong = [d if isinstance(d, DongPhieuBan) else DongPhieuBan(**d) for d in cac_dong]
    cac_dong_tinh, cac_khoi = chuan_bi_cac_dong(
        ket_noi, phieu_id, cac_dong, cac_khoi_khong_ap_dung, lam_moi_dinh_muc, bang_gia_id, co_dinh_muc, doi_bang_gia
    )
    cac_kho = [kho_phieu_id] * len(cac_dong_tinh)
    # Giá vốn đã khóa của sản phẩm cũ (cùng kho) được giữ lại khi ghi lại các dòng
    da_khoa = {(r["san_pham_id"], r["kho_id"]): (r["gia_von"], r["gia_von_uoc_tinh"]) for r in ket_noi.execute(
        "SELECT san_pham_id, kho_id, gia_von, gia_von_uoc_tinh FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ? AND gia_von IS NOT NULL",
        (phieu_id,))}
    ket_noi.execute("DELETE FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ?", (phieu_id,))
    ket_noi.execute("DELETE FROM khoi_dinh_muc_phieu_ban WHERE phieu_ban_id = ?", (phieu_id,))
    for thu_tu, d in enumerate(cac_dong_tinh, start=1):
        ket_noi.execute(
            """INSERT INTO chi_tiet_phieu_ban
               (phieu_ban_id, thu_tu, san_pham_id, ma_san_pham, ten_san_pham, ten_don_vi_chinh, ten_don_vi,
                la_don_vi_chinh, he_so_quy_doi, so_luong, don_gia_bang_gia, don_gia, thanh_tien,
                gia_sua_tay, bang_dinh_muc_id, kho_id, chiet_khau_kieu, chiet_khau_gia_tri, ghi_chu)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (phieu_id, thu_tu, d["san_pham_id"], d["ma_san_pham"], d["ten_san_pham"], d["ten_don_vi_chinh"],
             d["ten_don_vi"], d["la_don_vi_chinh"], d["he_so_quy_doi"], d["so_luong"], d["don_gia_bang_gia"],
             d["don_gia"], d["thanh_tien"], d["gia_sua_tay"], d["bang_dinh_muc_id"], cac_kho[thu_tu - 1],
             d["chiet_khau_kieu"], d["chiet_khau_gia_tri"], d["ghi_chu"]),
        )
    for (san_pham_id, kho_id), (gia_von, uoc_tinh) in da_khoa.items():
        ket_noi.execute(
            "UPDATE chi_tiet_phieu_ban SET gia_von = ?, gia_von_uoc_tinh = ? WHERE phieu_ban_id = ? AND san_pham_id = ? AND kho_id IS ?",
            (gia_von, uoc_tinh, phieu_id, san_pham_id, kho_id))
    for k in cac_khoi:
        ket_noi.execute(
            """INSERT INTO khoi_dinh_muc_phieu_ban
               (phieu_ban_id, bang_dinh_muc_id, nhan_hang, phan_loai, cac_cong_thuc, so_luong_gop, so_luong_dat,
                phep_tinh, kieu_so, gia_tri, khong_ap_dung)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (phieu_id, k["bang_dinh_muc_id"], k["nhan_hang"], k["phan_loai"],
             json.dumps(k["cac_cong_thuc"], ensure_ascii=False), k["so_luong_gop"], k["so_luong_dat"],
             k["phep_tinh"], k["kieu_so"], k["gia_tri"], int(k["khong_ap_dung"])),
        )


# ---------------------------------------------------------------- Đọc phiếu

def doc_cac_dong(ket_noi, phieu_id):
    """Các dòng hàng của một phiếu, theo thứ tự trên form. Đọc từ ảnh chụp đã lưu, không tính lại theo giá hiện tại."""
    cac_bang_co_khoi = {
        k["bang_dinh_muc_id"]
        for k in ket_noi.execute("SELECT bang_dinh_muc_id FROM khoi_dinh_muc_phieu_ban WHERE phieu_ban_id = ?", (phieu_id,))
    }
    cac_dong = []
    for dong in ket_noi.execute(
        """SELECT c.*, k.ten_kho FROM chi_tiet_phieu_ban c LEFT JOIN kho k ON k.id = c.kho_id
           WHERE c.phieu_ban_id = ? ORDER BY c.thu_tu""", (phieu_id,)
    ):
        trong_khoi = (
            bool(dong["la_don_vi_chinh"]) and not dong["gia_sua_tay"] and dong["bang_dinh_muc_id"] in cac_bang_co_khoi
        )
        cac_dong.append(dinh_dang_dong(dong["thu_tu"], {
            "san_pham_id": dong["san_pham_id"], "ma_san_pham": dong["ma_san_pham"],
            "ten_san_pham": dong["ten_san_pham"], "ten_don_vi": dong["ten_don_vi"],
            "la_don_vi_chinh": dong["la_don_vi_chinh"], "ten_don_vi_chinh": dong["ten_don_vi_chinh"],
            "he_so_quy_doi": dong["he_so_quy_doi"], "so_luong": dong["so_luong"],
            "don_gia_bang_gia": dong["don_gia_bang_gia"], "don_gia": dong["don_gia"],
            "thanh_tien": dong["thanh_tien"], "gia_sua_tay": dong["gia_sua_tay"],
            "bang_dinh_muc_id": dong["bang_dinh_muc_id"], "trong_khoi": trong_khoi,
            "kho_id": dong["kho_id"], "ten_kho": dong["ten_kho"] or "",
            "chiet_khau_kieu": dong["chiet_khau_kieu"], "chiet_khau_gia_tri": dong["chiet_khau_gia_tri"],
            "ghi_chu": dong["ghi_chu"],
        }))
    return cac_dong


def doc_cac_khoi(ket_noi, phieu_id, cac_dong):
    """Các khối định mức đã lưu của phiếu (đọc từ ảnh chụp), kèm sản phẩm của từng khối. cac_dong là các dòng đã đọc."""
    cac_khoi = []
    for khoi in ket_noi.execute("SELECT * FROM khoi_dinh_muc_phieu_ban WHERE phieu_ban_id = ? ORDER BY id", (phieu_id,)):
        cac_khoi.append(khoi_thanh_dict({
            "bang_dinh_muc_id": khoi["bang_dinh_muc_id"], "nhan_hang": khoi["nhan_hang"],
            "phan_loai": khoi["phan_loai"], "cac_cong_thuc": json.loads(khoi["cac_cong_thuc"]),
            "so_luong_gop": khoi["so_luong_gop"], "so_luong_dat": khoi["so_luong_dat"],
            "phep_tinh": khoi["phep_tinh"], "kieu_so": khoi["kieu_so"], "gia_tri": khoi["gia_tri"],
            "khong_ap_dung": bool(khoi["khong_ap_dung"]),
        }, cac_dong))
    return cac_khoi


# Câu lệnh đọc phiếu kèm mã và tên khách hàng, số dòng và tổng thanh toán
CAU_LENH_DOC_PHIEU = """
    SELECT p.id, p.ma_phieu, p.ngay_gio, p.ngay_gio_hoan_thanh, p.trang_thai, p.loai_hinh, p.khach_hang_id, p.ghi_chu,
           p.chiet_khau_kieu, p.chiet_khau_gia_tri, p.hinh_thuc_thanh_toan, p.khach_tra, p.thu_tien_ngay,
           p.kho_id, p.kho_da_chon, k.ten_kho, p.bang_gia_id, bg.ten_bang_gia, bg.ma_mac_dinh AS ma_bang_gia_mac_dinh,
           d.ma_doi_tac, d.ten_doi_tac,
           (SELECT COUNT(*) FROM chi_tiet_phieu_ban c WHERE c.phieu_ban_id = p.id) AS so_dong,
           (SELECT COALESCE(SUM(c.thanh_tien), 0) FROM chi_tiet_phieu_ban c WHERE c.phieu_ban_id = p.id)
               AS tong_thanh_toan,
           (SELECT COALESCE(SUM(t.gia_tri + t.giam_tru), 0) FROM phieu_thu t WHERE t.phieu_ban_id = p.id AND t.trang_thai = 'hoan_thanh')
               AS da_thu_phieu_thu,
           (SELECT COALESCE(SUM(r.tong_tien), 0) FROM phieu_tra_hang r WHERE r.phieu_ban_id = p.id AND r.loai = 'da_ban' AND r.trang_thai = 'hoan_thanh')
               AS da_tra_hang
    FROM phieu_ban p LEFT JOIN doi_tac d ON d.id = p.khach_hang_id LEFT JOIN kho k ON k.id = p.kho_id
         LEFT JOIN bang_gia bg ON bg.id = p.bang_gia_id
"""


def dong_thanh_phieu(dong):
    """Đổi một dòng đọc từ cơ sở dữ liệu thành dict của phiếu. Không có khách hàng thì mã và tên khách để trống."""
    co_khach = dong["khach_hang_id"] is not None
    ket_qua = {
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
        "ngay_gio_hoan_thanh": dong["ngay_gio_hoan_thanh"],
        # Kho chung của phiếu (mọi dòng hàng xuất từ kho này)
        "kho_id": dong["kho_id"],
        "ten_kho": dong["ten_kho"] or "",
        "kho_da_chon": bool(dong["kho_da_chon"]),   # False: chưa chọn kho xuất (tồn trừ ở kho mặc định)
        # Bảng giá của phiếu; chỉ bảng giá bán lẻ mặc định mới áp dụng định mức giá
        "bang_gia_id": dong["bang_gia_id"],
        "ten_bang_gia": dong["ten_bang_gia"] or "",
        "co_dinh_muc": dong["ma_bang_gia_mac_dinh"] == "ban_le" and dong["loai_hinh"] != "ban_si",
        "so_dong": dong["so_dong"],
        # Chiết khấu cả hóa đơn; tong_thanh_toan là số tiền phải trả sau chiết khấu
        "chiet_khau_kieu": dong["chiet_khau_kieu"],
        "chiet_khau_gia_tri": dong["chiet_khau_gia_tri"],
        "hinh_thuc_thanh_toan": dong["hinh_thuc_thanh_toan"],
        "khach_tra": int(round(dong["khach_tra"])),
        "cong_tien_hang": int(round(dong["tong_thanh_toan"])),
        "tien_chiet_khau": tinh_chiet_khau_hoa_don(
            int(round(dong["tong_thanh_toan"])), dong["chiet_khau_kieu"], dong["chiet_khau_gia_tri"]),
        "tong_thanh_toan": int(round(dong["tong_thanh_toan"])) - tinh_chiet_khau_hoa_don(
            int(round(dong["tong_thanh_toan"])), dong["chiet_khau_kieu"], dong["chiet_khau_gia_tri"]),
    }
    # Thu tiền: số đã thu (các phiếu thu còn hiệu lực), còn nợ và tình trạng thanh toán (chỉ phiếu Hoàn thành có)
    ket_qua["thu_tien_ngay"] = bool(dong["thu_tien_ngay"])
    da_thu = dong["da_thu_phieu_thu"] + dong["da_tra_hang"]   # phiếu thu + hàng khách trả lại
    ket_qua["da_thu"] = da_thu
    ket_qua["con_no"] = max(0, ket_qua["tong_thanh_toan"] - da_thu) if dong["trang_thai"] == "hoan_thanh" else 0
    ket_qua["tt_thanh_toan"] = phieu_thu.tt_thanh_toan(dong["trang_thai"], ket_qua["tong_thanh_toan"], da_thu)
    ket_qua["ten_tt_thanh_toan"] = phieu_thu.TEN_TT_THANH_TOAN[ket_qua["tt_thanh_toan"]]
    return ket_qua


def doc_phieu_ban(ket_noi, phieu_id):
    """Một phiếu bán (kèm các dòng hàng và các khối định mức) theo id nội bộ; không có thì trả về None."""
    dong = ket_noi.execute(CAU_LENH_DOC_PHIEU + " WHERE p.id = ? AND p.da_xoa = 0", (phieu_id,)).fetchone()
    if dong is None:
        return None
    phieu = dong_thanh_phieu(dong)
    phieu["cac_dong"] = doc_cac_dong(ket_noi, phieu_id)
    phieu["cac_khoi"] = doc_cac_khoi(ket_noi, phieu_id, phieu["cac_dong"])
    return phieu


def tim_kiem_phieu_ban(ket_noi, tu_khoa="", trang_thai=""):
    """Danh sách phiếu bán (không kèm dòng hàng), mới nhất lên trước. tu_khoa tìm trong mã phiếu, loại hình,
    mã và tên khách hàng, ghi chú (không phân biệt hoa thường); trang_thai để trống là lấy mọi trạng thái."""
    tu_khoa = " ".join((tu_khoa or "").split()).lower()
    cau_lenh = CAU_LENH_DOC_PHIEU + " WHERE p.da_xoa = 0"
    tham_so = []
    if trang_thai:
        cau_lenh += " AND p.trang_thai = ?"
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

def dem_dong_hang(ket_noi, phieu_id):
    """Số dòng hàng đang có của phiếu."""
    return ket_noi.execute(
        "SELECT COUNT(*) AS n FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ?", (phieu_id,)
    ).fetchone()["n"]


def kiem_tra_co_the_hoan_thanh(ket_noi, phieu_id):
    """Quy tắc: phiếu phải có ít nhất một dòng hàng mới hoàn thành được."""
    if dem_dong_hang(ket_noi, phieu_id) == 0:
        raise ValueError("Phiếu chưa có dòng hàng nào nên chưa thể hoàn thành.")


def tao_phieu_thu_ngay(ket_noi, phieu_id):
    """Phiếu vừa hoàn thành mà đã chọn "Thu tiền ngay" thì tự tạo phiếu thu thu đủ (nếu chưa có phiếu thu nào và có tiền
    để thu). Không commit."""
    pb = doc_phieu_ban(ket_noi, phieu_id)
    if pb["thu_tien_ngay"] and pb["tong_thanh_toan"] > 0 and phieu_thu.so_phieu_thu_hieu_luc(ket_noi, phieu_id) == 0:
        phieu_thu.tao_phieu_thu_cho_phieu_ban(ket_noi, pb, pb["tong_thanh_toan"])


def luu_phieu_ban_moi(phieu, thoi_diem=None):
    """Lưu một phiếu bán mới: tự tạo mã phiếu theo ngày của phiếu, ngày giờ lấy theo phieu.ngay_gio (để trống là
    giờ hiện tại), trạng thái Đặt hàng (hoặc Hoàn thành nếu phieu.trang_thai là hoan_thanh), kèm các dòng hàng
    (nếu có). Trả về id nội bộ. Có lỗi thì không ghi gì cả."""
    phieu.kiem_tra()
    # Ngày giờ: người dùng nhập thì dùng, không thì thoi_diem (chỉ để kiểm thử) hoặc giờ hiện tại
    if phieu.ngay_gio:
        thoi_diem = datetime.strptime(phieu.ngay_gio, "%Y-%m-%d %H:%M:%S")
    elif thoi_diem is None:
        thoi_diem = datetime.now()
    trang_thai = phieu.trang_thai or "dat_hang"
    ket_noi = mo_ket_noi()
    try:
        kiem_tra_khach_hang(ket_noi, phieu.khach_hang_id)
        kho_phieu_id, kho_da_chon = chot_kho_xuat(ket_noi, phieu.kho_id, phieu.bo_chon_kho)
        bang_id, co_dinh_muc, _ = bang_gia_cua_phieu(ket_noi, None, phieu.bang_gia_id, phieu.loai_hinh)
        loai_hinh = phieu.loai_hinh or "nguoi_tieu_dung"
        ck_kieu, ck_gia_tri = chot_chiet_khau(phieu)
        hinh_thuc, khach_tra = chot_thanh_toan(phieu)
        ma_phieu = tao_ma_phieu_ban(ket_noi, thoi_diem)
        ngay_gio = thoi_diem.strftime("%Y-%m-%d %H:%M:%S")
        con_tro = ket_noi.execute(
            """INSERT INTO phieu_ban
                   (ma_phieu, ngay_gio, trang_thai, loai_hinh, khach_hang_id, ghi_chu, kho_id, kho_da_chon, bang_gia_id,
                    chiet_khau_kieu, chiet_khau_gia_tri, hinh_thuc_thanh_toan, khach_tra, thu_tien_ngay)
               VALUES (?, ?, 'dat_hang', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (ma_phieu, ngay_gio, loai_hinh, phieu.khach_hang_id, phieu.ghi_chu, kho_phieu_id, int(kho_da_chon), bang_id,
             ck_kieu, ck_gia_tri, hinh_thuc, khach_tra, 1 if phieu.thu_tien_ngay else 0),
        )
        phieu_id = con_tro.lastrowid
        if phieu.cac_dong:
            ghi_cac_dong(
                ket_noi, phieu_id, phieu.cac_dong, phieu.cac_khoi_khong_ap_dung, phieu.lam_moi_dinh_muc,
                kho_phieu_id, bang_id, co_dinh_muc,
            )
        if kho_da_chon:
            kiem_tra_san_pham_trong_kho(ket_noi, phieu_id, kho_phieu_id)
        if trang_thai == "hoan_thanh":
            kiem_tra_co_the_hoan_thanh(ket_noi, phieu_id)
            ket_noi.execute(
                "UPDATE phieu_ban SET trang_thai = 'hoan_thanh', ngay_gio_hoan_thanh = ? WHERE id = ?",
                (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), phieu_id),
            )
            tao_phieu_thu_ngay(ket_noi, phieu_id)
        khoa_gia_von(ket_noi, phieu_id)
        ket_noi.commit()
        phieu.kho_id = kho_phieu_id
        phieu.bang_gia_id = bang_id
        phieu.id = phieu_id
        phieu.ma_phieu = ma_phieu
        phieu.ngay_gio = ngay_gio
        phieu.trang_thai = trang_thai
        return phieu.id
    except Exception:
        # Có lỗi thì hủy hết, mã phiếu không bị tốn
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def luu_sua_phieu_ban(phieu):
    """Lưu thay đổi của một phiếu bán đã có (object phải có id).
    - Phiếu Đặt hàng: sửa được ngày giờ, khách hàng, ghi chú, kho, bảng giá và dòng hàng (nếu phieu.cac_dong khác None);
      phieu.trang_thai là "hoan_thanh" thì lưu xong chuyển sang Hoàn thành.
    - Phiếu Hoàn thành: sửa và lưu trực tiếp, trạng thái giữ nguyên; phiếu thu đã thu đủ tự tăng / giảm theo tổng mới.
      Còn phiếu trả hàng thì chưa sửa được. Gửi trang_thai "dat_hang" là mở lại (phải hủy phiếu thu trước).
    - Phiếu Đã hủy: không sửa được.
    Mã phiếu giữ nguyên (kể cả khi đổi ngày)."""
    if phieu.id is None:
        raise ValueError("Phiếu bán chưa được lưu nên không thể sửa.")
    phieu.kiem_tra()
    ket_noi = mo_ket_noi()
    try:
        cu = doc_phieu_ban(ket_noi, phieu.id)
        if cu is None:
            raise ValueError("Không tìm thấy phiếu bán.")
        dich = phieu.trang_thai or cu["trang_thai"]
        mo_lai = False
        sua_hoan_thanh = False      # sửa phiếu Hoàn thành mà vẫn giữ Hoàn thành
        da_thu_du = False
        if cu["trang_thai"] == "da_huy":
            raise ValueError(f"Phiếu {cu['ma_phieu']} đã hủy, không sửa được.")
        if cu["trang_thai"] == "hoan_thanh":
            if dich == "dat_hang":
                mo_lai = True
            else:
                sua_hoan_thanh = True
                tra_hang.chan_neu_con_phieu_tra_hang(ket_noi, "da_ban", cu["id"], cu["ma_phieu"])
                # Xét "đã thu đủ" theo nội dung trước khi sửa
                da_thu_du = (phieu_thu.so_phieu_thu_hieu_luc(ket_noi, cu["id"]) > 0
                             and phieu_thu.tong_da_thu(ket_noi, cu["id"]) >= cu["tong_thanh_toan"] - 0.005)
        # Giữ nguyên khách cũ thì không kiểm tra lại (khách ngừng giao dịch sau này không làm phiếu cũ hết sửa được)
        if phieu.khach_hang_id != cu["khach_hang_id"]:
            kiem_tra_khach_hang(ket_noi, phieu.khach_hang_id)
        # Kho chung và bảng giá: không gửi thì giữ cái cũ
        kho_phieu_id, kho_da_chon = chot_kho_xuat(ket_noi, phieu.kho_id, phieu.bo_chon_kho, cu)
        bang_id, co_dinh_muc, doi_bang = bang_gia_cua_phieu(ket_noi, phieu.id, phieu.bang_gia_id, phieu.loai_hinh)
        loai_hinh = phieu.loai_hinh or cu["loai_hinh"]
        ngay_gio = phieu.ngay_gio or cu["ngay_gio"]
        ck_kieu, ck_gia_tri = chot_chiet_khau(phieu, cu)
        hinh_thuc, khach_tra = chot_thanh_toan(phieu, cu)
        # Phiếu đã thu tiền (còn phiếu thu hiệu lực) thì phải hủy phiếu thu trước khi mở lại để sửa
        if mo_lai:
            phieu_thu.chan_neu_con_phieu_thu(ket_noi, cu["id"], cu["ma_phieu"])
            tra_hang.chan_neu_con_phieu_tra_hang(ket_noi, "da_ban", cu["id"], cu["ma_phieu"])
        thu_ngay = int(cu["thu_tien_ngay"]) if phieu.thu_tien_ngay is None else (1 if phieu.thu_tien_ngay else 0)
        # Đổi từ "Đã thu tiền" sang "Chưa thu tiền" khi còn phiếu thu hiệu lực: chặn, phải hủy phiếu thu trước
        if cu["thu_tien_ngay"] and not thu_ngay:
            cac_ma = [d["ma_phieu"] for d in ket_noi.execute(
                "SELECT ma_phieu FROM phieu_thu WHERE phieu_ban_id = ? AND trang_thai = 'hoan_thanh' ORDER BY id",
                (cu["id"],))]
            if cac_ma:
                raise ValueError(
                    f"{cu['ma_phieu']} đã phát sinh {', '.join(cac_ma)}, muốn sửa hãy hủy phiếu phát sinh trước.")
        # Loại hình: không gửi thì giữ loại hình cũ
        ket_noi.execute(
            """UPDATE phieu_ban SET khach_hang_id = ?, ghi_chu = ?, kho_id = ?, kho_da_chon = ?, bang_gia_id = ?,
                      ngay_gio = ?, chiet_khau_kieu = ?, chiet_khau_gia_tri = ?, hinh_thuc_thanh_toan = ?,
                      khach_tra = ?, thu_tien_ngay = ?, loai_hinh = ?
               WHERE id = ?""",
            (phieu.khach_hang_id, phieu.ghi_chu, kho_phieu_id, int(kho_da_chon), bang_id, ngay_gio,
             ck_kieu, ck_gia_tri, hinh_thuc, khach_tra, thu_ngay, loai_hinh, phieu.id),
        )
        # Đổi kho chung mà không gửi lại dòng hàng thì các dòng đã lưu cũng chuyển sang kho mới
        if phieu.cac_dong is None and kho_phieu_id != cu["kho_id"]:
            ket_noi.execute("UPDATE chi_tiet_phieu_ban SET kho_id = ? WHERE phieu_ban_id = ?", (kho_phieu_id, phieu.id))
        # Có gửi danh sách dòng hàng thì thay toàn bộ dòng hàng; không gửi (None) thì giữ nguyên
        # (đổi bảng giá mà không gửi lại dòng hàng thì dòng hàng giữ giá cũ cho đến khi gửi lại)
        if phieu.cac_dong is not None:
            ghi_cac_dong(
                ket_noi, phieu.id, phieu.cac_dong, phieu.cac_khoi_khong_ap_dung, phieu.lam_moi_dinh_muc,
                kho_phieu_id, bang_id, co_dinh_muc, doi_bang,
            )
        if kho_da_chon:
            kiem_tra_san_pham_trong_kho(ket_noi, phieu.id, kho_phieu_id)
        trang_thai_sau = cu["trang_thai"]
        if mo_lai:
            ket_noi.execute("UPDATE phieu_ban SET trang_thai = 'dat_hang', ngay_gio_hoan_thanh = NULL WHERE id = ?", (phieu.id,))
            trang_thai_sau = "dat_hang"
        if sua_hoan_thanh:
            kiem_tra_co_the_hoan_thanh(ket_noi, phieu.id)
            moi = doc_phieu_ban(ket_noi, phieu.id)
            phieu_thu.dieu_chinh_theo_phieu_ban(ket_noi, moi, da_thu_du)
            # Vừa đổi từ "Chưa thu tiền" sang "Thu tiền ngay" thì tạo phiếu thu (nếu chưa có)
            if thu_ngay and not cu["thu_tien_ngay"]:
                tao_phieu_thu_ngay(ket_noi, phieu.id)
        elif dich == "hoan_thanh":
            kiem_tra_co_the_hoan_thanh(ket_noi, phieu.id)
            ket_noi.execute(
                "UPDATE phieu_ban SET trang_thai = 'hoan_thanh', ngay_gio_hoan_thanh = ? WHERE id = ?",
                (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), phieu.id),
            )
            tao_phieu_thu_ngay(ket_noi, phieu.id)
            trang_thai_sau = "hoan_thanh"
        khoa_gia_von(ket_noi, phieu.id)
        ket_noi.commit()
        phieu.kho_id = kho_phieu_id
        phieu.bang_gia_id = bang_id
        phieu.ma_phieu = cu["ma_phieu"]
        phieu.ngay_gio = ngay_gio
        phieu.trang_thai = trang_thai_sau
        phieu.loai_hinh = loai_hinh
    except Exception:
        # Có lỗi thì hủy hết, phiếu giữ nguyên như cũ
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def doi_trang_thai_phieu_ban(phieu_id, trang_thai_moi):
    """Đổi trạng thái phiếu bán theo các bước được phép (Đặt hàng sang Hoàn thành hoặc Hủy; Hoàn thành mở lại
    về Đặt hàng). Trả về phiếu sau khi đổi. Hủy phiếu chỉ đổi trạng thái; muốn xóa hẳn dùng xoa_phieu_ban."""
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
        if trang_thai_moi == "hoan_thanh":
            kiem_tra_co_the_hoan_thanh(ket_noi, phieu_id)
            if phieu["kho_da_chon"]:
                kiem_tra_san_pham_trong_kho(ket_noi, phieu_id, phieu["kho_id"])
        # Phiếu hoàn thành đã có phiếu thu thì chưa mở lại / hủy được
        if phieu["trang_thai"] == "hoan_thanh":
            phieu_thu.chan_neu_con_phieu_thu(ket_noi, phieu_id, phieu["ma_phieu"])
            tra_hang.chan_neu_con_phieu_tra_hang(ket_noi, "da_ban", phieu_id, phieu["ma_phieu"])

        # Ghi ngày giờ hoàn thành khi hoàn thành; mở lại hoặc hủy thì xóa
        gio_hoan_thanh = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if trang_thai_moi == "hoan_thanh" else None
        ket_noi.execute(
            "UPDATE phieu_ban SET trang_thai = ?, ngay_gio_hoan_thanh = ? WHERE id = ?",
            (trang_thai_moi, gio_hoan_thanh, phieu_id),
        )
        if trang_thai_moi == "hoan_thanh":
            tao_phieu_thu_ngay(ket_noi, phieu_id)
        khoa_gia_von(ket_noi, phieu_id)
        ket_noi.commit()
        return doc_phieu_ban(ket_noi, phieu_id)
    except Exception:
        # Có lỗi thì hủy hết, phiếu giữ nguyên như cũ
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def xoa_phieu_ban(phieu_id, xoa_kem_chung_tu=False):
    """Xóa (xóa mềm) một phiếu bán ở mọi trạng thái. Còn phiếu thu thì phải được đồng ý (xoa_kem_chung_tu) và phiếu thu
    bị xóa theo. Phiếu chuyển Đã hủy nên tồn kho được trả lại. Còn phiếu trả hàng hiệu lực thì phải hủy phiếu đó trước."""
    ket_noi = mo_ket_noi()
    try:
        phieu = doc_phieu_ban(ket_noi, phieu_id)
        if phieu is None:
            raise ValueError("Không tìm thấy phiếu bán cần xóa.")
        tra_hang.chan_neu_con_phieu_tra_hang(ket_noi, "da_ban", phieu_id, phieu["ma_phieu"])
        chung_tu.xoa_kem_chung_tu(ket_noi, "phieu_ban", phieu_id, phieu["ma_phieu"], xoa_kem_chung_tu)
        ket_noi.execute(
            "UPDATE phieu_ban SET trang_thai = 'da_huy', ngay_gio_hoan_thanh = NULL, da_xoa = 1 WHERE id = ?", (phieu_id,))
        ket_noi.commit()
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def huy_phieu_ban(phieu_id):
    """Hủy phiếu bán (chỉ khi đang Đặt hàng). Phiếu đã hủy vẫn nằm trong danh sách để tra cứu."""
    return doi_trang_thai_phieu_ban(phieu_id, "da_huy")


# ---------------------------------------------------------------- Tìm sản phẩm để bán

def tim_san_pham_de_ban(ket_noi, tu_khoa, so_ket_qua_toi_da=20, bang_gia_id=None):
    """Tìm sản phẩm để thêm vào dòng hàng của phiếu bán lẻ. tu_khoa tìm trong tên và mã (mã sản phẩm hoặc mã
    đơn vị quy đổi), không phân biệt hoa thường; chỉ lấy sản phẩm đang bán. Khớp đúng nguyên mã (quét máy)
    thì xếp lên đầu và ghi khop_ma_chinh_xac. Mỗi sản phẩm kèm các đơn vị bán được: đơn vị chính (giá có thể trống)
    và các đơn vị quy đổi đã có giá trong bảng giá, chưa tick không bán. bang_gia_id: bảng giá lấy giá
    (để trống là bảng giá bán lẻ mặc định)."""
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
        if dong["ma_don_vi"]:    # mã đơn vị có thể để trống
            ma_don_vi.setdefault(dong["san_pham_id"], []).append(dong["ma_don_vi"])

    # Giá của mọi đơn vị trong bảng giá: {(id sản phẩm, tên đơn vị quy đổi hoặc "" là đơn vị chính): (giá, không bán)}
    bang_id, _ = chot_bang_gia(ket_noi, bang_gia_id)
    bang_gia = {}
    for dong in ket_noi.execute(
        "SELECT san_pham_id, ten_don_vi, gia, khong_ban FROM bang_gia_dong WHERE bang_gia_id = ?", (bang_id,)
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
        # Đơn vị quy đổi chưa bán được: kèm lý do để form hiện mờ và giải thích (chưa có giá / đã tick không bán)
        cac_don_vi_khong_ban = []
        for dv in don_vi_quy_doi.get(sp["id"], []):
            gia, khong_ban = bang_gia.get((sp["id"], dv["ten_don_vi"]), (None, False))
            if gia is not None and not khong_ban:
                cac_don_vi.append({
                    "ten_don_vi": dv["ten_don_vi"], "la_don_vi_chinh": False,
                    "he_so_quy_doi": dv["he_so_quy_doi"], "gia": gia,
                })
            else:
                cac_don_vi_khong_ban.append({
                    "ten_don_vi": dv["ten_don_vi"], "he_so_quy_doi": dv["he_so_quy_doi"],
                    "ly_do": "không bán" if khong_ban else "chưa có giá",
                })
        ket_qua.append({
            "san_pham_id": sp["id"],
            "ma_san_pham": (ma_san_pham.get(sp["id"]) or [""])[0],
            "ten_san_pham": sp["ten_san_pham"],
            "don_vi_chinh": sp["don_vi_tinh_chinh"],
            "khop_ma_chinh_xac": khop_chinh_xac,
            "cac_don_vi": cac_don_vi,
            "cac_don_vi_khong_ban": cac_don_vi_khong_ban,
        })

    # Khớp đúng nguyên mã lên đầu, rồi xếp theo tên
    ket_qua.sort(key=lambda s: (not s["khop_ma_chinh_xac"], s["ten_san_pham"].lower()))
    return ket_qua[:so_ket_qua_toi_da]


# ---------------------------------------------------------------- Giá vốn cho dòng hàng

def doc_gia_von_cac_san_pham(ket_noi, cac_san_pham_id, kho_id=None):
    """Giá vốn bình quân (tính cho 1 đơn vị chính) và gợi ý nhập gần nhất của các sản phẩm đã cho, để trang
    phiếu bán hiện gợi ý khi di chuột và cảnh báo giá bán thấp hơn giá vốn. Sản phẩm chưa nhập hàng hoặc không
    có thì cả hai để trống (None). Trả về {id sản phẩm: {"gia_von": ..., "goi_y": ..., "ton": ...}}, trong đó ton là
    số lượng tồn (theo đơn vị chính) của sản phẩm trong kho đó; chưa có phát sinh thì là 0.
    Khi có truyền kho_id (người dùng đã chọn kho xuất), mỗi sản phẩm còn có "trong_kho": sản phẩm có thuộc kho đó
    hay không (để form báo đỏ, không cho lưu); không truyền kho_id thì "trong_kho" là None (không kiểm tra)."""
    # Giá vốn lấy từ kho (kho_id để trống là kho mặc định): bình quân khi còn tồn, hết tồn thì giá nhập gần nhất
    da_chon_kho = kho_id is not None
    if kho_id is None:
        kho_id = ket_noi.execute("SELECT id FROM kho WHERE la_mac_dinh = 1").fetchone()["id"]
    gia_von = tinh_gia_von_kho(ket_noi, kho_id)
    goi_y = goi_y_nhap_gan_nhat(ket_noi, kho_id)
    ton = tinh_ton_kho(ket_noi, kho_id)
    trong_kho = cac_id_trong_kho(ket_noi, kho_id)    # None là mọi sản phẩm
    return {
        san_pham_id: {
            "gia_von": gia_von.get(san_pham_id), "goi_y": goi_y.get(san_pham_id), "ton": ton.get(san_pham_id, 0),
            "trong_kho": (trong_kho is None or san_pham_id in trong_kho) if da_chon_kho else None,
        }
        for san_pham_id in cac_san_pham_id
    }
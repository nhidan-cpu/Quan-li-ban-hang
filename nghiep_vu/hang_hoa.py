# dataclass: giúp tạo class chứa dữ liệu gọn hơn (tự viết sẵn phần khởi tạo)
# field: dùng khi một trường cần giá trị mặc định là list riêng cho từng object
from dataclasses import dataclass, field

# Hàm mở kết nối cơ sở dữ liệu (viết ở file co_so_du_lieu.py)
from nghiep_vu.co_so_du_lieu import mo_ket_noi


def ma_da_ton_tai(ket_noi, ma, bo_qua_san_pham_id=None):
    """Kiểm tra mã đã được dùng làm barcode hoặc làm mã đơn vị chưa.
    bo_qua_san_pham_id: khi sửa một sản phẩm, các mã của chính nó không tính là trùng."""
    # Tìm trong bảng barcode, chỉ tính các mã thuộc sản phẩm khác
    trung_barcode = ket_noi.execute(
        "SELECT 1 FROM ma_san_pham WHERE ma = ? AND san_pham_id IS NOT ?",
        (ma, bo_qua_san_pham_id),
    ).fetchone()
    # Tìm trong bảng đơn vị chuyển đổi (mã thùng, mã lốc...), cũng chỉ tính sản phẩm khác
    trung_don_vi = ket_noi.execute(
        "SELECT 1 FROM don_vi_chuyen_doi WHERE ma_don_vi = ? AND san_pham_id IS NOT ?",
        (ma, bo_qua_san_pham_id),
    ).fetchone()
    # Trùng nếu tìm thấy ở một trong hai bảng
    return trung_barcode is not None or trung_don_vi is not None


def tao_ma_sp_moi(ket_noi):
    """Lấy số tiếp theo từ bộ đếm và tạo mã dạng SP0001. Bộ đếm chỉ tăng, không lùi."""
    while True:
        # Tăng bộ đếm lên 1 rồi đọc số mới
        ket_noi.execute("UPDATE bo_dem SET gia_tri = gia_tri + 1 WHERE ten = 'ma_sp'")
        dong = ket_noi.execute("SELECT gia_tri FROM bo_dem WHERE ten = 'ma_sp'").fetchone()
        # Ghép thành mã đủ 4 chữ số, ví dụ 1 thành SP0001
        ma = f"SP{dong['gia_tri']:04d}"
        # Nếu mã này chưa ai dùng thì lấy luôn; đã dùng (ai đó tự gõ) thì thử số kế tiếp
        if not ma_da_ton_tai(ket_noi, ma):
            return ma


@dataclass
class DonViChuyenDoi:
    """Một dòng đơn vị chuyển đổi của sản phẩm, ví dụ: mã 893099, thùng, hệ số 12."""
    ma_don_vi: str
    ten_don_vi: str
    he_so_quy_doi: float

    def kiem_tra(self):
        """Làm sạch và kiểm tra. Sai thì báo lỗi."""
        # Cắt khoảng trắng thừa hai đầu
        self.ma_don_vi = self.ma_don_vi.strip()
        self.ten_don_vi = self.ten_don_vi.strip()
        # Quy tắc: bắt buộc có mã đơn vị và tên đơn vị
        if not self.ma_don_vi or not self.ten_don_vi:
            raise ValueError("Đơn vị chuyển đổi phải có mã đơn vị và tên đơn vị.")
        # Đổi hệ số sang số; nhập chữ hoặc để trống thì báo lỗi
        try:
            self.he_so_quy_doi = float(self.he_so_quy_doi)
        except (TypeError, ValueError):
            raise ValueError(f"Hệ số quy đổi của {self.ten_don_vi} phải là số.")
        # Quy tắc: hệ số quy đổi phải lớn hơn 0
        if self.he_so_quy_doi <= 0:
            raise ValueError(f"Hệ số quy đổi của {self.ten_don_vi} phải lớn hơn 0.")


@dataclass
class SanPham:
    """Một sản phẩm. Hai trường đầu bắt buộc, các trường sau có giá trị mặc định."""
    ten_san_pham: str
    don_vi_tinh_chinh: str
    # Danh sách barcode của đơn vị chính (mỗi sản phẩm có list riêng)
    ma_san_pham: list = field(default_factory=list)
    # Danh sách các object DonViChuyenDoi
    don_vi_chuyen_doi: list = field(default_factory=list)
    # Đang bán (tick) hoặc ngừng bán (bỏ tick). Không xóa sản phẩm, chỉ bỏ tick
    dang_ban: bool = True
    # Nhãn hàng và phân loại dùng để gộp số lượng khi tính chiết khấu theo định mức
    nhan_hang: str = ""
    phan_loai: str = ""
    # Tồn tối thiểu; dưới mức này thì cần nhập thêm hàng
    dinh_muc_ton: float = 0
    thue_suat: str = ""
    # id nội bộ trong cơ sở dữ liệu; là None khi sản phẩm chưa được lưu
    id: int = None

    def kiem_tra(self):
        """Làm sạch và kiểm tra. Sai thì báo lỗi."""
        # Quy tắc: bắt buộc có tên sản phẩm
        self.ten_san_pham = self.ten_san_pham.strip()
        if not self.ten_san_pham:
            raise ValueError("Chưa nhập tên sản phẩm.")

        # Quy tắc: bắt buộc có đơn vị tính chính
        self.don_vi_tinh_chinh = self.don_vi_tinh_chinh.strip()
        if not self.don_vi_tinh_chinh:
            raise ValueError("Chưa nhập đơn vị tính chính.")

        # Đảm bảo ô tick đang bán là đúng/sai
        self.dang_ban = bool(self.dang_ban)

        # Quy tắc: định mức tồn phải là số, không âm (để trống thì tính là 0)
        try:
            self.dinh_muc_ton = float(self.dinh_muc_ton or 0)
        except ValueError:
            raise ValueError("Định mức tồn phải là số.")
        if self.dinh_muc_ton < 0:
            raise ValueError("Định mức tồn không được âm.")

        # Cắt khoảng trắng thừa ở các trường chữ còn lại
        self.nhan_hang = self.nhan_hang.strip()
        self.phan_loai = self.phan_loai.strip()
        self.thue_suat = self.thue_suat.strip()

        # Danh sách barcode: bỏ khoảng trắng, bỏ mã trống, bỏ mã lặp
        danh_sach_sach = []
        for ma in self.ma_san_pham:
            ma = ma.strip()
            if ma and ma not in danh_sach_sach:
                danh_sach_sach.append(ma)
        self.ma_san_pham = danh_sach_sach

        # Mỗi đơn vị chuyển đổi tự kiểm tra chính nó
        for don_vi in self.don_vi_chuyen_doi:
            don_vi.kiem_tra()

        # Quy tắc: một mã không được xuất hiện 2 lần trong cùng sản phẩm
        # (kể cả giữa barcode và mã đơn vị)
        tat_ca_ma = self.ma_san_pham + [dv.ma_don_vi for dv in self.don_vi_chuyen_doi]
        for ma in tat_ca_ma:
            if tat_ca_ma.count(ma) > 1:
                raise ValueError(f"Mã {ma} bị nhập lặp trong cùng sản phẩm.")


# ---------------------------------------------------------------------------
# 3 hàm nhỏ dùng chung cho cả "lưu mới" và "lưu sửa"
# ---------------------------------------------------------------------------

def kiem_tra_ma_khong_trung(ket_noi, san_pham):
    """Báo lỗi nếu một mã của sản phẩm đã được dùng cho sản phẩm khác.
    Sản phẩm mới (id là None) thì so với tất cả; sản phẩm đang sửa thì bỏ qua mã của chính nó."""
    tat_ca_ma = san_pham.ma_san_pham + [dv.ma_don_vi for dv in san_pham.don_vi_chuyen_doi]
    for ma in tat_ca_ma:
        if ma_da_ton_tai(ket_noi, ma, bo_qua_san_pham_id=san_pham.id):
            raise ValueError(f"Mã {ma} đã được dùng cho sản phẩm khác.")


def tu_tao_ma_neu_trong(ket_noi, san_pham):
    """Danh sách barcode trống thì tự tạo mã SPxxxx; có rồi thì giữ nguyên."""
    if not san_pham.ma_san_pham:
        san_pham.ma_san_pham.append(tao_ma_sp_moi(ket_noi))


def ghi_ma_va_don_vi(ket_noi, san_pham):
    """Ghi barcode và đơn vị chuyển đổi của sản phẩm (sản phẩm phải đã có id)."""
    # Ghi từng barcode, gắn với id của sản phẩm
    for ma in san_pham.ma_san_pham:
        ket_noi.execute(
            "INSERT INTO ma_san_pham (ma, san_pham_id) VALUES (?, ?)", (ma, san_pham.id)
        )
    # Ghi từng đơn vị chuyển đổi, gắn với id của sản phẩm
    for dv in san_pham.don_vi_chuyen_doi:
        ket_noi.execute(
            """INSERT INTO don_vi_chuyen_doi (ma_don_vi, san_pham_id, ten_don_vi, he_so_quy_doi)
               VALUES (?, ?, ?, ?)""",
            (dv.ma_don_vi, san_pham.id, dv.ten_don_vi, dv.he_so_quy_doi),
        )


def luu_san_pham_moi(san_pham):
    """Lưu một sản phẩm mới vào cơ sở dữ liệu. Trả về id nội bộ của sản phẩm."""
    # Kiểm tra và làm sạch dữ liệu (sai thì báo lỗi và dừng ngay tại đây)
    san_pham.kiem_tra()

    ket_noi = mo_ket_noi()
    try:
        # Kiểm tra mã trùng, rồi tự tạo mã SPxxxx nếu danh sách trống (chỉ làm lúc lưu)
        kiem_tra_ma_khong_trung(ket_noi, san_pham)
        tu_tao_ma_neu_trong(ket_noi, san_pham)

        # Ghi dòng chính vào bảng san_pham, rồi lấy id nội bộ vừa được tạo
        con_tro = ket_noi.execute(
            """INSERT INTO san_pham
               (ten_san_pham, don_vi_tinh_chinh, dang_ban, nhan_hang, phan_loai, dinh_muc_ton, thue_suat)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (san_pham.ten_san_pham, san_pham.don_vi_tinh_chinh, int(san_pham.dang_ban),
             san_pham.nhan_hang, san_pham.phan_loai, san_pham.dinh_muc_ton, san_pham.thue_suat),
        )
        # Ghi nhớ id vào object để nơi gọi hàm dùng được ngay
        san_pham.id = con_tro.lastrowid

        # Ghi barcode và đơn vị chuyển đổi
        ghi_ma_va_don_vi(ket_noi, san_pham)

        # Mọi bước thành công thì mới lưu thật vào file
        ket_noi.commit()
        return san_pham.id
    except Exception:
        # Có lỗi thì hủy hết, và xóa id vừa gán vì sản phẩm chưa được lưu thật
        ket_noi.rollback()
        san_pham.id = None
        raise
    finally:
        # Dù thành công hay lỗi đều đóng kết nối
        ket_noi.close()


def doc_san_pham(ket_noi, san_pham_id):
    """Đọc một sản phẩm từ cơ sở dữ liệu theo id nội bộ. Không có thì trả về None."""
    # Đọc dòng chính của sản phẩm
    dong = ket_noi.execute(
        "SELECT * FROM san_pham WHERE id = ?", (san_pham_id,)
    ).fetchone()
    if dong is None:
        return None

    # Đọc danh sách barcode, giữ đúng thứ tự đã lưu
    cac_ma = ket_noi.execute(
        "SELECT ma FROM ma_san_pham WHERE san_pham_id = ? ORDER BY rowid", (san_pham_id,)
    ).fetchall()

    # Đọc các đơn vị chuyển đổi, giữ đúng thứ tự đã lưu
    cac_don_vi = ket_noi.execute(
        """SELECT ma_don_vi, ten_don_vi, he_so_quy_doi FROM don_vi_chuyen_doi
           WHERE san_pham_id = ? ORDER BY rowid""",
        (san_pham_id,),
    ).fetchall()

    # Ghép tất cả lại thành một object SanPham
    return SanPham(
        id=dong["id"],
        ten_san_pham=dong["ten_san_pham"],
        don_vi_tinh_chinh=dong["don_vi_tinh_chinh"],
        ma_san_pham=[r["ma"] for r in cac_ma],
        don_vi_chuyen_doi=[
            DonViChuyenDoi(r["ma_don_vi"], r["ten_don_vi"], r["he_so_quy_doi"])
            for r in cac_don_vi
        ],
        dang_ban=bool(dong["dang_ban"]),
        nhan_hang=dong["nhan_hang"],
        phan_loai=dong["phan_loai"],
        dinh_muc_ton=dong["dinh_muc_ton"],
        thue_suat=dong["thue_suat"],
    )


@dataclass
class KetQuaQuet:
    """Kết quả khi quét một mã: sản phẩm nào, đơn vị nào, bằng bao nhiêu đơn vị chính."""
    san_pham: SanPham
    ten_don_vi: str
    he_so_quy_doi: float


def tim_theo_ma(ket_noi, ma):
    """Tìm sản phẩm theo một mã được quét hoặc gõ. Không thấy thì trả về None."""
    ma = ma.strip()

    # Trường hợp 1: là barcode của đơn vị chính, nên 1 lần quét = 1 đơn vị chính
    dong = ket_noi.execute(
        "SELECT san_pham_id FROM ma_san_pham WHERE ma = ?", (ma,)
    ).fetchone()
    if dong is not None:
        san_pham = doc_san_pham(ket_noi, dong["san_pham_id"])
        return KetQuaQuet(san_pham, san_pham.don_vi_tinh_chinh, 1)

    # Trường hợp 2: là mã của một đơn vị chuyển đổi (thùng, lốc...),
    # nên 1 lần quét = đúng đơn vị đó, kèm hệ số quy đổi
    dong = ket_noi.execute(
        """SELECT san_pham_id, ten_don_vi, he_so_quy_doi FROM don_vi_chuyen_doi
           WHERE ma_don_vi = ?""",
        (ma,),
    ).fetchone()
    if dong is not None:
        san_pham = doc_san_pham(ket_noi, dong["san_pham_id"])
        return KetQuaQuet(san_pham, dong["ten_don_vi"], dong["he_so_quy_doi"])

    # Không khớp mã nào
    return None


def luu_sua_san_pham(san_pham):
    """Lưu thay đổi của một sản phẩm đã có trong cơ sở dữ liệu (object phải có id)."""
    # Sản phẩm chưa từng được lưu thì chưa có id, không thể sửa
    if san_pham.id is None:
        raise ValueError("Sản phẩm chưa được lưu nên không thể sửa.")

    # Kiểm tra và làm sạch dữ liệu (sai thì báo lỗi và dừng ngay tại đây)
    san_pham.kiem_tra()

    ket_noi = mo_ket_noi()
    try:
        # Sản phẩm cần sửa phải còn tồn tại
        con_ton_tai = ket_noi.execute(
            "SELECT 1 FROM san_pham WHERE id = ?", (san_pham.id,)
        ).fetchone()
        if con_ton_tai is None:
            raise ValueError("Không tìm thấy sản phẩm cần sửa.")

        # Kiểm tra mã trùng với sản phẩm KHÁC, rồi tự tạo mã SPxxxx nếu danh sách trống
        kiem_tra_ma_khong_trung(ket_noi, san_pham)
        tu_tao_ma_neu_trong(ket_noi, san_pham)

        # Cập nhật dòng chính của sản phẩm
        ket_noi.execute(
            """UPDATE san_pham SET ten_san_pham = ?, don_vi_tinh_chinh = ?, dang_ban = ?,
               nhan_hang = ?, phan_loai = ?, dinh_muc_ton = ?, thue_suat = ? WHERE id = ?""",
            (san_pham.ten_san_pham, san_pham.don_vi_tinh_chinh, int(san_pham.dang_ban),
             san_pham.nhan_hang, san_pham.phan_loai, san_pham.dinh_muc_ton,
             san_pham.thue_suat, san_pham.id),
        )

        # Xóa barcode và đơn vị cũ, rồi ghi lại đúng theo danh sách mới
        ket_noi.execute("DELETE FROM ma_san_pham WHERE san_pham_id = ?", (san_pham.id,))
        ket_noi.execute("DELETE FROM don_vi_chuyen_doi WHERE san_pham_id = ?", (san_pham.id,))
        ghi_ma_va_don_vi(ket_noi, san_pham)

        # Mọi bước thành công thì mới lưu thật vào file
        ket_noi.commit()
    except Exception:
        # Có lỗi ở bất kỳ bước nào thì hủy hết, sản phẩm giữ nguyên như cũ
        ket_noi.rollback()
        raise
    finally:
        # Dù thành công hay lỗi đều đóng kết nối
        ket_noi.close()


def tim_kiem_san_pham(ket_noi, tu_khoa="", chi_dang_ban=False):
    """Tìm sản phẩm theo tên, nhãn hàng, phân loại hoặc mã. Từ khóa trống thì lấy tất cả.
    chi_dang_ban=True: bỏ qua sản phẩm ngừng bán. Kết quả xếp theo tên."""
    # Đổi từ khóa sang chữ thường để tìm không phân biệt hoa thường
    tu_khoa = tu_khoa.strip().lower()

        # Tìm các sản phẩm có barcode hoặc mã đơn vị CHỨA từ khóa (gõ một phần của mã cũng ra).
    # instr(...) > 0 nghĩa là tìm thấy từ khóa bên trong mã
    id_theo_ma = set()
    if tu_khoa:
        cac_dong_ma = ket_noi.execute(
            """SELECT san_pham_id FROM ma_san_pham WHERE instr(lower(ma), ?) > 0
               UNION
               SELECT san_pham_id FROM don_vi_chuyen_doi WHERE instr(lower(ma_don_vi), ?) > 0""",
            (tu_khoa, tu_khoa),
        ).fetchall()
        id_theo_ma = {r["san_pham_id"] for r in cac_dong_ma}

    # Đọc các cột chữ của mọi sản phẩm rồi lọc bằng Python
    cac_dong = ket_noi.execute(
        "SELECT id, ten_san_pham, nhan_hang, phan_loai, dang_ban FROM san_pham"
    ).fetchall()

    danh_sach = []
    for dong in cac_dong:
        # Cần chỉ lấy hàng đang bán thì bỏ qua hàng ngừng bán
        if chi_dang_ban and not dong["dang_ban"]:
            continue
        # Gộp tên, nhãn hàng, phân loại thành một chuỗi để tìm từ khóa trong đó
        van_ban = f"{dong['ten_san_pham']} {dong['nhan_hang']} {dong['phan_loai']}".lower()
        # Từ khóa trống thì luôn khớp; còn lại khớp chữ hoặc khớp một phần mã
        if tu_khoa in van_ban or dong["id"] in id_theo_ma:
            danh_sach.append(doc_san_pham(ket_noi, dong["id"]))

    # Xếp theo tên sản phẩm (không phân biệt hoa thường)
    danh_sach.sort(key=lambda sp: sp.ten_san_pham.lower())
    return danh_sach
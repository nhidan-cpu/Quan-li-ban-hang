# dataclass: giúp tạo class chứa dữ liệu gọn hơn (tự viết sẵn phần khởi tạo)
# field: dùng khi một trường cần giá trị mặc định là list riêng cho từng object
from dataclasses import dataclass, field

# Hàm mở kết nối cơ sở dữ liệu (viết ở file co_so_du_lieu.py)
from nghiep_vu.co_so_du_lieu import mo_ket_noi, chuan_hoa_thue_suat, THUE_SUAT_HOP_LE

# Tính chất của sản phẩm: mã lưu trong cơ sở dữ liệu và tên hiển thị
TINH_CHAT = {"hang_hoa": "Hàng hóa", "dich_vu": "Dịch vụ", "combo": "Combo"}

# Đơn vị khối lượng nhập được và số kg tương ứng với 1 đơn vị
DON_VI_KHOI_LUONG = {"mg": 0.000001, "g": 0.001, "lạng": 0.1, "kg": 1, "yến": 10, "tạ": 100, "tấn": 1000}

# Các bảng chứa chứng từ phát sinh có nối với sản phẩm. Sản phẩm nằm trong một trong các bảng này
# thì không xóa được. Sau này có thêm chứng từ (kiểm kho, trả hàng...) thì thêm tên bảng vào đây.
BANG_PHAT_SINH = ["chi_tiet_phieu_nhap", "chi_tiet_phieu_ban"]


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
        # Cắt khoảng trắng thừa hai đầu (mã để trống là được)
        self.ma_don_vi = (self.ma_don_vi or "").strip()
        self.ten_don_vi = (self.ten_don_vi or "").strip()
        # Quy tắc: bắt buộc có tên đơn vị (mã đơn vị không bắt buộc)
        if not self.ten_don_vi:
            raise ValueError("Đơn vị chuyển đổi phải có tên đơn vị.")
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
    # Thuế suất: một trong THUE_SUAT_HOP_LE (5%, 8%, 10%, KCT, KKKNT, Khác) hoặc trống là chưa chọn
    thue_suat: str = ""
    # Tính chất: "hang_hoa", "dich_vu" hoặc "combo"
    tinh_chat: str = "hang_hoa"
    # Khối lượng của MỘT đơn vị chính: nhập giá trị + đơn vị (mg, g, lạng, kg, yến, tạ, tấn).
    # khoi_luong_kg là số đã quy đổi sang kg, tự tính khi lưu (giá trị truyền vào bị bỏ qua).
    # Để trống giá trị nghĩa là chưa khai báo khối lượng.
    khoi_luong_gia_tri: float = None
    khoi_luong_don_vi: str = ""
    khoi_luong_kg: float = None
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

        # Thuế suất phải là một mức trong danh sách (trống là chưa chọn)
        thue = chuan_hoa_thue_suat(self.thue_suat)
        if thue is None:
            raise ValueError("Thuế suất phải chọn một trong: " + ", ".join(THUE_SUAT_HOP_LE) + ".")
        self.thue_suat = thue

        # Tính chất phải là một trong ba loại
        self.tinh_chat = (self.tinh_chat or "hang_hoa").strip()
        if self.tinh_chat not in TINH_CHAT:
            raise ValueError("Tính chất phải là Hàng hóa, Dịch vụ hoặc Combo.")

        # Khối lượng: để trống giá trị thì bỏ qua; có giá trị thì phải là số dương và có đơn vị hợp lệ
        self.khoi_luong_don_vi = (self.khoi_luong_don_vi or "").strip().lower()
        if self.khoi_luong_gia_tri is None or str(self.khoi_luong_gia_tri).strip() == "":
            self.khoi_luong_gia_tri = None
            self.khoi_luong_don_vi = ""
            self.khoi_luong_kg = None
        else:
            try:
                self.khoi_luong_gia_tri = float(self.khoi_luong_gia_tri)
            except (TypeError, ValueError):
                raise ValueError("Khối lượng phải là số.")
            if self.khoi_luong_gia_tri <= 0:
                raise ValueError("Khối lượng phải lớn hơn 0.")
            if self.khoi_luong_don_vi not in DON_VI_KHOI_LUONG:
                raise ValueError("Chưa chọn đơn vị khối lượng (" + ", ".join(DON_VI_KHOI_LUONG) + ").")
            # Quy đổi sang kg (làm tròn 9 chữ số để không dính sai số số học, ví dụ 0.1 + 0.2)
            self.khoi_luong_kg = round(self.khoi_luong_gia_tri * DON_VI_KHOI_LUONG[self.khoi_luong_don_vi], 9)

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
        # (kể cả giữa barcode và mã đơn vị). Mã đơn vị để trống thì không tính.
        tat_ca_ma = self.ma_san_pham + [dv.ma_don_vi for dv in self.don_vi_chuyen_doi if dv.ma_don_vi]
        for ma in tat_ca_ma:
            if tat_ca_ma.count(ma) > 1:
                raise ValueError(f"Mã {ma} bị nhập lặp trong cùng sản phẩm.")


        # Quy tắc: tên đơn vị không trùng nhau trong cùng sản phẩm (kể cả đơn vị chính), vì khi mã đơn vị
        # để trống thì tên là thứ duy nhất phân biệt các đơn vị (bảng giá, phiếu cũng gọi đơn vị bằng tên)
        cac_ten = [self.don_vi_tinh_chinh.lower()]
        for dv in self.don_vi_chuyen_doi:
            if dv.ten_don_vi.lower() in cac_ten:
                raise ValueError(f"Tên đơn vị {dv.ten_don_vi} bị nhập lặp trong cùng sản phẩm.")
            cac_ten.append(dv.ten_don_vi.lower())


# ---------------------------------------------------------------------------
# 3 hàm nhỏ dùng chung cho cả "lưu mới" và "lưu sửa"
# ---------------------------------------------------------------------------

def kiem_tra_ma_khong_trung(ket_noi, san_pham):
    """Báo lỗi nếu một mã của sản phẩm đã được dùng cho sản phẩm khác.
    Sản phẩm mới (id là None) thì so với tất cả; sản phẩm đang sửa thì bỏ qua mã của chính nó."""
    tat_ca_ma = san_pham.ma_san_pham + [dv.ma_don_vi for dv in san_pham.don_vi_chuyen_doi if dv.ma_don_vi]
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
            (dv.ma_don_vi or None, san_pham.id, dv.ten_don_vi, dv.he_so_quy_doi),   # mã trống lưu NULL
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
               (ten_san_pham, don_vi_tinh_chinh, dang_ban, nhan_hang, phan_loai, dinh_muc_ton, thue_suat,
                tinh_chat, khoi_luong_gia_tri, khoi_luong_don_vi, khoi_luong_kg)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (san_pham.ten_san_pham, san_pham.don_vi_tinh_chinh, int(san_pham.dang_ban),
             san_pham.nhan_hang, san_pham.phan_loai, san_pham.dinh_muc_ton, san_pham.thue_suat,
             san_pham.tinh_chat, san_pham.khoi_luong_gia_tri, san_pham.khoi_luong_don_vi, san_pham.khoi_luong_kg),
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
            DonViChuyenDoi(r["ma_don_vi"] or "", r["ten_don_vi"], r["he_so_quy_doi"])
            for r in cac_don_vi
        ],
        dang_ban=bool(dong["dang_ban"]),
        nhan_hang=dong["nhan_hang"],
        phan_loai=dong["phan_loai"],
        dinh_muc_ton=dong["dinh_muc_ton"],
        thue_suat=dong["thue_suat"],
        tinh_chat=dong["tinh_chat"],
        khoi_luong_gia_tri=dong["khoi_luong_gia_tri"],
        khoi_luong_don_vi=dong["khoi_luong_don_vi"],
        khoi_luong_kg=dong["khoi_luong_kg"],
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
               nhan_hang = ?, phan_loai = ?, dinh_muc_ton = ?, thue_suat = ?, tinh_chat = ?,
               khoi_luong_gia_tri = ?, khoi_luong_don_vi = ?, khoi_luong_kg = ? WHERE id = ?""",
            (san_pham.ten_san_pham, san_pham.don_vi_tinh_chinh, int(san_pham.dang_ban),
             san_pham.nhan_hang, san_pham.phan_loai, san_pham.dinh_muc_ton,
             san_pham.thue_suat, san_pham.tinh_chat, san_pham.khoi_luong_gia_tri,
             san_pham.khoi_luong_don_vi, san_pham.khoi_luong_kg, san_pham.id),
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

def xoa_san_pham(san_pham_id):
    """Xóa cứng một sản phẩm (xóa hẳn khỏi cơ sở dữ liệu, không khôi phục được).
    Sản phẩm đã phát sinh chứng từ (nhập, bán...) thì không cho xóa; muốn ngừng bán thì bỏ tick "đang bán".
    Khi xóa được thì xóa luôn barcode, đơn vị chuyển đổi, dòng giá trong các bảng giá và chỗ nằm trong bảng định mức."""
    ket_noi = mo_ket_noi()
    try:
        # Sản phẩm cần xóa phải còn tồn tại
        if ket_noi.execute("SELECT 1 FROM san_pham WHERE id = ?", (san_pham_id,)).fetchone() is None:
            raise ValueError("Không tìm thấy sản phẩm cần xóa.")

        # Đã có chứng từ nào dùng sản phẩm này (kể cả phiếu đã hủy) thì không xóa
        co_bang = {r["name"] for r in ket_noi.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        for bang in BANG_PHAT_SINH:
            if bang in co_bang and ket_noi.execute(
                f"SELECT 1 FROM {bang} WHERE san_pham_id = ? LIMIT 1", (san_pham_id,)
            ).fetchone() is not None:
                raise ValueError("Không thể xóa dữ liệu đã phát sinh.")

        # Xóa các dòng phụ thuộc trước, rồi xóa sản phẩm (thiếu một bước thì hủy hết)
        for bang in ("ma_san_pham", "don_vi_chuyen_doi", "bang_gia_dong", "bang_dinh_muc_san_pham", "kho_san_pham"):
            ket_noi.execute(f"DELETE FROM {bang} WHERE san_pham_id = ?", (san_pham_id,))
        ket_noi.execute("DELETE FROM hinh_san_pham WHERE san_pham_id = ?", (san_pham_id,))
        ket_noi.execute("DELETE FROM san_pham WHERE id = ?", (san_pham_id,))
        ket_noi.commit()
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()

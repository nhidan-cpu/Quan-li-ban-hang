"""Phiếu bán: đầu phiếu (mã phiếu, ngày giờ, loại hình, trạng thái, khách hàng, ghi chú), dòng hàng và
khối định mức. Dòng hàng hiện chỉ có cho phiếu bán cho người tiêu dùng (giá lấy từ bảng giá bán lẻ).
Tồn kho, giá vốn hàng bán và công nợ sẽ thêm ở các phần sau."""
import json
import math
from dataclasses import dataclass
from datetime import datetime

# Hàm mở kết nối cơ sở dữ liệu (viết ở file co_so_du_lieu.py)
from nghiep_vu.co_so_du_lieu import mo_ket_noi
# Giá vốn bình quân và gợi ý nhập gần nhất (viết ở file gia_von.py)
from nghiep_vu.gia_von import tinh_gia_von, tinh_gia_von_kho, goi_y_nhap_gan_nhat
# Công thức tính giá (cộng, trừ, nhân theo % hoặc giá trị) và cách chọn mức định mức theo số lượng
from nghiep_vu.bang_gia import tinh_mot_gia
from nghiep_vu.dinh_muc_gia import chon_cong_thuc
# Kiểm tra kho được chọn (tồn tại, đang hoạt động; để trống là kho mặc định) dùng chung với phiếu nhập
from nghiep_vu.phieu_nhap import kiem_tra_kho_nhan_hang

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
    # Đơn giá: có số là GIÁ GÕ TAY (giá cuối của dòng, dòng này ra khỏi khối định mức).
    # Để trống (None) là giá bảng giá: dòng đã lưu giữ giá bảng giá cũ, dòng mới lấy giá bảng giá hiện tại.
    don_gia: float = None
    # True là lấy lại giá bảng giá hiện tại cho dòng này (xóa trắng ô giá, nút Cập nhật)
    lam_moi_gia: bool = False
    # Kho xuất hàng của dòng: CHỈ dùng cho phiếu bán sỉ (để trống là kho mặc định).
    # Phiếu bán cho người tiêu dùng chọn kho chung cho cả phiếu (PhieuBan.kho_id), dòng không được tự chọn kho.
    kho_id: int = None


@dataclass
class PhieuBan:
    """Phiếu bán. khach_hang_id để trống (None) nghĩa là không ghi khách hàng."""
    # id nội bộ của khách hàng (đối tác có tick khách hàng); None là không chọn khách
    khach_hang_id: int = None
    # Ghi chú của cả phiếu, có thể để trống (ví dụ: giao buổi sáng)
    ghi_chu: str = ""
    # Loại hình chọn lúc tạo phiếu ("nguoi_tieu_dung" hoặc "ban_si"), không đổi được sau đó
    loai_hinh: str = "nguoi_tieu_dung"
    # Kho chung cho cả phiếu: CHỈ dùng cho phiếu bán cho người tiêu dùng (để trống là kho mặc định;
    # khi sửa để trống là giữ kho cũ). Phiếu bán sỉ chọn kho theo từng dòng nên không được điền ở đây.
    kho_id: int = None
    # Các trường dưới đây do chương trình tự điền khi lưu
    id: int = None
    ma_phieu: str = ""
    ngay_gio: str = ""
    trang_thai: str = "dat_hang"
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
        # Quy tắc: loại hình phải là bán cho người tiêu dùng hoặc bán sỉ
        if self.loai_hinh not in TEN_LOAI_HINH:
            raise ValueError("Loại hình phải là bán cho người tiêu dùng hoặc bán sỉ.")


def chot_kho_phieu(ket_noi, loai_hinh, kho_id, kho_cu=None, dang_sua=False):
    """Kho chung của phiếu để lưu vào phieu_ban.kho_id.
    Phiếu bán cho người tiêu dùng: để trống là kho mặc định (khi sửa: giữ kho cũ kho_cu); có chọn thì kho phải
    tồn tại và đang hoạt động (khi sửa mà giữ nguyên kho cũ thì không kiểm tra lại, kho ngừng hoạt động
    sau này không làm phiếu cũ hết sửa được).
    Phiếu bán sỉ: không có kho chung (None); điền kho ở đây thì báo lỗi vì phiếu sỉ chọn kho theo từng dòng."""
    if loai_hinh == "ban_si":
        if kho_id is not None:
            raise ValueError("Phiếu bán sỉ chọn kho theo từng dòng hàng, không chọn kho chung cho cả phiếu.")
        return None
    if dang_sua and kho_id is None:
        return kho_cu
    if dang_sua and kho_id == kho_cu:
        return kho_cu
    return kiem_tra_kho_nhan_hang(ket_noi, kho_id)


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

def chuan_bi_cac_dong(ket_noi, phieu_id, cac_dong, cac_khoi_khong_ap_dung=None, lam_moi_dinh_muc=False):
    """Kiểm tra các dòng hàng gửi lên rồi tính sẵn khối định mức, đơn giá, thành tiền và ảnh chụp của từng dòng.
    Chưa ghi gì. Trả về (các dòng đã tính, các khối). Quy tắc:
    - Dòng đã lưu (cùng sản phẩm, cùng đơn vị) giữ ảnh chụp cũ: giá bảng giá cũ, bảng định mức đã thuộc về.
      Dòng mới, dòng đổi đơn vị hoặc dòng lam_moi_gia lấy dữ liệu hiện tại.
    - Khối: các dòng đơn vị chính, không gõ tay giá, cùng một bảng định mức, cộng số lượng; đạt mức nào thì
      lấy mức cao nhất không vượt quá số lượng gộp. Khối đã lưu tiếp tục dùng các mức đã lưu (trừ khi
      lam_moi_dinh_muc). Chưa đạt mức nào thì không có khối, giá nguyên.
    - Dòng gõ tay giá và dòng đơn vị quy đổi không vào khối."""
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
        giu_anh_chup = giu_nguyen and not dong.lam_moi_gia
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
            gia_bang_gia = lay_gia_dang_ban(ket_noi, sp["id"], ten_sp, la_chinh, ten_don_vi)
        gia_sua_tay = don_gia_gui is not None
        if not gia_sua_tay and gia_bang_gia is None:
            raise ValueError(f'Sản phẩm "{ten_sp}" chưa có giá bán lẻ, hãy nhập đơn giá.')

        # Bảng định mức mà dòng thuộc về: chỉ dòng đơn vị chính và không gõ tay giá.
        # Dòng đã lưu giữ bảng cũ; dòng mới, làm mới giá hoặc làm mới định mức lấy bảng hiện tại.
        bang_id = None
        if la_chinh and not gia_sua_tay:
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
        d["thanh_tien"] = lam_tron_len(d["don_gia"] * d["so_luong"], 0)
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


def xem_truoc_dong_hang(ket_noi, phieu_id, cac_dong, cac_khoi_khong_ap_dung=None, lam_moi_dinh_muc=False):
    """TÍNH THỬ các dòng hàng (giá, khối định mức, tổng) đúng như khi lưu nhưng KHÔNG ghi gì.
    phieu_id là phiếu đang sửa (để giữ ảnh chụp cũ), None nếu là phiếu mới."""
    cac_dong_tinh, cac_khoi = chuan_bi_cac_dong(ket_noi, phieu_id, cac_dong, cac_khoi_khong_ap_dung, lam_moi_dinh_muc)
    cac_dong_ket_qua = [dinh_dang_dong(thu_tu, d) for thu_tu, d in enumerate(cac_dong_tinh, start=1)]
    return {
        "cac_dong": cac_dong_ket_qua,
        "cac_khoi": [khoi_thanh_dict(k, cac_dong_ket_qua) for k in cac_khoi],
        "tong_thanh_toan": int(round(sum(d["thanh_tien"] for d in cac_dong_tinh))),
    }


def chot_kho_cac_dong(ket_noi, phieu_id, loai_hinh, cac_dong, kho_phieu_id):
    """Kho của từng dòng hàng (theo đúng thứ tự cac_dong), để ghi vào chi_tiet_phieu_ban.kho_id.
    - Phiếu bán cho người tiêu dùng: mọi dòng lấy kho chung của phiếu; dòng tự chọn kho thì báo lỗi.
    - Phiếu bán sỉ: mỗi dòng chọn kho riêng (để trống là kho mặc định); kho phải tồn tại và đang hoạt động
      (dòng đã lưu mà giữ nguyên kho cũ thì không kiểm tra lại)."""
    if loai_hinh != "ban_si":
        for vi_tri, dong in enumerate(cac_dong, start=1):
            if dong.kho_id is not None:
                raise ValueError(
                    f"Dòng {vi_tri}: phiếu bán cho người tiêu dùng chọn một kho chung cho cả phiếu, "
                    f"không chọn kho theo từng dòng."
                )
        return [kho_phieu_id] * len(cac_dong)

    kho_cu_theo_san_pham = {}
    if phieu_id is not None:
        for d in ket_noi.execute("SELECT san_pham_id, kho_id FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ?", (phieu_id,)):
            kho_cu_theo_san_pham[d["san_pham_id"]] = d["kho_id"]
    cac_kho = []
    for dong in cac_dong:
        if dong.kho_id is not None and dong.kho_id == kho_cu_theo_san_pham.get(dong.san_pham_id):
            cac_kho.append(dong.kho_id)
        else:
            cac_kho.append(kiem_tra_kho_nhan_hang(ket_noi, dong.kho_id))
    return cac_kho


def ghi_cac_dong(ket_noi, phieu_id, loai_hinh, cac_dong, cac_khoi_khong_ap_dung=None, lam_moi_dinh_muc=False,
                 kho_phieu_id=None):
    """Thay toàn bộ dòng hàng và khối định mức của phiếu (đã tính và kiểm tra trước khi ghi nên báo lỗi thì chưa ghi gì).
    kho_phieu_id: kho chung của phiếu (chỉ phiếu bán cho người tiêu dùng)."""
    # Nhận cả dict (từ giao diện) lẫn object
    cac_dong = [d if isinstance(d, DongPhieuBan) else DongPhieuBan(**d) for d in cac_dong]
    cac_dong_tinh, cac_khoi = chuan_bi_cac_dong(ket_noi, phieu_id, cac_dong, cac_khoi_khong_ap_dung, lam_moi_dinh_muc)
    cac_kho = chot_kho_cac_dong(ket_noi, phieu_id, loai_hinh, cac_dong, kho_phieu_id)
    ket_noi.execute("DELETE FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ?", (phieu_id,))
    ket_noi.execute("DELETE FROM khoi_dinh_muc_phieu_ban WHERE phieu_ban_id = ?", (phieu_id,))
    for thu_tu, d in enumerate(cac_dong_tinh, start=1):
        ket_noi.execute(
            """INSERT INTO chi_tiet_phieu_ban
               (phieu_ban_id, thu_tu, san_pham_id, ma_san_pham, ten_san_pham, ten_don_vi_chinh, ten_don_vi,
                la_don_vi_chinh, he_so_quy_doi, so_luong, don_gia_bang_gia, don_gia, thanh_tien,
                gia_sua_tay, bang_dinh_muc_id, kho_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (phieu_id, thu_tu, d["san_pham_id"], d["ma_san_pham"], d["ten_san_pham"], d["ten_don_vi_chinh"],
             d["ten_don_vi"], d["la_don_vi_chinh"], d["he_so_quy_doi"], d["so_luong"], d["don_gia_bang_gia"],
             d["don_gia"], d["thanh_tien"], d["gia_sua_tay"], d["bang_dinh_muc_id"], cac_kho[thu_tu - 1]),
        )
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
    SELECT p.id, p.ma_phieu, p.ngay_gio, p.trang_thai, p.loai_hinh, p.khach_hang_id, p.ghi_chu,
           p.kho_id, k.ten_kho,
           d.ma_doi_tac, d.ten_doi_tac,
           (SELECT COUNT(*) FROM chi_tiet_phieu_ban c WHERE c.phieu_ban_id = p.id) AS so_dong,
           (SELECT COALESCE(SUM(c.thanh_tien), 0) FROM chi_tiet_phieu_ban c WHERE c.phieu_ban_id = p.id)
               AS tong_thanh_toan
    FROM phieu_ban p LEFT JOIN doi_tac d ON d.id = p.khach_hang_id LEFT JOIN kho k ON k.id = p.kho_id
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
        # Kho chung của phiếu: chỉ phiếu bán cho người tiêu dùng có (phiếu sỉ chọn kho theo từng dòng nên để trống)
        "kho_id": dong["kho_id"],
        "ten_kho": dong["ten_kho"] or "",
        "so_dong": dong["so_dong"],
        "tong_thanh_toan": int(round(dong["tong_thanh_toan"])),
    }


def doc_phieu_ban(ket_noi, phieu_id):
    """Một phiếu bán (kèm các dòng hàng và các khối định mức) theo id nội bộ; không có thì trả về None."""
    dong = ket_noi.execute(CAU_LENH_DOC_PHIEU + " WHERE p.id = ?", (phieu_id,)).fetchone()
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
        kho_phieu_id = chot_kho_phieu(ket_noi, phieu.loai_hinh, phieu.kho_id)
        ma_phieu = tao_ma_phieu_ban(ket_noi, thoi_diem)
        ngay_gio = thoi_diem.strftime("%Y-%m-%d %H:%M:%S")
        con_tro = ket_noi.execute(
            """INSERT INTO phieu_ban (ma_phieu, ngay_gio, trang_thai, loai_hinh, khach_hang_id, ghi_chu, kho_id)
               VALUES (?, ?, 'dat_hang', ?, ?, ?, ?)""",
            (ma_phieu, ngay_gio, phieu.loai_hinh, phieu.khach_hang_id, phieu.ghi_chu, kho_phieu_id),
        )
        phieu_id = con_tro.lastrowid
        if phieu.cac_dong:
            ghi_cac_dong(
                ket_noi, phieu_id, phieu.loai_hinh, phieu.cac_dong, phieu.cac_khoi_khong_ap_dung, phieu.lam_moi_dinh_muc,
                kho_phieu_id,
            )
        ket_noi.commit()
        phieu.kho_id = kho_phieu_id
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
        # Kho chung của phiếu (chỉ phiếu bán cho người tiêu dùng): không gửi thì giữ kho cũ
        kho_phieu_id = chot_kho_phieu(ket_noi, cu["loai_hinh"], phieu.kho_id, cu["kho_id"], dang_sua=True)
        # Loại hình không đổi: bỏ qua loại hình trong dữ liệu gửi lên, giữ loại hình đã lưu
        ket_noi.execute(
            "UPDATE phieu_ban SET khach_hang_id = ?, ghi_chu = ?, kho_id = ? WHERE id = ?",
            (phieu.khach_hang_id, phieu.ghi_chu, kho_phieu_id, phieu.id),
        )
        # Đổi kho chung mà không gửi lại dòng hàng thì các dòng đã lưu cũng chuyển sang kho mới
        if cu["loai_hinh"] != "ban_si" and phieu.cac_dong is None and kho_phieu_id != cu["kho_id"]:
            ket_noi.execute("UPDATE chi_tiet_phieu_ban SET kho_id = ? WHERE phieu_ban_id = ?", (kho_phieu_id, phieu.id))
        # Có gửi danh sách dòng hàng thì thay toàn bộ dòng hàng; không gửi (None) thì giữ nguyên
        if phieu.cac_dong is not None:
            ghi_cac_dong(
                ket_noi, phieu.id, cu["loai_hinh"], phieu.cac_dong, phieu.cac_khoi_khong_ap_dung, phieu.lam_moi_dinh_muc,
                kho_phieu_id,
            )
        ket_noi.commit()
        phieu.kho_id = kho_phieu_id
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
        if dong["ma_don_vi"]:    # mã đơn vị có thể để trống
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

def doc_gia_von_cac_san_pham(ket_noi, cac_san_pham_id, kho_id=None):
    """Giá vốn bình quân (tính cho 1 đơn vị chính) và gợi ý nhập gần nhất của các sản phẩm đã cho, để trang
    phiếu bán hiện gợi ý khi di chuột và cảnh báo giá bán thấp hơn giá vốn. Sản phẩm chưa nhập hàng hoặc không
    có thì cả hai để trống (None). Trả về {id sản phẩm: {"gia_von": ..., "goi_y": ...}}."""
    # Giá vốn lấy từ kho (kho_id để trống là kho mặc định): bình quân khi còn tồn, hết tồn thì giá nhập gần nhất
    if kho_id is None:
        kho_id = ket_noi.execute("SELECT id FROM kho WHERE la_mac_dinh = 1").fetchone()["id"]
    gia_von = tinh_gia_von_kho(ket_noi, kho_id)
    goi_y = goi_y_nhap_gan_nhat(ket_noi, kho_id)
    return {
        san_pham_id: {"gia_von": gia_von.get(san_pham_id), "goi_y": goi_y.get(san_pham_id)}
        for san_pham_id in cac_san_pham_id
    }
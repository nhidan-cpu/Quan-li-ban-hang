"""Kho (chi nhánh). Mỗi kho là một dòng trong danh sách: mã kho, tên kho, địa chỉ, trạng thái.
Chi tiết của kho (sản phẩm, số lượng tồn, giá trị tồn, giá vốn bình quân) KHÔNG lưu riêng mà được tính
từ các phiếu nhập đã hoàn thành của kho đó (danh sách sản phẩm lấy từ danh sách hàng hóa), bằng cách dùng lại ton_kho.py và gia_von.py,
nên không bao giờ lệch với phiếu."""
from dataclasses import dataclass

from nghiep_vu.co_so_du_lieu import mo_ket_noi
from nghiep_vu.ton_kho import tinh_ton_kho
from nghiep_vu.gia_von import tinh_gia_tri_nhap

# Các trạng thái của kho: mã lưu trong cơ sở dữ liệu -> tên hiển thị
TRANG_THAI_KHO = {"hoat_dong": "Hoạt động", "ngung_hoat_dong": "Ngừng hoạt động"}

# Mã tự tạo là KHOxxxx, dùng bộ đếm "ma_kho" trong bảng bo_dem (chỉ tăng, không lùi)
TIEN_TO_MA = "KHO"


@dataclass
class Kho:
    """Một kho (chi nhánh). Chỉ tên là bắt buộc; mã để trống thì lúc lưu tự tạo KHOxxxx."""
    ten_kho: str
    ma_kho: str = ""
    dia_chi: str = ""
    trang_thai: str = "hoat_dong"
    # Kho mặc định ("Kho chính") do hệ thống tạo sẵn; chỉ để hiển thị, không đặt được từ bên ngoài
    la_mac_dinh: bool = False
    # id nội bộ trong cơ sở dữ liệu; là None khi chưa được lưu
    id: int = None

    def kiem_tra(self):
        """Làm sạch và kiểm tra. Sai thì báo lỗi."""
        self.ten_kho = self.ten_kho.strip()
        if not self.ten_kho:
            raise ValueError("Chưa nhập tên kho.")
        self.ma_kho = self.ma_kho.strip()
        self.dia_chi = self.dia_chi.strip()
        if self.trang_thai not in TRANG_THAI_KHO:
            raise ValueError("Trạng thái kho phải là Hoạt động hoặc Ngừng hoạt động.")


def tao_ma_kho_moi(ket_noi):
    """Lấy số tiếp theo từ bộ đếm và tạo mã dạng KHO0001; mã đã có người dùng thì thử số kế tiếp."""
    while True:
        ket_noi.execute("UPDATE bo_dem SET gia_tri = gia_tri + 1 WHERE ten = 'ma_kho'")
        so = ket_noi.execute("SELECT gia_tri FROM bo_dem WHERE ten = 'ma_kho'").fetchone()["gia_tri"]
        ma = f"{TIEN_TO_MA}{so:04d}"
        if ket_noi.execute("SELECT 1 FROM kho WHERE ma_kho = ?", (ma,)).fetchone() is None:
            return ma


def kiem_tra_khong_trung_ma(ket_noi, kho):
    """Báo lỗi nếu mã kho đã được dùng cho kho khác (kho đang sửa thì bỏ qua chính nó)."""
    if kho.ma_kho:
        dong = ket_noi.execute(
            "SELECT ten_kho FROM kho WHERE ma_kho = ? AND id IS NOT ?", (kho.ma_kho, kho.id)
        ).fetchone()
        if dong is not None:
            raise ValueError(f'Mã {kho.ma_kho} đã được dùng cho kho "{dong["ten_kho"]}".')


def luu_kho_moi(kho):
    """Lưu một kho mới. Trả về id nội bộ."""
    kho.kiem_tra()
    tu_tao_ma = not kho.ma_kho
    ket_noi = mo_ket_noi()
    try:
        kiem_tra_khong_trung_ma(ket_noi, kho)
        if tu_tao_ma:
            kho.ma_kho = tao_ma_kho_moi(ket_noi)
        con_tro = ket_noi.execute(
            "INSERT INTO kho (ma_kho, ten_kho, dia_chi, trang_thai) VALUES (?, ?, ?, ?)",
            (kho.ma_kho, kho.ten_kho, kho.dia_chi, kho.trang_thai),
        )
        kho.id = con_tro.lastrowid
        kho.la_mac_dinh = False
        ket_noi.commit()
        return kho.id
    except Exception:
        # Có lỗi thì hủy hết; trả id và mã tự tạo về như cũ vì chưa lưu thật
        ket_noi.rollback()
        kho.id = None
        if tu_tao_ma:
            kho.ma_kho = ""
        raise
    finally:
        ket_noi.close()


def luu_sua_kho(kho):
    """Lưu thay đổi của một kho đã có (object phải có id). Kho mặc định không được ngừng hoạt động."""
    if kho.id is None:
        raise ValueError("Kho chưa được lưu nên không thể sửa.")
    kho.kiem_tra()
    tu_tao_ma = not kho.ma_kho
    ket_noi = mo_ket_noi()
    try:
        cu = ket_noi.execute("SELECT la_mac_dinh FROM kho WHERE id = ?", (kho.id,)).fetchone()
        if cu is None:
            raise ValueError("Không tìm thấy kho cần sửa.")
        if cu["la_mac_dinh"] and kho.trang_thai != "hoat_dong":
            raise ValueError("Kho mặc định không thể ngừng hoạt động.")
        kiem_tra_khong_trung_ma(ket_noi, kho)
        if tu_tao_ma:
            kho.ma_kho = tao_ma_kho_moi(ket_noi)
        ket_noi.execute(
            "UPDATE kho SET ma_kho = ?, ten_kho = ?, dia_chi = ?, trang_thai = ? WHERE id = ?",
            (kho.ma_kho, kho.ten_kho, kho.dia_chi, kho.trang_thai, kho.id),
        )
        kho.la_mac_dinh = bool(cu["la_mac_dinh"])
        ket_noi.commit()
    except Exception:
        ket_noi.rollback()
        if tu_tao_ma:
            kho.ma_kho = ""
        raise
    finally:
        ket_noi.close()


def xoa_kho(kho_id):
    """Xóa cứng một kho. Kho mặc định không xóa được; kho đã có phiếu nhập hoặc phiếu bán
    (mọi trạng thái) thì không cho xóa."""
    ket_noi = mo_ket_noi()
    try:
        kho = ket_noi.execute("SELECT la_mac_dinh FROM kho WHERE id = ?", (kho_id,)).fetchone()
        if kho is None:
            raise ValueError("Không tìm thấy kho cần xóa.")
        if kho["la_mac_dinh"]:
            raise ValueError("Không thể xóa kho mặc định.")
        # Đã có phiếu nhập, phiếu bán lẻ (kho chung của phiếu) hoặc dòng phiếu bán sỉ thì không xóa
        da_phat_sinh = ket_noi.execute(
            """SELECT 1 FROM phieu_nhap WHERE kho_id = ?
               UNION ALL SELECT 1 FROM phieu_ban WHERE kho_id = ?
               UNION ALL SELECT 1 FROM chi_tiet_phieu_ban WHERE kho_id = ?""",
            (kho_id, kho_id, kho_id),
        ).fetchone()
        if da_phat_sinh is not None:
            raise ValueError("Không thể xóa dữ liệu đã phát sinh.")
        ket_noi.execute("DELETE FROM kho WHERE id = ?", (kho_id,))
        ket_noi.commit()
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def dong_thanh_dict(dong):
    """Đổi một dòng đọc từ cơ sở dữ liệu thành dict của kho (kèm tên trạng thái để hiển thị)."""
    return {
        "id": dong["id"],
        "ma_kho": dong["ma_kho"],
        "ten_kho": dong["ten_kho"],
        "dia_chi": dong["dia_chi"],
        "trang_thai": dong["trang_thai"],
        "ten_trang_thai": TRANG_THAI_KHO[dong["trang_thai"]],
        "la_mac_dinh": bool(dong["la_mac_dinh"]),
    }


def tim_kiem_kho(ket_noi, tu_khoa="", chi_hoat_dong=False):
    """Danh sách kho, tìm theo mã, tên hoặc địa chỉ (từ khóa trống thì lấy tất cả).
    chi_hoat_dong=True thì bỏ qua kho đã ngừng hoạt động. Xếp theo mã kho."""
    tu_khoa = tu_khoa.strip().lower()
    danh_sach = []
    for dong in ket_noi.execute("SELECT * FROM kho ORDER BY ma_kho, id"):
        if chi_hoat_dong and dong["trang_thai"] != "hoat_dong":
            continue
        van_ban = f"{dong['ma_kho']} {dong['ten_kho']} {dong['dia_chi']}".lower()
        if tu_khoa in van_ban:
            danh_sach.append(dong_thanh_dict(dong))
    return danh_sach


def doc_chi_tiet_kho(ket_noi, kho_id):
    """Thông tin một kho kèm danh sách sản phẩm; không có kho thì trả về None.
    Danh sách sản phẩm ĐỒNG BỘ VỚI DANH SÁCH HÀNG HÓA: có đủ mọi sản phẩm đang có trong hàng hóa (sản phẩm mới
    thêm hoặc chưa nhập vào kho này thì số lượng, giá trị tồn bằng 0). Mỗi sản phẩm gồm: id, các mã, tên,
    đơn vị tính chính, số lượng tồn (theo đơn vị chính), giá trị tồn kho và giá vốn bình quân.
    Số lượng và giá trị tính từ các phiếu nhập ĐÃ HOÀN THÀNH của kho này;
    giá vốn bình quân = giá trị tồn / số lượng tồn (tồn bằng 0 thì để trống).
    Ví dụ lô 10 x 10.000 và lô 20 x 11.000: tồn 30, giá trị tồn 320.000, giá vốn bình quân 10.666,67."""
    dong = ket_noi.execute("SELECT * FROM kho WHERE id = ?", (kho_id,)).fetchone()
    if dong is None:
        return None
    chi_tiet = dong_thanh_dict(dong)

    ton = tinh_ton_kho(ket_noi, kho_id)
    gia_tri, _ = tinh_gia_tri_nhap(ket_noi, kho_id)

    # Mã của các sản phẩm, gom một lần cho cả danh sách
    cac_ma = {}
    for r in ket_noi.execute("SELECT san_pham_id, ma FROM ma_san_pham ORDER BY rowid"):
        cac_ma.setdefault(r["san_pham_id"], []).append(r["ma"])

    cac_san_pham = []
    for sp in ket_noi.execute("SELECT id, ten_san_pham, don_vi_tinh_chinh FROM san_pham"):
        so_luong = ton.get(sp["id"], 0)
        gia_tri_ton = gia_tri.get(sp["id"], 0)
        cac_san_pham.append({
            "san_pham_id": sp["id"],
            "ma_san_pham": cac_ma.get(sp["id"], []),
            "ten_san_pham": sp["ten_san_pham"],
            "don_vi_tinh_chinh": sp["don_vi_tinh_chinh"],
            "so_luong_ton": so_luong,
            "gia_tri_ton": round(gia_tri_ton, 2),
            # Tồn bằng 0 thì chưa có giá vốn (để trống)
            "gia_von_binh_quan": round(gia_tri_ton / so_luong, 2) if so_luong > 0 else None,
        })
    cac_san_pham.sort(key=lambda s: s["ten_san_pham"].lower())

    chi_tiet["cac_san_pham"] = cac_san_pham
    chi_tiet["tong_gia_tri_ton"] = round(sum(s["gia_tri_ton"] for s in cac_san_pham), 2)
    return chi_tiet

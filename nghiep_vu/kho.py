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
               UNION ALL SELECT 1 FROM chi_tiet_phieu_ban WHERE kho_id = ?
               UNION ALL SELECT 1 FROM bang_gia WHERE kho_id = ?""",
            (kho_id, kho_id, kho_id, kho_id),
        ).fetchone()
        if da_phat_sinh is not None:
            raise ValueError("Không thể xóa dữ liệu đã phát sinh.")
        # Kho chưa phát sinh gì: bỏ luôn danh sách sản phẩm đã chọn của kho rồi xóa kho
        ket_noi.execute("DELETE FROM kho_san_pham WHERE kho_id = ?", (kho_id,))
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


def cac_id_trong_kho(ket_noi, kho_id, bo_phieu_ban_id=None):
    """Id các sản phẩm thuộc kho; None nghĩa là mọi sản phẩm (kho mặc định). Kho khác: sản phẩm đã thêm vào kho
    cộng sản phẩm đã có phát sinh. bo_phieu_ban_id: không tính phiếu bán đang kiểm tra."""
    if doc_kho_mac_dinh_hay_khong(ket_noi, kho_id):
        return None
    da_them = {r["san_pham_id"] for r in ket_noi.execute("SELECT san_pham_id FROM kho_san_pham WHERE kho_id = ?", (kho_id,))}
    return da_them | cac_san_pham_da_phat_sinh(ket_noi, kho_id, bo_phieu_ban_id)


def cac_san_pham_da_phat_sinh(ket_noi, kho_id, bo_phieu_ban_id=None):
    """Tập id các sản phẩm đã có phát sinh trong kho này: có dòng trong phiếu nhập của kho
    hoặc dòng trong phiếu bán xuất từ kho (mọi trạng thái, kể cả phiếu đã hủy)."""
    return {
        dong["san_pham_id"]
        for dong in ket_noi.execute(
            """SELECT c.san_pham_id FROM chi_tiet_phieu_nhap c JOIN phieu_nhap p ON p.id = c.phieu_nhap_id
                   WHERE p.kho_id = ?
               UNION SELECT san_pham_id FROM chi_tiet_phieu_ban WHERE kho_id = ? AND phieu_ban_id IS NOT ?""",
            (kho_id, kho_id, bo_phieu_ban_id),
        )
    }


def doc_kho_mac_dinh_hay_khong(ket_noi, kho_id):
    """Trả về True nếu là kho mặc định, False nếu không; kho không tồn tại thì báo lỗi."""
    dong = ket_noi.execute("SELECT la_mac_dinh FROM kho WHERE id = ?", (kho_id,)).fetchone()
    if dong is None:
        raise ValueError("Không tìm thấy kho.")
    return bool(dong["la_mac_dinh"])


def doc_chi_tiet_kho(ket_noi, kho_id):
    """Thông tin một kho kèm danh sách sản phẩm của kho; không có kho thì trả về None.
    - Kho mặc định luôn có ĐẦY ĐỦ mọi sản phẩm của danh sách hàng hóa (đồng bộ tự động).
    - Kho do người dùng thêm chỉ có các sản phẩm đã được thêm vào kho (them_san_pham_vao_kho), cộng thêm
      mọi sản phẩm đã có phát sinh trong kho (phiếu nhập, phiếu bán) để số liệu không bao giờ bị mất.
    Mỗi sản phẩm gồm: id, các mã, tên, đơn vị tính chính, số lượng tồn (theo đơn vị chính), giá trị tồn kho,
    giá vốn bình quân và da_phat_sinh (True thì không xóa khỏi kho được).
    Số lượng tồn = nhập hoàn thành trừ bán hoàn thành của kho này, không nhập tay được;
    giá vốn bình quân = tổng giá trị nhập / tổng số lượng nhập (tồn <= 0 thì để trống), giá trị tồn = tồn x giá vốn.
    Ví dụ lô 10 x 10.000 và lô 20 x 11.000: tồn 30, giá trị tồn 320.000, giá vốn bình quân 10.666,67;
    bán 5 thì tồn 25, giá trị tồn 266.666,67, giá vốn vẫn 10.666,67."""
    dong = ket_noi.execute("SELECT * FROM kho WHERE id = ?", (kho_id,)).fetchone()
    if dong is None:
        return None
    chi_tiet = dong_thanh_dict(dong)

    ton = tinh_ton_kho(ket_noi, kho_id)
    gia_tri_nhap, so_luong_nhap = tinh_gia_tri_nhap(ket_noi, kho_id)
    da_phat_sinh = cac_san_pham_da_phat_sinh(ket_noi, kho_id)

    # Mã của các sản phẩm, gom một lần cho cả danh sách
    cac_ma = {}
    for r in ket_noi.execute("SELECT san_pham_id, ma FROM ma_san_pham ORDER BY rowid"):
        cac_ma.setdefault(r["san_pham_id"], []).append(r["ma"])

    # Các sản phẩm của kho
    id_trong_kho = cac_id_trong_kho(ket_noi, kho_id)    # None là mọi sản phẩm

    cac_san_pham = []
    for sp in ket_noi.execute("SELECT id, ten_san_pham, don_vi_tinh_chinh FROM san_pham"):
        if id_trong_kho is not None and sp["id"] not in id_trong_kho:
            continue
        so_luong = ton.get(sp["id"], 0)
        # Giá vốn bình quân = tổng giá trị nhập / tổng số lượng nhập; giá trị tồn = số lượng tồn x giá vốn (tồn <= 0 thì 0)
        tong_nhap = so_luong_nhap.get(sp["id"], 0)
        gia_von = gia_tri_nhap.get(sp["id"], 0) / tong_nhap if tong_nhap > 0 else 0
        gia_tri_ton = so_luong * gia_von if so_luong > 0 else 0
        cac_san_pham.append({
            "san_pham_id": sp["id"],
            "ma_san_pham": cac_ma.get(sp["id"], []),
            "ten_san_pham": sp["ten_san_pham"],
            "don_vi_tinh_chinh": sp["don_vi_tinh_chinh"],
            "so_luong_ton": so_luong,
            "gia_tri_ton": round(gia_tri_ton, 2),
            # Tồn bằng 0 thì chưa có giá vốn (để trống)
            "gia_von_binh_quan": round(gia_von, 2) if so_luong > 0 else None,
            "da_phat_sinh": sp["id"] in da_phat_sinh,
        })
    cac_san_pham.sort(key=lambda s: s["ten_san_pham"].lower())

    chi_tiet["cac_san_pham"] = cac_san_pham
    chi_tiet["tong_gia_tri_ton"] = round(sum(s["gia_tri_ton"] for s in cac_san_pham), 2)
    return chi_tiet


def them_san_pham_vao_kho(kho_id, cac_san_pham_id):
    """Thêm một hoặc nhiều sản phẩm vào danh sách sản phẩm của một kho do người dùng thêm.
    Kho mặc định luôn có đầy đủ sản phẩm nên không cần (và không được) thêm. Sản phẩm đã có trong kho
    thì bỏ qua. Có sản phẩm không tồn tại thì báo lỗi và không thêm gì."""
    ket_noi = mo_ket_noi()
    try:
        if doc_kho_mac_dinh_hay_khong(ket_noi, kho_id):
            raise ValueError("Kho mặc định luôn có đầy đủ sản phẩm, không cần thêm.")
        if not cac_san_pham_id:
            raise ValueError("Chưa chọn sản phẩm nào.")
        for san_pham_id in cac_san_pham_id:
            if ket_noi.execute("SELECT 1 FROM san_pham WHERE id = ?", (san_pham_id,)).fetchone() is None:
                raise ValueError("Không tìm thấy sản phẩm.")
        for san_pham_id in cac_san_pham_id:
            ket_noi.execute(
                "INSERT OR IGNORE INTO kho_san_pham (kho_id, san_pham_id) VALUES (?, ?)", (kho_id, san_pham_id)
            )
        ket_noi.commit()
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def xoa_san_pham_khoi_kho(kho_id, san_pham_id):
    """Bỏ một sản phẩm khỏi danh sách sản phẩm của kho do người dùng thêm (không xóa sản phẩm ở hàng hóa).
    Kho mặc định không bỏ được. Sản phẩm đã có phát sinh trong kho (phiếu nhập, phiếu bán) thì không cho bỏ."""
    ket_noi = mo_ket_noi()
    try:
        if doc_kho_mac_dinh_hay_khong(ket_noi, kho_id):
            raise ValueError("Kho mặc định luôn có đầy đủ sản phẩm, không thể xóa sản phẩm khỏi kho.")
        if ket_noi.execute(
            "SELECT 1 FROM kho_san_pham WHERE kho_id = ? AND san_pham_id = ?", (kho_id, san_pham_id)
        ).fetchone() is None and san_pham_id not in cac_san_pham_da_phat_sinh(ket_noi, kho_id):
            raise ValueError("Sản phẩm không có trong kho này.")
        if san_pham_id in cac_san_pham_da_phat_sinh(ket_noi, kho_id):
            raise ValueError("Không thể xóa dữ liệu đã phát sinh.")
        ket_noi.execute("DELETE FROM kho_san_pham WHERE kho_id = ? AND san_pham_id = ?", (kho_id, san_pham_id))
        ket_noi.commit()
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def cac_san_pham_co_the_them(ket_noi, kho_id):
    """Các sản phẩm của hàng hóa CHƯA có trong kho (để chọn thêm vào kho). Kho không tồn tại trả về None;
    kho mặc định đã có đủ sản phẩm nên trả về danh sách rỗng."""
    chi_tiet = doc_chi_tiet_kho(ket_noi, kho_id)
    if chi_tiet is None:
        return None
    da_co = {s["san_pham_id"] for s in chi_tiet["cac_san_pham"]}
    cac_ma = {}
    for r in ket_noi.execute("SELECT san_pham_id, ma FROM ma_san_pham ORDER BY rowid"):
        cac_ma.setdefault(r["san_pham_id"], []).append(r["ma"])
    ket_qua = [
        {"san_pham_id": sp["id"], "ma_san_pham": cac_ma.get(sp["id"], []), "ten_san_pham": sp["ten_san_pham"],
         "don_vi_tinh_chinh": sp["don_vi_tinh_chinh"]}
        for sp in ket_noi.execute("SELECT id, ten_san_pham, don_vi_tinh_chinh FROM san_pham")
        if sp["id"] not in da_co
    ]
    ket_qua.sort(key=lambda s: s["ten_san_pham"].lower())
    return ket_qua

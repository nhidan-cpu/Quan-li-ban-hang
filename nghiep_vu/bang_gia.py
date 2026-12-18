# dataclass: giúp tạo class chứa dữ liệu gọn hơn (tự viết sẵn phần khởi tạo)
from dataclasses import dataclass

# math: kiểm tra số hợp lệ; contextmanager: tạo hàm "mở kết nối, tự lưu hoặc hủy, tự đóng" dùng với lệnh with
import math
from contextlib import contextmanager

# Hàm mở kết nối cơ sở dữ liệu (viết ở file co_so_du_lieu.py)
from nghiep_vu.co_so_du_lieu import mo_ket_noi

# Giá vốn bình quân và gợi ý nhập gần nhất (viết ở file gia_von.py)
from nghiep_vu.gia_von import tinh_gia_von, tinh_gia_von_kho, goi_y_nhap_gan_nhat

# Kiểm tra kho hợp lệ (để trống là kho mặc định) và tồn kho theo kho
from nghiep_vu.phieu_nhap import kiem_tra_kho_nhan_hang
from nghiep_vu.ton_kho import tinh_ton_kho


@dataclass
class BangGia:
    """Một bảng giá. Hai bảng mặc định (niêm yết, bán lẻ) không xóa và không đổi tên được."""
    ten_bang_gia: str
    # 'niem_yet' hoặc 'ban_le' cho hai bảng mặc định; None cho bảng tự tạo
    ma_mac_dinh: str = None
    # id nội bộ trong cơ sở dữ liệu; là None khi chưa được lưu
    id: int = None
    # True cho hai bảng mặc định (giao diện dùng để ẩn nút xóa và đổi tên)
    la_mac_dinh: bool = False
    # "Tính theo kho": giá vốn trong bảng giá lấy từ giá vốn bình quân của kho này.
    # Để trống (None) khi tạo bảng là kho mặc định; khi sửa để trống là giữ kho cũ.
    kho_id: int = None

    def kiem_tra(self):
        """Làm sạch và kiểm tra. Sai thì báo lỗi."""
        # Quy tắc: bắt buộc có tên bảng giá
        self.ten_bang_gia = self.ten_bang_gia.strip()
        if not self.ten_bang_gia:
            raise ValueError("Chưa nhập tên bảng giá.")


def tao_bang_gia_tu_dong(dong):
    """Đổi một dòng đọc từ cơ sở dữ liệu thành object BangGia."""
    return BangGia(
        id=dong["id"],
        ten_bang_gia=dong["ten_bang_gia"],
        ma_mac_dinh=dong["ma_mac_dinh"],
        la_mac_dinh=dong["ma_mac_dinh"] is not None,
        kho_id=dong["kho_id"],
    )


def doc_cac_bang_gia(ket_noi):
    """Đọc tất cả bảng giá: hai bảng mặc định lên trước (niêm yết rồi bán lẻ), sau đó các bảng tự tạo
    theo thứ tự tạo."""
    cac_dong = ket_noi.execute(
        "SELECT * FROM bang_gia ORDER BY ma_mac_dinh IS NULL, id"
    ).fetchall()
    return [tao_bang_gia_tu_dong(dong) for dong in cac_dong]


def doc_bang_gia(ket_noi, bang_gia_id):
    """Đọc một bảng giá theo id nội bộ. Không có thì trả về None."""
    dong = ket_noi.execute("SELECT * FROM bang_gia WHERE id = ?", (bang_gia_id,)).fetchone()
    if dong is None:
        return None
    return tao_bang_gia_tu_dong(dong)


def kiem_tra_ten_khong_trung(ket_noi, ten, bo_qua_id=None):
    """Báo lỗi nếu tên đã được dùng cho bảng giá khác (không phân biệt hoa thường).
    Khi sửa, bảng đang sửa được bỏ qua. Việc so sánh làm bằng Python vì hàm lower() của SQLite
    không xử lý được chữ hoa có dấu tiếng Việt."""
    for dong in ket_noi.execute("SELECT id, ten_bang_gia FROM bang_gia"):
        if dong["id"] != bo_qua_id and dong["ten_bang_gia"].lower() == ten.lower():
            raise ValueError(f'Đã có bảng giá tên "{dong["ten_bang_gia"]}".')


def luu_bang_gia_moi(bang_gia):
    """Lưu một bảng giá tự tạo mới. Trả về id nội bộ. Bảng mới luôn không phải bảng mặc định."""
    # Kiểm tra và làm sạch dữ liệu (sai thì báo lỗi và dừng ngay tại đây)
    bang_gia.kiem_tra()

    ket_noi = mo_ket_noi()
    try:
        kiem_tra_ten_khong_trung(ket_noi, bang_gia.ten_bang_gia)
        # Kho để trống là kho mặc định; có chọn thì kho phải tồn tại và đang hoạt động
        bang_gia.kho_id = kiem_tra_kho_nhan_hang(ket_noi, bang_gia.kho_id)
        con_tro = ket_noi.execute(
            "INSERT INTO bang_gia (ten_bang_gia, ma_mac_dinh, kho_id) VALUES (?, NULL, ?)",
            (bang_gia.ten_bang_gia, bang_gia.kho_id),
        )
        bang_gia.id = con_tro.lastrowid
        bang_gia.ma_mac_dinh = None
        bang_gia.la_mac_dinh = False
        # Thành công thì mới lưu thật vào file
        ket_noi.commit()
        return bang_gia.id
    except Exception:
        # Có lỗi thì hủy hết và trả id về như cũ vì bảng chưa được lưu thật
        ket_noi.rollback()
        bang_gia.id = None
        raise
    finally:
        # Dù thành công hay lỗi đều đóng kết nối
        ket_noi.close()


def luu_sua_bang_gia(bang_gia):
    """Đổi tên một bảng giá tự tạo (object phải có id). Hai bảng mặc định có tên cố định."""
    # Bảng giá chưa từng được lưu thì chưa có id, không thể sửa
    if bang_gia.id is None:
        raise ValueError("Bảng giá chưa được lưu nên không thể sửa.")

    # Kiểm tra và làm sạch dữ liệu (sai thì báo lỗi và dừng ngay tại đây)
    bang_gia.kiem_tra()

    ket_noi = mo_ket_noi()
    try:
        cu = ket_noi.execute(
            "SELECT ten_bang_gia, ma_mac_dinh, kho_id FROM bang_gia WHERE id = ?", (bang_gia.id,)
        ).fetchone()
        if cu is None:
            raise ValueError("Không tìm thấy bảng giá cần sửa.")
        # Quy tắc: bảng mặc định có tên cố định và luôn tính theo kho mặc định
        if cu["ma_mac_dinh"] is not None:
            raise ValueError(f'"{cu["ten_bang_gia"]}" là bảng giá mặc định nên không đổi tên hay đổi kho được.')

        kiem_tra_ten_khong_trung(ket_noi, bang_gia.ten_bang_gia, bo_qua_id=bang_gia.id)
        # Không chọn kho thì giữ kho cũ; kho cũ đã ngừng hoạt động vẫn giữ được, chỉ kiểm tra khi đổi sang kho khác
        if bang_gia.kho_id is None:
            bang_gia.kho_id = cu["kho_id"]
        elif bang_gia.kho_id != cu["kho_id"]:
            bang_gia.kho_id = kiem_tra_kho_nhan_hang(ket_noi, bang_gia.kho_id)
        ket_noi.execute(
            "UPDATE bang_gia SET ten_bang_gia = ?, kho_id = ? WHERE id = ?",
            (bang_gia.ten_bang_gia, bang_gia.kho_id, bang_gia.id),
        )
        ket_noi.commit()
    except Exception:
        # Có lỗi thì hủy hết, bảng giá giữ nguyên như cũ
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def xoa_bang_gia(bang_gia_id):
    """Xóa một bảng giá tự tạo cùng các giá bên trong nó (không hoàn tác được).
    Hai bảng mặc định không xóa được."""
    ket_noi = mo_ket_noi()
    try:
        cu = ket_noi.execute(
            "SELECT ten_bang_gia, ma_mac_dinh FROM bang_gia WHERE id = ?", (bang_gia_id,)
        ).fetchone()
        if cu is None:
            raise ValueError("Không tìm thấy bảng giá cần xóa.")
        # Quy tắc: bảng mặc định không xóa được
        if cu["ma_mac_dinh"] is not None:
            raise ValueError(f'"{cu["ten_bang_gia"]}" là bảng giá mặc định nên không xóa được.')

        # Xóa các dòng giá của bảng trước, rồi mới xóa bảng
        ket_noi.execute("DELETE FROM bang_gia_dong WHERE bang_gia_id = ?", (bang_gia_id,))
        ket_noi.execute("DELETE FROM bang_gia WHERE id = ?", (bang_gia_id,))
        ket_noi.commit()
    except Exception:
        # Có lỗi thì hủy hết, bảng giá giữ nguyên như cũ
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


@contextmanager
def phien_lam_viec():
    """Mở kết nối cơ sở dữ liệu cho một việc. Dùng với lệnh with: làm xong thì tự lưu,
    có lỗi giữa chừng thì hủy hết, và dù thế nào cũng tự đóng kết nối."""
    ket_noi = mo_ket_noi()
    try:
        yield ket_noi
        ket_noi.commit()
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def doc_gia(gia):
    """Để trống (None hoặc chuỗi rỗng) nghĩa là chưa có giá; còn lại phải là số không âm."""
    if gia is None or (isinstance(gia, str) and gia.strip() == ""):
        return None
    try:
        so = float(gia)
    except (TypeError, ValueError):
        raise ValueError("Giá phải là số.")
    if not math.isfinite(so):
        raise ValueError("Giá phải là số.")
    if so < 0:
        raise ValueError("Giá không được âm.")
    return so


def doc_bang_gia_va_san_pham(ket_noi, bang_gia_id, san_pham_id):
    """Đọc dòng của bảng giá và của sản phẩm; không tìm thấy thì báo lỗi."""
    bang_gia = ket_noi.execute("SELECT * FROM bang_gia WHERE id = ?", (bang_gia_id,)).fetchone()
    if bang_gia is None:
        raise ValueError("Không tìm thấy bảng giá.")
    san_pham = ket_noi.execute(
        "SELECT id, ten_san_pham FROM san_pham WHERE id = ?", (san_pham_id,)
    ).fetchone()
    if san_pham is None:
        raise ValueError("Không tìm thấy sản phẩm.")
    return bang_gia, san_pham


def san_pham_co_trong_bang(ket_noi, bang_gia, san_pham_id):
    """Bảng mặc định chứa mọi sản phẩm. Bảng tự tạo chỉ chứa sản phẩm đã thêm vào
    (tức là có dòng đơn vị chính)."""
    if bang_gia["ma_mac_dinh"] is not None:
        return True
    dong = ket_noi.execute(
        "SELECT 1 FROM bang_gia_dong WHERE bang_gia_id = ? AND san_pham_id = ? AND ten_don_vi = ''",
        (bang_gia["id"], san_pham_id),
    ).fetchone()
    return dong is not None


def dat_gia_don_vi(bang_gia_id, san_pham_id, ten_don_vi="", gia=None, khong_ban=False):
    """Đặt giá của một sản phẩm ở một đơn vị trong một bảng giá.
    ten_don_vi để trống là đơn vị chính, còn lại là tên đơn vị quy đổi (thùng, lốc...).
    Ba trạng thái: có giá (gia là số), chưa nhập giá (gia để trống), không bán (khong_ban=True,
    chỉ dành cho đơn vị quy đổi và không có giá)."""
    gia = doc_gia(gia)
    khong_ban = bool(khong_ban)
    ten_don_vi = (ten_don_vi or "").strip()
    # Quy tắc: đơn vị không bán thì không có giá
    if khong_ban and gia is not None:
        raise ValueError("Đơn vị tính không bán thì không có giá.")
    # Quy tắc: ô không bán chỉ dành cho đơn vị quy đổi
    if khong_ban and ten_don_vi == "":
        raise ValueError(
            "Đơn vị chính không có ô không bán. Muốn bỏ sản phẩm khỏi bảng giá tự tạo thì bớt sản phẩm khỏi bảng."
        )

    with phien_lam_viec() as ket_noi:
        bang_gia, san_pham = doc_bang_gia_va_san_pham(ket_noi, bang_gia_id, san_pham_id)
        if not san_pham_co_trong_bang(ket_noi, bang_gia, san_pham_id):
            raise ValueError(
                f'Sản phẩm "{san_pham["ten_san_pham"]}" chưa có trong bảng giá này. Hãy thêm sản phẩm vào bảng trước.'
            )

        # Đơn vị quy đổi phải thuộc sản phẩm; chuẩn hóa tên theo đúng chữ đã khai báo ở sản phẩm
        if ten_don_vi != "":
            cac_don_vi = ket_noi.execute(
                "SELECT ten_don_vi FROM don_vi_chuyen_doi WHERE san_pham_id = ?", (san_pham_id,)
            ).fetchall()
            ten_dung = next(
                (d["ten_don_vi"] for d in cac_don_vi if d["ten_don_vi"].lower() == ten_don_vi.lower()), None
            )
            if ten_dung is None:
                raise ValueError(f'Sản phẩm "{san_pham["ten_san_pham"]}" không có đơn vị "{ten_don_vi}".')
            ten_don_vi = ten_dung

        # Chỉ cần lưu dòng khi có giá, hoặc đã tick không bán. Riêng đơn vị chính của bảng tự tạo luôn
        # giữ dòng, vì dòng đó cho biết sản phẩm đang có trong bảng.
        can_giu_dong = gia is not None or khong_ban or (ten_don_vi == "" and bang_gia["ma_mac_dinh"] is None)
        if can_giu_dong:
            # Chưa có dòng thì thêm, có rồi thì cập nhật
            ket_noi.execute(
                """INSERT INTO bang_gia_dong (bang_gia_id, san_pham_id, ten_don_vi, gia, khong_ban)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT (bang_gia_id, san_pham_id, ten_don_vi)
                   DO UPDATE SET gia = excluded.gia, khong_ban = excluded.khong_ban""",
                (bang_gia_id, san_pham_id, ten_don_vi, gia, int(khong_ban)),
            )
        else:
            ket_noi.execute(
                "DELETE FROM bang_gia_dong WHERE bang_gia_id = ? AND san_pham_id = ? AND ten_don_vi = ?",
                (bang_gia_id, san_pham_id, ten_don_vi),
            )


def them_san_pham_vao_bang_gia(bang_gia_id, san_pham_id):
    """Thêm một sản phẩm vào bảng giá tự tạo (giá chưa nhập). Thêm lần nữa thì không bị lặp.
    Bảng mặc định đã chứa mọi sản phẩm nên không cần thêm."""
    with phien_lam_viec() as ket_noi:
        bang_gia, _ = doc_bang_gia_va_san_pham(ket_noi, bang_gia_id, san_pham_id)
        if bang_gia["ma_mac_dinh"] is not None:
            raise ValueError(f'"{bang_gia["ten_bang_gia"]}" là bảng giá mặc định, đã chứa mọi sản phẩm.')
        ket_noi.execute(
            """INSERT OR IGNORE INTO bang_gia_dong (bang_gia_id, san_pham_id, ten_don_vi, gia, khong_ban)
               VALUES (?, ?, '', NULL, 0)""",
            (bang_gia_id, san_pham_id),
        )


def bot_san_pham_khoi_bang_gia(bang_gia_id, san_pham_id):
    """Bớt một sản phẩm khỏi bảng giá tự tạo, xóa luôn mọi giá của sản phẩm đó trong bảng này.
    Bảng mặc định chứa mọi sản phẩm nên không bớt được."""
    with phien_lam_viec() as ket_noi:
        bang_gia, _ = doc_bang_gia_va_san_pham(ket_noi, bang_gia_id, san_pham_id)
        if bang_gia["ma_mac_dinh"] is not None:
            raise ValueError(f'"{bang_gia["ten_bang_gia"]}" là bảng giá mặc định nên không bớt sản phẩm được.')
        ket_noi.execute(
            "DELETE FROM bang_gia_dong WHERE bang_gia_id = ? AND san_pham_id = ?",
            (bang_gia_id, san_pham_id),
        )


def la_gia_thap_hon_gia_von(gia, gia_von):
    """Giá bán thấp hơn giá vốn. Chưa có giá hoặc chưa có giá vốn thì không so sánh.
    Giá vốn làm tròn 2 số lẻ để bỏ sai số rất nhỏ của số thập phân; giá bằng giá vốn thì không báo lỗ."""
    if gia is None or gia_von is None:
        return False
    return gia < round(gia_von, 2)


def doc_noi_dung_bang_gia(ket_noi, bang_gia_id):
    """Lấy toàn bộ dữ liệu để dựng một bảng giá: các sản phẩm kèm giá vốn, giá, đơn vị quy đổi,
    gợi ý nhập gần nhất và các cờ báo giá thấp hơn giá vốn. Giá vốn và gợi ý được tính lại mỗi lần
    từ các phiếu nhập hoàn thành (không lưu)."""
    bang_gia = doc_bang_gia(ket_noi, bang_gia_id)
    if bang_gia is None:
        raise ValueError("Không tìm thấy bảng giá.")

    # Giá vốn và gợi ý nhập gần nhất của mọi sản phẩm, lấy theo KHO của bảng giá ("tính theo kho"):
    # còn tồn thì là giá vốn bình quân của kho đó, hết tồn thì là giá vốn lần nhập gần nhất vào kho đó
    gia_von_cac_sp = tinh_gia_von_kho(ket_noi, bang_gia.kho_id)
    goi_y_cac_sp = goi_y_nhap_gan_nhat(ket_noi, bang_gia.kho_id)
    ton_cac_sp = tinh_ton_kho(ket_noi, bang_gia.kho_id)
    kho = ket_noi.execute("SELECT ma_kho, ten_kho FROM kho WHERE id = ?", (bang_gia.kho_id,)).fetchone()

    # Các dòng giá đã lưu trong bảng này, tra theo (id sản phẩm, tên đơn vị): (giá, không bán)
    cac_dong_gia = {}
    for dong in ket_noi.execute(
        "SELECT san_pham_id, ten_don_vi, gia, khong_ban FROM bang_gia_dong WHERE bang_gia_id = ?",
        (bang_gia_id,),
    ):
        cac_dong_gia[(dong["san_pham_id"], dong["ten_don_vi"])] = (dong["gia"], bool(dong["khong_ban"]))

    # Mã (barcode) và đơn vị quy đổi của từng sản phẩm, giữ đúng thứ tự đã lưu
    cac_ma = {}
    for dong in ket_noi.execute("SELECT san_pham_id, ma FROM ma_san_pham ORDER BY rowid"):
        cac_ma.setdefault(dong["san_pham_id"], []).append(dong["ma"])
    cac_don_vi = {}
    for dong in ket_noi.execute(
        "SELECT san_pham_id, ten_don_vi, he_so_quy_doi FROM don_vi_chuyen_doi ORDER BY rowid"
    ):
        cac_don_vi.setdefault(dong["san_pham_id"], []).append(dong)

    cac_san_pham = []
    so_dong_lo = 0
    for sp in ket_noi.execute("SELECT id, ten_san_pham, don_vi_tinh_chinh, dang_ban FROM san_pham"):
        san_pham_id = sp["id"]
        # Bảng tự tạo chỉ hiện sản phẩm đã thêm vào (có dòng đơn vị chính); bảng mặc định hiện tất cả
        if not bang_gia.la_mac_dinh and (san_pham_id, "") not in cac_dong_gia:
            continue

        gia_von = gia_von_cac_sp.get(san_pham_id)
        gia_chinh = cac_dong_gia.get((san_pham_id, ""), (None, False))[0]
        lo_chinh = la_gia_thap_hon_gia_von(gia_chinh, gia_von)

        # Bảng con: tất cả đơn vị quy đổi đã khai báo ở sản phẩm
        cac_dong_quy_doi = []
        so_don_vi_lo = 0
        for dv in cac_don_vi.get(san_pham_id, []):
            gia_dv, khong_ban = cac_dong_gia.get((san_pham_id, dv["ten_don_vi"]), (None, False))
            # Giá vốn của đơn vị quy đổi = giá vốn đơn vị chính x hệ số quy đổi
            gia_von_dv = gia_von * dv["he_so_quy_doi"] if gia_von is not None else None
            lo_dv = la_gia_thap_hon_gia_von(gia_dv, gia_von_dv)
            so_don_vi_lo += int(lo_dv)
            if khong_ban:
                trang_thai = "khong_ban"
            elif gia_dv is not None:
                trang_thai = "co_gia"
            else:
                trang_thai = "chua_nhap_gia"
            cac_dong_quy_doi.append({
                "ten_don_vi": dv["ten_don_vi"],
                "he_so_quy_doi": dv["he_so_quy_doi"],
                "gia_von": gia_von_dv,
                "gia": gia_dv,
                "khong_ban": khong_ban,
                "trang_thai": trang_thai,
                "thap_hon_gia_von": lo_dv,
            })

        so_dong_lo += int(lo_chinh) + so_don_vi_lo
        cac_san_pham.append({
            "san_pham_id": san_pham_id,
            "ten_san_pham": sp["ten_san_pham"],
            "ma_san_pham": cac_ma.get(san_pham_id, []),
            "don_vi_chinh": sp["don_vi_tinh_chinh"],
            "dang_ban": bool(sp["dang_ban"]),
            "gia_von": gia_von,
            "ton_kho": ton_cac_sp.get(san_pham_id, 0),
            "goi_y": goi_y_cac_sp.get(san_pham_id),
            "gia": gia_chinh,
            "trang_thai": "co_gia" if gia_chinh is not None else "chua_nhap_gia",
            "thap_hon_gia_von": lo_chinh,
            "co_don_vi_lo": so_don_vi_lo > 0,
            "co_dong_lo": lo_chinh or so_don_vi_lo > 0,
            "don_vi_quy_doi": cac_dong_quy_doi,
        })

    # Xếp theo tên sản phẩm (không phân biệt hoa thường)
    cac_san_pham.sort(key=lambda s: s["ten_san_pham"].lower())
    return {
        "bang_gia": {
            "id": bang_gia.id,
            "ten_bang_gia": bang_gia.ten_bang_gia,
            "ma_mac_dinh": bang_gia.ma_mac_dinh,
            "la_mac_dinh": bang_gia.la_mac_dinh,
            "kho_id": bang_gia.kho_id,
            "ma_kho": kho["ma_kho"] if kho else "",
            "ten_kho": kho["ten_kho"] if kho else "",
        },
        "so_dong_lo": so_dong_lo,
        "san_pham": cac_san_pham,
    }


# Các lựa chọn hợp lệ của form Tính giá
CO_SO_HOP_LE = ("gia_von", "niem_yet")
PHEP_TINH_HOP_LE = ("cong", "tru", "nhan")
LAM_TRON_HOP_LE = (1, 100, 1000)


def doc_so_khong_am(gia_tri):
    """Số nhập vào form Tính giá: phải là số, không âm."""
    try:
        so = float(gia_tri)
    except (TypeError, ValueError):
        raise ValueError("Số nhập vào phải là số.")
    if not math.isfinite(so):
        raise ValueError("Số nhập vào phải là số.")
    if so < 0:
        raise ValueError("Số nhập vào không được âm.")
    return so


def kiem_tra_tham_so_tinh_gia(co_so, phep_tinh, kieu_so, gia_tri, lam_tron):
    """Kiểm tra các lựa chọn của form Tính giá. Đúng thì trả về số đã đổi sang số thực, sai thì báo lỗi."""
    if co_so not in CO_SO_HOP_LE:
        raise ValueError("Cơ sở tính giá phải là giá vốn hoặc giá niêm yết.")
    if phep_tinh not in PHEP_TINH_HOP_LE:
        raise ValueError("Phép tính phải là cộng, trừ hoặc nhân.")
    # Phép nhân chỉ nhập hệ số; phép cộng và trừ nhập theo % hoặc giá trị
    if phep_tinh == "nhan":
        if kieu_so != "he_so":
            raise ValueError("Phép nhân chỉ nhập hệ số (ví dụ 1,2).")
    elif kieu_so not in ("phan_tram", "gia_tri"):
        raise ValueError("Phép cộng và trừ tính theo % hoặc giá trị.")
    so = doc_so_khong_am(gia_tri)
    if phep_tinh == "tru" and kieu_so == "phan_tram" and so > 100:
        raise ValueError("Giảm theo % tối đa là 100%.")
    if lam_tron not in LAM_TRON_HOP_LE:
        raise ValueError("Làm tròn phải là 1, 100 hoặc 1000 đồng.")
    return so


def tinh_mot_gia(gia_co_so, phep_tinh, kieu_so, so):
    """Áp công thức lên giá cơ sở: giá cơ sở (+, -, x) số, theo % hoặc giá trị."""
    if phep_tinh == "nhan":
        return gia_co_so * so
    if kieu_so == "phan_tram":
        he_so = 1 + so / 100 if phep_tinh == "cong" else 1 - so / 100
        return gia_co_so * he_so
    return gia_co_so + so if phep_tinh == "cong" else gia_co_so - so


def lam_tron_den(gia, buoc):
    """Làm tròn đến bội số của buoc đồng (1, 100 hoặc 1000); từ một nửa trở lên thì làm tròn lên.
    round(..., 6) bỏ sai số rất nhỏ của số thập phân trước khi làm tròn."""
    return float(math.floor(round(gia / buoc, 6) + 0.5) * buoc)


def tinh_gia_hang_loat(ket_noi, bang_gia_id, co_so, phep_tinh, kieu_so, gia_tri,
                       san_pham_ids=None, ca_don_vi_quy_doi=False, lam_tron=1):
    """XEM TRƯỚC form Tính giá: tính giá mới cho các dòng của một bảng giá, KHÔNG ghi gì vào cơ sở dữ liệu.
    san_pham_ids: chỉ tính cho các sản phẩm này (để trống là mọi sản phẩm trong bảng).
    ca_don_vi_quy_doi: tính cả đơn vị quy đổi (đơn vị đã tick không bán thì bỏ qua).
    Trả về {"cac_dong": [...], "tong": {...}}; mỗi dòng có giá cũ, giá mới và lý do bỏ qua (nếu không tính được)."""
    so = kiem_tra_tham_so_tinh_gia(co_so, phep_tinh, kieu_so, gia_tri, lam_tron)
    # Nội dung bảng giá (giá vốn, giá hiện tại, đơn vị quy đổi); báo lỗi nếu không có bảng giá này
    noi_dung = doc_noi_dung_bang_gia(ket_noi, bang_gia_id)
    if co_so == "niem_yet" and noi_dung["bang_gia"]["ma_mac_dinh"] == "niem_yet":
        raise ValueError("Không thể lấy giá niêm yết làm cơ sở cho chính Bảng giá niêm yết.")

    # Giá niêm yết của từng (sản phẩm, đơn vị), lấy từ Bảng giá niêm yết
    gia_niem_yet = {}
    if co_so == "niem_yet":
        cac_dong_niem_yet = ket_noi.execute(
            """SELECT bang_gia_dong.san_pham_id, bang_gia_dong.ten_don_vi, bang_gia_dong.gia
               FROM bang_gia_dong JOIN bang_gia ON bang_gia.id = bang_gia_dong.bang_gia_id
               WHERE bang_gia.ma_mac_dinh = 'niem_yet' AND bang_gia_dong.gia IS NOT NULL"""
        ).fetchall()
        for dong in cac_dong_niem_yet:
            gia_niem_yet[(dong["san_pham_id"], dong["ten_don_vi"])] = dong["gia"]

    duoc_chon = None if san_pham_ids is None else set(san_pham_ids)
    cac_dong = []
    for sp in noi_dung["san_pham"]:
        if duoc_chon is not None and sp["san_pham_id"] not in duoc_chon:
            continue

        # Các đơn vị cần tính: đơn vị chính (ten_don_vi để trống) và, nếu được chọn, các đơn vị quy đổi
        cac_don_vi = [{
            "ten_don_vi": "", "ten_hien_thi": sp["don_vi_chinh"],
            "gia_von": sp["gia_von"], "gia_cu": sp["gia"], "khong_ban": False,
        }]
        if ca_don_vi_quy_doi:
            for dv in sp["don_vi_quy_doi"]:
                cac_don_vi.append({
                    "ten_don_vi": dv["ten_don_vi"], "ten_hien_thi": dv["ten_don_vi"],
                    "gia_von": dv["gia_von"], "gia_cu": dv["gia"], "khong_ban": dv["khong_ban"],
                })

        for dv in cac_don_vi:
            dong = {
                "san_pham_id": sp["san_pham_id"], "ten_san_pham": sp["ten_san_pham"],
                "ten_don_vi": dv["ten_don_vi"], "ten_hien_thi_don_vi": dv["ten_hien_thi"],
                "gia_von": dv["gia_von"], "gia_cu": dv["gia_cu"],
                "gia_moi": None, "thap_hon_gia_von": False, "bo_qua": None,
            }
            if dv["khong_ban"]:
                dong["bo_qua"] = "Đơn vị không bán"
            else:
                if co_so == "gia_von":
                    gia_co_so = dv["gia_von"]
                else:
                    gia_co_so = gia_niem_yet.get((sp["san_pham_id"], dv["ten_don_vi"]))
                if gia_co_so is None:
                    dong["bo_qua"] = "Chưa có giá vốn" if co_so == "gia_von" else "Chưa có giá niêm yết"
                else:
                    gia_tho = tinh_mot_gia(gia_co_so, phep_tinh, kieu_so, so)
                    if gia_tho < 0:
                        dong["bo_qua"] = "Kết quả âm"
                    else:
                        dong["gia_moi"] = lam_tron_den(gia_tho, lam_tron)
                        dong["thap_hon_gia_von"] = la_gia_thap_hon_gia_von(dong["gia_moi"], dv["gia_von"])
            cac_dong.append(dong)

    # Tổng kết để hiện trong màn hình xem trước
    tinh_duoc = [d for d in cac_dong if d["bo_qua"] is None]
    tong = {
        "so_dong": len(cac_dong),
        "so_dong_doi": sum(1 for d in tinh_duoc if d["gia_moi"] != d["gia_cu"]),
        "so_dong_giu_nguyen": sum(1 for d in tinh_duoc if d["gia_moi"] == d["gia_cu"]),
        "so_dong_bo_qua": len(cac_dong) - len(tinh_duoc),
        "so_dong_thap_hon_gia_von": sum(1 for d in tinh_duoc if d["thap_hon_gia_von"]),
    }
    return {"cac_dong": cac_dong, "tong": tong}


def ap_dung_tinh_gia(bang_gia_id, co_so, phep_tinh, kieu_so, gia_tri,
                     san_pham_ids=None, ca_don_vi_quy_doi=False, lam_tron=1):
    """ÁP DỤNG form Tính giá: tính như xem trước rồi ghi giá mới vào bảng giá, tất cả trong một lần
    (có lỗi thì không ghi gì cả). Chỉ ghi các dòng có giá đổi; dòng bị bỏ qua giữ nguyên.
    Trả về kết quả tính (giống xem trước)."""
    with phien_lam_viec() as ket_noi:
        ket_qua = tinh_gia_hang_loat(
            ket_noi, bang_gia_id, co_so, phep_tinh, kieu_so, gia_tri, san_pham_ids, ca_don_vi_quy_doi, lam_tron
        )
        for dong in ket_qua["cac_dong"]:
            if dong["bo_qua"] is None and dong["gia_moi"] != dong["gia_cu"]:
                # Chưa có dòng thì thêm, có rồi thì cập nhật giá (đơn vị không bán đã bị bỏ qua từ trước)
                ket_noi.execute(
                    """INSERT INTO bang_gia_dong (bang_gia_id, san_pham_id, ten_don_vi, gia, khong_ban)
                       VALUES (?, ?, ?, ?, 0)
                       ON CONFLICT (bang_gia_id, san_pham_id, ten_don_vi)
                       DO UPDATE SET gia = excluded.gia, khong_ban = 0""",
                    (bang_gia_id, dong["san_pham_id"], dong["ten_don_vi"], dong["gia_moi"]),
                )
    return ket_qua
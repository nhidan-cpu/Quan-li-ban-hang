"""Phiếu trả hàng, hai loại:
- "da_ban"  (Trả hàng đã bán): khách trả lại hàng đã mua  -> tồn kho TĂNG lại.
- "da_nhap" (Trả hàng đã nhập): mình trả lại hàng cho nhà cung cấp -> tồn kho GIẢM, giá vốn bình quân tính lại
  (số lượng và giá trị trả được trừ khỏi phần nhập).
Mỗi loại làm theo hóa đơn (chọn phiếu bán / phiếu nhập đã hoàn thành, chọn các dòng trả, không trả quá số đã bán / nhập)
hoặc không theo hóa đơn (chọn thẳng sản phẩm, kho). Đơn giá trả lấy từ hóa đơn (hoặc bảng giá / giá nhập gần nhất) và sửa tay được.
Phiếu trả hàng theo hóa đơn được tính như một khoản "đã thanh toán" của hóa đơn đó (trừ vào công nợ). Nếu trả nhiều hơn
số còn nợ thì phần dư là tiền phải hoàn lại: người dùng tự lập phiếu chi (hoặc phiếu thu) hạng mục khác để hoàn tiền.
Phiếu không bị mất dấu: "Xóa" lần đầu là Hủy (tồn kho trả lại), phiếu đã hủy mới xóa hẳn được.
Mã phiếu dạng THddmmyy-xxxx (chung một bộ đếm theo ngày cho cả hai loại)."""
import math
from dataclasses import dataclass, field
from datetime import datetime

from nghiep_vu.co_so_du_lieu import mo_ket_noi

TEN_LOAI = {"da_ban": "Trả hàng đã bán", "da_nhap": "Trả hàng đã nhập"}
TRANG_THAI = {"hoan_thanh": "Hoàn thành", "da_huy": "Đã hủy"}


# ----------------------------------------------------------------------------------------------------------------
# Dùng chung với phiếu bán / phiếu nhập / tồn kho
# ----------------------------------------------------------------------------------------------------------------

def tong_tra_hang(ket_noi, loai, phieu_goc_id, tru_phieu_tra_id=None):
    """Tổng tiền các phiếu trả hàng còn hiệu lực gắn với phiếu bán (loai = "da_ban") hoặc phiếu nhập ("da_nhap")."""
    cot = "phieu_ban_id" if loai == "da_ban" else "phieu_nhap_id"
    return ket_noi.execute(
        f"""SELECT COALESCE(SUM(tong_tien), 0) AS tong FROM phieu_tra_hang
            WHERE loai = ? AND {cot} = ? AND trang_thai = 'hoan_thanh' AND id IS NOT ?""",
        (loai, phieu_goc_id, tru_phieu_tra_id),
    ).fetchone()["tong"]


def chan_neu_con_phieu_tra_hang(ket_noi, loai, phieu_goc_id, ma_phieu):
    """Hóa đơn còn phiếu trả hàng hiệu lực thì không được hủy / mở lại: báo lỗi nêu mã phiếu trả cần hủy trước."""
    cot = "phieu_ban_id" if loai == "da_ban" else "phieu_nhap_id"
    cac_ma = [
        d["ma_phieu"] for d in ket_noi.execute(
            f"SELECT ma_phieu FROM phieu_tra_hang WHERE loai = ? AND {cot} = ? AND trang_thai = 'hoan_thanh' ORDER BY id",
            (loai, phieu_goc_id),
        )
    ]
    if cac_ma:
        raise ValueError(f"Phiếu {ma_phieu} đã có phiếu trả hàng ({', '.join(cac_ma)}). Hãy hủy phiếu trả hàng trước.")


# ----------------------------------------------------------------------------------------------------------------
# Dữ liệu phiếu
# ----------------------------------------------------------------------------------------------------------------

def _so(gia_tri, ten):
    try:
        so = float(gia_tri)
    except (TypeError, ValueError):
        raise ValueError(f"{ten} phải là một số.")
    if math.isnan(so) or math.isinf(so):
        raise ValueError(f"{ten} phải là một số.")
    return so


@dataclass
class DongTraHang:
    san_pham_id: int
    so_luong: float
    don_gia: float = 0
    # Đơn vị trả: để trống là đơn vị chính. Theo hóa đơn thì lấy theo dòng của hóa đơn.
    ten_don_vi: str = ""
    he_so_quy_doi: float = 1
    kho_id: int | None = None


@dataclass
class PhieuTraHang:
    loai: str                       # "da_ban" hoặc "da_nhap"
    cac_dong: list = field(default_factory=list)
    ngay_gio: str = ""
    phieu_ban_id: int | None = None  # trả theo hóa đơn: phiếu bán (loai da_ban)
    phieu_nhap_id: int | None = None  # trả theo hóa đơn: phiếu nhập (loai da_nhap)
    doi_tac_id: int | None = None   # khi không theo hóa đơn: khách / nhà cung cấp (không bắt buộc)
    kho_id: int | None = None       # khi không theo hóa đơn: kho (để trống là kho mặc định)
    ghi_chu: str = ""
    id: int | None = None


def tao_ma_phieu(ket_noi, thoi_diem):
    """Mã THddmmyy-xxxx, số xxxx đếm lại từ 0001 mỗi ngày và chỉ tăng."""
    ngay = thoi_diem.strftime("%d%m%y")
    ten = "th_" + ngay
    ket_noi.execute("INSERT OR IGNORE INTO bo_dem (ten, gia_tri) VALUES (?, 0)", (ten,))
    ket_noi.execute("UPDATE bo_dem SET gia_tri = gia_tri + 1 WHERE ten = ?", (ten,))
    so = ket_noi.execute("SELECT gia_tri FROM bo_dem WHERE ten = ?", (ten,)).fetchone()["gia_tri"]
    return f"TH{ngay}-{so:04d}"


def _chuan_hoa_ngay_gio(chuoi):
    chuoi = (chuoi or "").strip().replace("T", " ")
    if not chuoi:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for kieu in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(chuoi, kieu).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass
    raise ValueError("Ngày giờ không hợp lệ.")


def _kho_mac_dinh(ket_noi):
    return ket_noi.execute("SELECT id FROM kho WHERE la_mac_dinh = 1").fetchone()["id"]


# ----------------------------------------------------------------------------------------------------------------
# Đọc hóa đơn gốc: các dòng có thể trả
# ----------------------------------------------------------------------------------------------------------------

def _da_tra_theo_san_pham(ket_noi, loai, phieu_goc_id, tru_phieu_tra_id=None):
    """{id sản phẩm: số lượng đã trả (đơn vị chính)} của các phiếu trả còn hiệu lực gắn với hóa đơn."""
    cot = "phieu_ban_id" if loai == "da_ban" else "phieu_nhap_id"
    return {
        d["san_pham_id"]: d["so"] for d in ket_noi.execute(
            f"""SELECT c.san_pham_id, SUM(c.so_luong * c.he_so_quy_doi) AS so
                FROM chi_tiet_phieu_tra_hang c JOIN phieu_tra_hang p ON p.id = c.phieu_tra_hang_id
                WHERE p.loai = ? AND p.{cot} = ? AND p.trang_thai = 'hoan_thanh' AND p.id IS NOT ?
                GROUP BY c.san_pham_id""", (loai, phieu_goc_id, tru_phieu_tra_id))
    }


def doc_hoa_don(ket_noi, loai, phieu_goc_id, tru_phieu_tra_id=None):
    """Hóa đơn gốc để trả hàng: thông tin phiếu và các dòng kèm số đã trả, số còn trả được (theo đơn vị của dòng)
    và đơn giá thực tế (sau chiết khấu dòng) để làm đơn giá trả mặc định. Phiếu phải đã hoàn thành."""
    da_tra = _da_tra_theo_san_pham(ket_noi, loai, phieu_goc_id, tru_phieu_tra_id)
    cac_dong = []
    if loai == "da_ban":
        phieu = ket_noi.execute(
            """SELECT p.id, p.ma_phieu, p.ngay_gio, p.trang_thai, p.khach_hang_id AS doi_tac_id, p.kho_id,
                      d.ten_doi_tac FROM phieu_ban p LEFT JOIN doi_tac d ON d.id = p.khach_hang_id WHERE p.id = ?""",
            (phieu_goc_id,)).fetchone()
        if phieu is None:
            raise ValueError("Không tìm thấy phiếu bán.")
        mac_dinh = _kho_mac_dinh(ket_noi)
        for d in ket_noi.execute("SELECT * FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ? ORDER BY thu_tu", (phieu_goc_id,)):
            cac_dong.append({
                "san_pham_id": d["san_pham_id"], "ma_san_pham": d["ma_san_pham"], "ten_san_pham": d["ten_san_pham"],
                "ten_don_vi": d["ten_don_vi"], "he_so_quy_doi": d["he_so_quy_doi"], "so_luong_goc": d["so_luong"],
                "don_gia": round(d["thanh_tien"] / d["so_luong"], 2),
                "kho_id": d["kho_id"] or phieu["kho_id"] or mac_dinh,
            })
    else:
        phieu = ket_noi.execute(
            """SELECT p.id, p.ma_phieu, p.ngay_gio, p.trang_thai, p.nha_cung_cap_id AS doi_tac_id, p.kho_id,
                      d.ten_doi_tac FROM phieu_nhap p LEFT JOIN doi_tac d ON d.id = p.nha_cung_cap_id WHERE p.id = ?""",
            (phieu_goc_id,)).fetchone()
        if phieu is None:
            raise ValueError("Không tìm thấy phiếu nhập.")
        mac_dinh = _kho_mac_dinh(ket_noi)
        for d in ket_noi.execute(
            """SELECT c.*, s.ten_san_pham, (SELECT ma FROM ma_san_pham m WHERE m.san_pham_id = s.id ORDER BY m.rowid LIMIT 1) AS ma
               FROM chi_tiet_phieu_nhap c JOIN san_pham s ON s.id = c.san_pham_id WHERE c.phieu_nhap_id = ? ORDER BY c.id""",
            (phieu_goc_id,)
        ):
            gia = d["don_gia"] * (100 - d["chiet_khau_phan_tram"]) / 100
            cac_dong.append({
                "san_pham_id": d["san_pham_id"], "ma_san_pham": d["ma"] or "", "ten_san_pham": d["ten_san_pham"],
                "ten_don_vi": d["ten_don_vi"], "he_so_quy_doi": d["he_so_quy_doi"], "so_luong_goc": d["so_luong"],
                "don_gia": round(gia, 2), "kho_id": phieu["kho_id"] or mac_dinh,
            })
    if phieu["trang_thai"] != "hoan_thanh":
        raise ValueError(f"Phiếu {phieu['ma_phieu']} chưa hoàn thành nên chưa trả hàng được.")
    for d in cac_dong:
        # Số đã trả tính theo đơn vị chính; đổi về đơn vị của dòng để hiện cho dễ đọc
        d["da_tra"] = round(da_tra.get(d["san_pham_id"], 0) / d["he_so_quy_doi"], 6)
        d["con_tra_duoc"] = round(max(0, d["so_luong_goc"] - d["da_tra"]), 6)
    return {
        "id": phieu["id"], "ma_phieu": phieu["ma_phieu"], "ngay_gio": phieu["ngay_gio"], "doi_tac_id": phieu["doi_tac_id"],
        "ten_doi_tac": phieu["ten_doi_tac"] or ("Khách lẻ" if loai == "da_ban" else ""), "kho_id": phieu["kho_id"] or mac_dinh,
        "cac_dong": cac_dong,
    }


def danh_sach_hoa_don(ket_noi, loai, tu_khoa=""):
    """Các hóa đơn đã hoàn thành để chọn khi trả hàng theo hóa đơn, mới nhất trước (lọc theo mã phiếu hoặc tên đối tác)."""
    tu_khoa = (tu_khoa or "").strip().lower()
    if loai == "da_ban":
        cau = """SELECT p.id, p.ma_phieu, p.ngay_gio, d.ten_doi_tac,
                        (SELECT COALESCE(SUM(c.thanh_tien), 0) FROM chi_tiet_phieu_ban c WHERE c.phieu_ban_id = p.id) AS tong
                 FROM phieu_ban p LEFT JOIN doi_tac d ON d.id = p.khach_hang_id WHERE p.trang_thai = 'hoan_thanh'
                 ORDER BY p.ngay_gio DESC, p.id DESC"""
    else:
        cau = """SELECT p.id, p.ma_phieu, p.ngay_gio, d.ten_doi_tac,
                        (SELECT COALESCE(SUM(c.so_luong * c.don_gia * (100 - c.chiet_khau_phan_tram) / 100), 0)
                         FROM chi_tiet_phieu_nhap c WHERE c.phieu_nhap_id = p.id) AS tong
                 FROM phieu_nhap p LEFT JOIN doi_tac d ON d.id = p.nha_cung_cap_id WHERE p.trang_thai = 'hoan_thanh'
                 ORDER BY p.ngay_gio DESC, p.id DESC"""
    ket_qua = []
    for d in ket_noi.execute(cau):
        ten = d["ten_doi_tac"] or ("Khách lẻ" if loai == "da_ban" else "")
        if tu_khoa and tu_khoa not in d["ma_phieu"].lower() and tu_khoa not in ten.lower():
            continue
        ket_qua.append({"id": d["id"], "ma_phieu": d["ma_phieu"], "ngay_gio": d["ngay_gio"], "ten_doi_tac": ten, "tong": round(d["tong"])})
    return ket_qua[:200]


def tim_san_pham(ket_noi, loai, tu_khoa="", kho_id=None):
    """Danh sách sản phẩm để trả hàng không theo hóa đơn, mỗi sản phẩm kèm các đơn vị và đơn giá mặc định:
    trả hàng đã bán: giá trong bảng giá bán lẻ mặc định; trả hàng đã nhập: giá nhập gần nhất, chưa có thì giá vốn."""
    from nghiep_vu.gia_von import tinh_gia_von_kho, goi_y_nhap_gan_nhat
    kho_id = kho_id or _kho_mac_dinh(ket_noi)
    tu_khoa = (tu_khoa or "").strip().lower()
    ma = {}
    for d in ket_noi.execute("SELECT san_pham_id, ma FROM ma_san_pham ORDER BY rowid"):
        ma.setdefault(d["san_pham_id"], []).append(d["ma"])
    dvq = {}
    for d in ket_noi.execute("SELECT san_pham_id, ten_don_vi, he_so_quy_doi, ma_don_vi FROM don_vi_chuyen_doi ORDER BY rowid"):
        dvq.setdefault(d["san_pham_id"], []).append(d)
    if loai == "da_ban":
        bang = ket_noi.execute("SELECT id FROM bang_gia WHERE ma_mac_dinh = 'ban_le'").fetchone()
        gia = {(d["san_pham_id"], d["ten_don_vi"]): d["gia"] for d in ket_noi.execute(
            "SELECT san_pham_id, ten_don_vi, gia FROM bang_gia_dong WHERE bang_gia_id = ?", (bang["id"],))} if bang else {}
        goi_y, von = {}, {}
    else:
        gia = {}
        goi_y = goi_y_nhap_gan_nhat(ket_noi, kho_id)
        von = tinh_gia_von_kho(ket_noi, kho_id)
    ket_qua = []
    for sp in ket_noi.execute("SELECT id, ten_san_pham, don_vi_tinh_chinh FROM san_pham ORDER BY ten_san_pham COLLATE NOCASE"):
        cac_ma = ma.get(sp["id"], []) + [d["ma_don_vi"] for d in dvq.get(sp["id"], []) if d["ma_don_vi"]]
        if tu_khoa and tu_khoa not in sp["ten_san_pham"].lower() and not any(tu_khoa in m.lower() for m in cac_ma):
            continue
        cac_don_vi = [{"ten_don_vi": sp["don_vi_tinh_chinh"], "he_so_quy_doi": 1}]
        cac_don_vi += [{"ten_don_vi": d["ten_don_vi"], "he_so_quy_doi": d["he_so_quy_doi"]} for d in dvq.get(sp["id"], [])]
        for dv in cac_don_vi:
            if loai == "da_ban":
                g = gia.get((sp["id"], "" if dv["he_so_quy_doi"] == 1 else dv["ten_don_vi"]))
            else:
                g1 = (goi_y.get(sp["id"]) or {}).get("gia_sau_chiet_khau", von.get(sp["id"]))
                g = None if g1 is None else round(g1 * dv["he_so_quy_doi"], 2)
            dv["don_gia"] = g if g is not None else 0
        ket_qua.append({"san_pham_id": sp["id"], "ma_san_pham": (cac_ma or [""])[0], "ten_san_pham": sp["ten_san_pham"],
                        "cac_don_vi": cac_don_vi})
    return ket_qua[:300]


# ----------------------------------------------------------------------------------------------------------------
# Kiểm tra và lưu
# ----------------------------------------------------------------------------------------------------------------

def _chot_phieu(ket_noi, phieu, phieu_tra_id=None):
    """Kiểm tra phiếu và chuẩn bị dữ liệu lưu. Trả về dict: ngay_gio, kho_id, doi_tac_id, cac_dong (đầy đủ ảnh chụp), tong_tien."""
    from nghiep_vu.phieu_nhap import kiem_tra_kho_nhan_hang
    if phieu.loai not in TEN_LOAI:
        raise ValueError("Loại phiếu trả hàng không hợp lệ.")
    if not phieu.cac_dong:
        raise ValueError("Hãy chọn ít nhất một dòng hàng để trả.")
    ngay_gio = _chuan_hoa_ngay_gio(phieu.ngay_gio)
    goc_id = phieu.phieu_ban_id if phieu.loai == "da_ban" else phieu.phieu_nhap_id
    if phieu.loai == "da_ban" and phieu.phieu_nhap_id or phieu.loai == "da_nhap" and phieu.phieu_ban_id:
        raise ValueError("Hóa đơn không đúng loại phiếu trả hàng.")

    cac_dong, da_thay = [], set()
    if goc_id is not None:
        hd = doc_hoa_don(ket_noi, phieu.loai, goc_id, phieu_tra_id)
        theo_sp = {d["san_pham_id"]: d for d in hd["cac_dong"]}
        doi_tac_id, kho_phieu = hd["doi_tac_id"], hd["kho_id"]
        for d in phieu.cac_dong:
            g = theo_sp.get(d.san_pham_id)
            if g is None:
                raise ValueError("Có dòng hàng không thuộc hóa đơn " + hd["ma_phieu"] + ".")
            so_luong = _so(d.so_luong, "Số lượng trả")
            if so_luong <= 0:
                raise ValueError(f"Số lượng trả của {g['ten_san_pham']} phải lớn hơn 0.")
            if so_luong > g["con_tra_duoc"] + 1e-9:
                raise ValueError(f"{g['ten_san_pham']}: chỉ còn trả được tối đa {g['con_tra_duoc']:g} {g['ten_don_vi']} "
                                 f"(hóa đơn {hd['ma_phieu']} có {g['so_luong_goc']:g}, đã trả {g['da_tra']:g}).")
            cac_dong.append((g, so_luong, _so(d.don_gia, "Đơn giá trả"), g["kho_id"]))
    else:
        doi_tac_id = phieu.doi_tac_id
        if doi_tac_id is not None and ket_noi.execute("SELECT 1 FROM doi_tac WHERE id = ?", (doi_tac_id,)).fetchone() is None:
            raise ValueError("Không tìm thấy đối tác đã chọn.")
        kho_phieu = kiem_tra_kho_nhan_hang(ket_noi, phieu.kho_id)
        for d in phieu.cac_dong:
            sp = ket_noi.execute("SELECT id, ten_san_pham, don_vi_tinh_chinh FROM san_pham WHERE id = ?", (d.san_pham_id,)).fetchone()
            if sp is None:
                raise ValueError("Không tìm thấy sản phẩm đã chọn.")
            ten_dv = (d.ten_don_vi or "").strip() or sp["don_vi_tinh_chinh"]
            if ten_dv == sp["don_vi_tinh_chinh"]:
                he_so = 1
            else:
                dv = ket_noi.execute("SELECT he_so_quy_doi FROM don_vi_chuyen_doi WHERE san_pham_id = ? AND ten_don_vi = ?",
                                     (sp["id"], ten_dv)).fetchone()
                if dv is None:
                    raise ValueError(f"{sp['ten_san_pham']} không có đơn vị {ten_dv}.")
                he_so = dv["he_so_quy_doi"]
            so_luong = _so(d.so_luong, "Số lượng trả")
            if so_luong <= 0:
                raise ValueError(f"Số lượng trả của {sp['ten_san_pham']} phải lớn hơn 0.")
            ma = ket_noi.execute("SELECT ma FROM ma_san_pham WHERE san_pham_id = ? ORDER BY rowid LIMIT 1", (sp["id"],)).fetchone()
            cac_dong.append(({"san_pham_id": sp["id"], "ma_san_pham": ma["ma"] if ma else "", "ten_san_pham": sp["ten_san_pham"],
                              "ten_don_vi": ten_dv, "he_so_quy_doi": he_so},
                             so_luong, _so(d.don_gia, "Đơn giá trả"), kho_phieu))

    ket_qua_dong, tong = [], 0
    for g, so_luong, don_gia, kho_dong in cac_dong:
        if g["san_pham_id"] in da_thay:
            raise ValueError(f"Sản phẩm {g['ten_san_pham']} bị lặp nhiều dòng.")
        da_thay.add(g["san_pham_id"])
        if don_gia < 0:
            raise ValueError(f"Đơn giá trả của {g['ten_san_pham']} không được âm.")
        thanh_tien = round(so_luong * don_gia)
        tong += thanh_tien
        ket_qua_dong.append({**{k: g[k] for k in ("san_pham_id", "ma_san_pham", "ten_san_pham", "ten_don_vi", "he_so_quy_doi")},
                             "so_luong": so_luong, "don_gia": don_gia, "thanh_tien": thanh_tien, "kho_id": kho_dong})
    return {"ngay_gio": ngay_gio, "kho_id": kho_phieu, "doi_tac_id": doi_tac_id, "cac_dong": ket_qua_dong, "tong_tien": tong,
            "goc_id": goc_id}


def _ghi_dong(ket_noi, phieu_tra_id, cac_dong):
    for d in cac_dong:
        ket_noi.execute(
            """INSERT INTO chi_tiet_phieu_tra_hang (phieu_tra_hang_id, san_pham_id, ma_san_pham, ten_san_pham, ten_don_vi,
                   he_so_quy_doi, so_luong, don_gia, thanh_tien, kho_id) VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (phieu_tra_id, d["san_pham_id"], d["ma_san_pham"], d["ten_san_pham"], d["ten_don_vi"], d["he_so_quy_doi"],
             d["so_luong"], d["don_gia"], d["thanh_tien"], d["kho_id"]))


def doc_phieu(ket_noi, phieu_id):
    """Một phiếu trả hàng (kèm dòng hàng) dạng dict; không có thì None."""
    p = ket_noi.execute(
        """SELECT t.*, d.ten_doi_tac, k.ten_kho, pb.ma_phieu AS ma_phieu_ban, pn.ma_phieu AS ma_phieu_nhap
           FROM phieu_tra_hang t LEFT JOIN doi_tac d ON d.id = t.doi_tac_id LEFT JOIN kho k ON k.id = t.kho_id
                LEFT JOIN phieu_ban pb ON pb.id = t.phieu_ban_id LEFT JOIN phieu_nhap pn ON pn.id = t.phieu_nhap_id
           WHERE t.id = ?""", (phieu_id,)).fetchone()
    if p is None:
        return None
    goc_id = p["phieu_ban_id"] if p["loai"] == "da_ban" else p["phieu_nhap_id"]
    ma_goc = p["ma_phieu_ban"] if p["loai"] == "da_ban" else p["ma_phieu_nhap"]
    ket_qua = {
        "id": p["id"], "ma_phieu": p["ma_phieu"], "loai": p["loai"], "ten_loai": TEN_LOAI[p["loai"]], "ngay_gio": p["ngay_gio"],
        "trang_thai": p["trang_thai"], "ten_trang_thai": TRANG_THAI[p["trang_thai"]],
        "phieu_ban_id": p["phieu_ban_id"], "phieu_nhap_id": p["phieu_nhap_id"], "phieu_goc_id": goc_id,
        "ma_phieu_goc": ma_goc or "", "doi_tac_id": p["doi_tac_id"],
        "ten_doi_tac": p["ten_doi_tac"] or ("Khách lẻ" if p["loai"] == "da_ban" and p["phieu_ban_id"] else ""),
        "kho_id": p["kho_id"], "ten_kho": p["ten_kho"] or "", "ghi_chu": p["ghi_chu"], "tong_tien": p["tong_tien"],
        "cac_dong": [dict(d) for d in ket_noi.execute(
            "SELECT * FROM chi_tiet_phieu_tra_hang WHERE phieu_tra_hang_id = ? ORDER BY id", (phieu_id,))],
    }
    # Phần phải hoàn lại cho khách / nhà cung cấp: trả nhiều hơn số còn nợ của hóa đơn
    ket_qua["hoan_lai"] = 0
    if goc_id is not None and p["trang_thai"] == "hoan_thanh":
        if p["loai"] == "da_ban":
            tong = ket_noi.execute("SELECT COALESCE(SUM(thanh_tien),0) AS t FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ?", (goc_id,)).fetchone()["t"]
            da = ket_noi.execute("SELECT COALESCE(SUM(gia_tri + giam_tru),0) AS t FROM phieu_thu WHERE phieu_ban_id = ? AND trang_thai = 'hoan_thanh'", (goc_id,)).fetchone()["t"]
            ck = ket_noi.execute("SELECT chiet_khau_kieu, chiet_khau_gia_tri FROM phieu_ban WHERE id = ?", (goc_id,)).fetchone()
            from nghiep_vu.phieu_ban import tinh_chiet_khau_hoa_don
            tong = int(round(tong)) - tinh_chiet_khau_hoa_don(int(round(tong)), ck["chiet_khau_kieu"], ck["chiet_khau_gia_tri"])
        else:
            from nghiep_vu.phieu_nhap import doc_phieu as doc_phieu_nhap
            tong = doc_phieu_nhap(ket_noi, goc_id).thanh_tien()
            da = ket_noi.execute("SELECT COALESCE(SUM(gia_tri + giam_tru),0) AS t FROM phieu_chi WHERE phieu_nhap_id = ? AND trang_thai = 'hoan_thanh'", (goc_id,)).fetchone()["t"]
        ket_qua["hoan_lai"] = round(max(0, da + tong_tra_hang(ket_noi, p["loai"], goc_id) - tong))
    return ket_qua


def tim_kiem(ket_noi, loai, tu_khoa="", trang_thai=""):
    tu_khoa = (tu_khoa or "").strip().lower()
    ket_qua = []
    for d in ket_noi.execute("SELECT id FROM phieu_tra_hang WHERE loai = ? ORDER BY ngay_gio DESC, id DESC", (loai,)).fetchall():
        p = doc_phieu(ket_noi, d["id"])
        if trang_thai and p["trang_thai"] != trang_thai:
            continue
        if tu_khoa and tu_khoa not in f"{p['ma_phieu']} {p['ma_phieu_goc']} {p['ten_doi_tac']} {p['ghi_chu']}".lower():
            continue
        p["so_dong"] = len(p["cac_dong"])
        ket_qua.append(p)
    return ket_qua


def them_phieu(phieu, thoi_diem=None):
    ket_noi = mo_ket_noi()
    try:
        c = _chot_phieu(ket_noi, phieu)
        ma = tao_ma_phieu(ket_noi, thoi_diem or datetime.now())
        cot_ban = phieu.phieu_ban_id if phieu.loai == "da_ban" else None
        cot_nhap = phieu.phieu_nhap_id if phieu.loai == "da_nhap" else None
        con = ket_noi.execute(
            """INSERT INTO phieu_tra_hang (ma_phieu, loai, ngay_gio, trang_thai, phieu_ban_id, phieu_nhap_id, doi_tac_id, kho_id,
                   ghi_chu, tong_tien) VALUES (?, ?, ?, 'hoan_thanh', ?, ?, ?, ?, ?, ?)""",
            (ma, phieu.loai, c["ngay_gio"], cot_ban, cot_nhap, c["doi_tac_id"], c["kho_id"], (phieu.ghi_chu or "").strip(), c["tong_tien"]))
        _ghi_dong(ket_noi, con.lastrowid, c["cac_dong"])
        ket_noi.commit()
        return doc_phieu(ket_noi, con.lastrowid)
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def sua_phieu(phieu_id, phieu):
    """Sửa phiếu trả hàng đang Hoàn thành (thay toàn bộ dòng hàng). Đã hủy thì chỉ xem."""
    ket_noi = mo_ket_noi()
    try:
        cu = doc_phieu(ket_noi, phieu_id)
        if cu is None:
            raise ValueError("Không tìm thấy phiếu trả hàng.")
        if cu["trang_thai"] == "da_huy":
            raise ValueError(f"Phiếu {cu['ma_phieu']} đã hủy nên không sửa được.")
        # Không đổi loại và hóa đơn gốc khi sửa
        phieu.loai = cu["loai"]
        phieu.phieu_ban_id, phieu.phieu_nhap_id = cu["phieu_ban_id"], cu["phieu_nhap_id"]
        c = _chot_phieu(ket_noi, phieu, phieu_id)
        ket_noi.execute(
            "UPDATE phieu_tra_hang SET ngay_gio = ?, doi_tac_id = ?, kho_id = ?, ghi_chu = ?, tong_tien = ? WHERE id = ?",
            (c["ngay_gio"], c["doi_tac_id"], c["kho_id"], (phieu.ghi_chu or "").strip(), c["tong_tien"], phieu_id))
        ket_noi.execute("DELETE FROM chi_tiet_phieu_tra_hang WHERE phieu_tra_hang_id = ?", (phieu_id,))
        _ghi_dong(ket_noi, phieu_id, c["cac_dong"])
        ket_noi.commit()
        return doc_phieu(ket_noi, phieu_id)
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def xoa_phieu(phieu_id):
    """"Xóa": phiếu đang Hoàn thành thì Hủy (tồn kho trả lại, trừ vào công nợ bỏ đi); phiếu đã hủy thì xóa hẳn.
    Trả về (phiếu, da_xoa_han)."""
    ket_noi = mo_ket_noi()
    try:
        p = doc_phieu(ket_noi, phieu_id)
        if p is None:
            raise ValueError("Không tìm thấy phiếu trả hàng.")
        if p["trang_thai"] == "hoan_thanh":
            ket_noi.execute("UPDATE phieu_tra_hang SET trang_thai = 'da_huy' WHERE id = ?", (phieu_id,))
            da_xoa = False
        else:
            ket_noi.execute("DELETE FROM chi_tiet_phieu_tra_hang WHERE phieu_tra_hang_id = ?", (phieu_id,))
            ket_noi.execute("DELETE FROM phieu_tra_hang WHERE id = ?", (phieu_id,))
            da_xoa = True
        ket_noi.commit()
        return p, da_xoa
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()

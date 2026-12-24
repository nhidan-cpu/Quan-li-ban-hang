"""Kiểm kê kho và lịch sử (thẻ kho) của hàng hóa.
- Phiếu kiểm kê KKddmmyy-xxxx của MỘT kho: liệt kê sản phẩm của kho kèm tồn sổ sách, người dùng nhập số lượng thực tế đếm được.
  Lưu nháp (trạng thái "nhap") thì chưa làm đổi tồn. "Cân bằng kho" (trạng thái "da_can_bang") ghi lại tồn sổ sách và chênh lệch
  (thực tế - sổ sách) tại lúc cân bằng; chênh lệch được cộng vào tồn kho nên tồn sổ sách = số thực tế đúng lúc đó.
  Dòng nào để trống số thực tế thì không kiểm kê. Phiếu đã cân bằng hủy được (tồn tính lại, như chưa kiểm kê).
- Thẻ kho: lịch sử mọi lần làm đổi tồn của một sản phẩm (nhập, bán, trả hàng, kiểm kê) theo thời gian, kèm tồn sau mỗi lần.
  Cộng đúng bằng số tồn của ton_kho.py."""
import math
from datetime import datetime

from nghiep_vu.co_so_du_lieu import mo_ket_noi
from nghiep_vu.ton_kho import tinh_ton_kho

TRANG_THAI = {"nhap": "Nháp", "da_can_bang": "Đã cân bằng kho", "da_huy": "Đã hủy"}


def tao_ma_phieu(ket_noi, thoi_diem):
    """Mã KKddmmyy-xxxx, số xxxx đếm lại từ 0001 mỗi ngày và chỉ tăng."""
    ngay = thoi_diem.strftime("%d%m%y")
    ten = "kk_" + ngay
    ket_noi.execute("INSERT OR IGNORE INTO bo_dem (ten, gia_tri) VALUES (?, 0)", (ten,))
    ket_noi.execute("UPDATE bo_dem SET gia_tri = gia_tri + 1 WHERE ten = ?", (ten,))
    so = ket_noi.execute("SELECT gia_tri FROM bo_dem WHERE ten = ?", (ten,)).fetchone()["gia_tri"]
    return f"KK{ngay}-{so:04d}"


def _ngay_gio(chuoi):
    chuoi = (chuoi or "").strip().replace("T", " ")
    if not chuoi:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for kieu in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(chuoi, kieu).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass
    raise ValueError("Ngày giờ không hợp lệ.")


def san_pham_cua_kho(ket_noi, kho_id):
    """Sản phẩm để kiểm kê một kho: sản phẩm thuộc kho hoặc đang có tồn khác 0 ở kho đó, kèm tồn sổ sách hiện tại."""
    from nghiep_vu.gia_von import tinh_gia_von_kho
    ton = tinh_ton_kho(ket_noi, kho_id)
    von = tinh_gia_von_kho(ket_noi, kho_id)
    ids = {d["san_pham_id"] for d in ket_noi.execute("SELECT san_pham_id FROM kho_san_pham WHERE kho_id = ?", (kho_id,))}
    ids |= {i for i, t in ton.items() if abs(t) > 1e-9}
    ket_qua = []
    for d in ket_noi.execute(
        """SELECT s.id, s.ten_san_pham, s.don_vi_tinh_chinh,
                  (SELECT ma FROM ma_san_pham m WHERE m.san_pham_id = s.id ORDER BY m.rowid LIMIT 1) AS ma
           FROM san_pham s ORDER BY s.ten_san_pham COLLATE NOCASE"""
    ):
        if d["id"] in ids:
            ket_qua.append({"san_pham_id": d["id"], "ma_san_pham": d["ma"] or "", "ten_san_pham": d["ten_san_pham"],
                            "don_vi": d["don_vi_tinh_chinh"], "ton_so_sach": ton.get(d["id"], 0), "gia_von": von.get(d["id"])})
    return ket_qua


def _so_thuc_te(gia_tri):
    if gia_tri is None or (isinstance(gia_tri, str) and gia_tri.strip() == ""):
        return None
    try:
        so = float(gia_tri)
    except (TypeError, ValueError):
        raise ValueError("Số lượng thực tế phải là một số.")
    if math.isnan(so) or math.isinf(so) or so < 0:
        raise ValueError("Số lượng thực tế không được âm.")
    return so


def doc_phieu(ket_noi, phieu_id):
    p = ket_noi.execute(
        "SELECT k.*, kho.ten_kho FROM phieu_kiem_ke k JOIN kho ON kho.id = k.kho_id WHERE k.id = ?", (phieu_id,)).fetchone()
    if p is None:
        return None
    from nghiep_vu.gia_von import tinh_gia_von_kho
    nhap = p["trang_thai"] == "nhap"
    ton_nay = tinh_ton_kho(ket_noi, p["kho_id"]) if nhap else {}
    von = tinh_gia_von_kho(ket_noi, p["kho_id"])
    cac_dong, tong_lech, tong_gia_tri = [], 0, 0
    for d in ket_noi.execute("SELECT * FROM chi_tiet_phieu_kiem_ke WHERE phieu_kiem_ke_id = ? ORDER BY id", (phieu_id,)):
        so_sach = ton_nay.get(d["san_pham_id"], 0) if nhap else d["ton_so_sach"]
        thuc = d["ton_thuc_te"]
        lech = None if thuc is None else round(thuc - so_sach, 6)
        gia_tri = None if lech is None else round(lech * (von.get(d["san_pham_id"]) or 0))
        if lech is not None:
            tong_lech += lech
            tong_gia_tri += gia_tri
        cac_dong.append({"san_pham_id": d["san_pham_id"], "ma_san_pham": d["ma_san_pham"], "ten_san_pham": d["ten_san_pham"],
                         "don_vi": d["don_vi"], "ton_so_sach": round(so_sach, 6), "ton_thuc_te": thuc, "chenh_lech": lech,
                         "gia_tri_lech": gia_tri})
    return {"id": p["id"], "ma_phieu": p["ma_phieu"], "ngay_gio": p["ngay_gio"], "kho_id": p["kho_id"], "ten_kho": p["ten_kho"],
            "trang_thai": p["trang_thai"], "ten_trang_thai": TRANG_THAI[p["trang_thai"]], "ghi_chu": p["ghi_chu"],
            "ngay_gio_can_bang": p["ngay_gio_can_bang"], "cac_dong": cac_dong,
            "so_dong": len(cac_dong), "so_dong_kiem": sum(1 for d in cac_dong if d["ton_thuc_te"] is not None),
            "so_dong_lech": sum(1 for d in cac_dong if d["chenh_lech"]), "tong_lech": round(tong_lech, 6), "tong_gia_tri_lech": tong_gia_tri}


def tim_kiem(ket_noi, tu_khoa="", trang_thai=""):
    tu_khoa = (tu_khoa or "").strip().lower()
    ket_qua = []
    for d in ket_noi.execute("SELECT id FROM phieu_kiem_ke ORDER BY ngay_gio DESC, id DESC").fetchall():
        p = doc_phieu(ket_noi, d["id"])
        if trang_thai and p["trang_thai"] != trang_thai:
            continue
        if tu_khoa and tu_khoa not in f"{p['ma_phieu']} {p['ten_kho']} {p['ghi_chu']}".lower():
            continue
        ket_qua.append(p)
    return ket_qua


def _ghi_dong(ket_noi, phieu_id, cac_dong):
    """cac_dong: danh sách {san_pham_id, ton_thuc_te}. Lưu kèm mã, tên, đơn vị lúc kiểm kê."""
    da_thay = set()
    for d in cac_dong:
        sp = ket_noi.execute(
            """SELECT s.id, s.ten_san_pham, s.don_vi_tinh_chinh,
                      (SELECT ma FROM ma_san_pham m WHERE m.san_pham_id = s.id ORDER BY m.rowid LIMIT 1) AS ma
               FROM san_pham s WHERE s.id = ?""", (d["san_pham_id"],)).fetchone()
        if sp is None:
            raise ValueError("Có dòng chưa chọn sản phẩm hoặc sản phẩm không còn.")
        if sp["id"] in da_thay:
            raise ValueError(f"Sản phẩm {sp['ten_san_pham']} bị lặp nhiều dòng.")
        da_thay.add(sp["id"])
        ket_noi.execute(
            """INSERT INTO chi_tiet_phieu_kiem_ke (phieu_kiem_ke_id, san_pham_id, ma_san_pham, ten_san_pham, don_vi, ton_so_sach, ton_thuc_te)
               VALUES (?, ?, ?, ?, ?, 0, ?)""",
            (phieu_id, sp["id"], sp["ma"] or "", sp["ten_san_pham"], sp["don_vi_tinh_chinh"], _so_thuc_te(d.get("ton_thuc_te"))))


def _can_bang(ket_noi, phieu_id, kho_id):
    """Chốt tồn sổ sách tại lúc này cho từng dòng đã kiểm, rồi chuyển phiếu sang Đã cân bằng kho."""
    dong = ket_noi.execute("SELECT COUNT(*) AS so FROM chi_tiet_phieu_kiem_ke WHERE phieu_kiem_ke_id = ? AND ton_thuc_te IS NOT NULL",
                           (phieu_id,)).fetchone()["so"]
    if dong == 0:
        raise ValueError("Chưa có sản phẩm nào được nhập số lượng thực tế nên chưa cân bằng kho được.")
    ton = tinh_ton_kho(ket_noi, kho_id)
    for d in ket_noi.execute("SELECT id, san_pham_id, ton_thuc_te FROM chi_tiet_phieu_kiem_ke WHERE phieu_kiem_ke_id = ?", (phieu_id,)).fetchall():
        if d["ton_thuc_te"] is None:
            ket_noi.execute("UPDATE chi_tiet_phieu_kiem_ke SET ton_so_sach = ?, chenh_lech = 0 WHERE id = ?", (ton.get(d["san_pham_id"], 0), d["id"]))
        else:
            so_sach = ton.get(d["san_pham_id"], 0)
            ket_noi.execute("UPDATE chi_tiet_phieu_kiem_ke SET ton_so_sach = ?, chenh_lech = ? WHERE id = ?",
                            (so_sach, round(d["ton_thuc_te"] - so_sach, 6), d["id"]))
    ket_noi.execute("UPDATE phieu_kiem_ke SET trang_thai = 'da_can_bang', ngay_gio_can_bang = ? WHERE id = ?",
                    (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), phieu_id))


def them_phieu(kho_id, cac_dong, ngay_gio="", ghi_chu="", can_bang=False, thoi_diem=None):
    from nghiep_vu.phieu_nhap import kiem_tra_kho_nhan_hang
    ket_noi = mo_ket_noi()
    try:
        kho_id = kiem_tra_kho_nhan_hang(ket_noi, kho_id)
        if not cac_dong:
            raise ValueError("Phiếu kiểm kê chưa có sản phẩm nào.")
        ma = tao_ma_phieu(ket_noi, thoi_diem or datetime.now())
        con = ket_noi.execute("INSERT INTO phieu_kiem_ke (ma_phieu, ngay_gio, kho_id, trang_thai, ghi_chu) VALUES (?, ?, ?, 'nhap', ?)",
                              (ma, _ngay_gio(ngay_gio), kho_id, (ghi_chu or "").strip()))
        _ghi_dong(ket_noi, con.lastrowid, cac_dong)
        if can_bang:
            _can_bang(ket_noi, con.lastrowid, kho_id)
        ket_noi.commit()
        return doc_phieu(ket_noi, con.lastrowid)
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def sua_phieu(phieu_id, cac_dong, ngay_gio="", ghi_chu="", can_bang=False):
    """Sửa phiếu nháp (thay toàn bộ dòng); can_bang=True thì sửa xong cân bằng kho luôn."""
    ket_noi = mo_ket_noi()
    try:
        cu = doc_phieu(ket_noi, phieu_id)
        if cu is None:
            raise ValueError("Không tìm thấy phiếu kiểm kê.")
        if cu["trang_thai"] != "nhap":
            raise ValueError(f"Phiếu {cu['ma_phieu']} đã {'hủy' if cu['trang_thai'] == 'da_huy' else 'cân bằng kho'} nên không sửa được.")
        if not cac_dong:
            raise ValueError("Phiếu kiểm kê chưa có sản phẩm nào.")
        ket_noi.execute("UPDATE phieu_kiem_ke SET ngay_gio = ?, ghi_chu = ? WHERE id = ?",
                        (_ngay_gio(ngay_gio) if ngay_gio else cu["ngay_gio"], (ghi_chu or "").strip(), phieu_id))
        ket_noi.execute("DELETE FROM chi_tiet_phieu_kiem_ke WHERE phieu_kiem_ke_id = ?", (phieu_id,))
        _ghi_dong(ket_noi, phieu_id, cac_dong)
        if can_bang:
            _can_bang(ket_noi, phieu_id, cu["kho_id"])
        ket_noi.commit()
        return doc_phieu(ket_noi, phieu_id)
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


def xoa_phieu(phieu_id):
    """Phiếu nháp / đã hủy: xóa hẳn. Phiếu đã cân bằng: hủy (tồn kho tính lại như chưa kiểm kê). Trả về (phiếu, da_xoa_han)."""
    ket_noi = mo_ket_noi()
    try:
        p = doc_phieu(ket_noi, phieu_id)
        if p is None:
            raise ValueError("Không tìm thấy phiếu kiểm kê.")
        if p["trang_thai"] == "da_can_bang":
            ket_noi.execute("UPDATE phieu_kiem_ke SET trang_thai = 'da_huy' WHERE id = ?", (phieu_id,))
            da_xoa = False
        else:
            ket_noi.execute("DELETE FROM chi_tiet_phieu_kiem_ke WHERE phieu_kiem_ke_id = ?", (phieu_id,))
            ket_noi.execute("DELETE FROM phieu_kiem_ke WHERE id = ?", (phieu_id,))
            da_xoa = True
        ket_noi.commit()
        return p, da_xoa
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()


# ----------------------------------------------------------------------------------------------------------------
# Thẻ kho: lịch sử làm đổi tồn của một sản phẩm
# ----------------------------------------------------------------------------------------------------------------

def the_kho(ket_noi, san_pham_id, kho_id=None, tu_ngay="", den_ngay=""):
    """Lịch sử mọi lần làm đổi tồn của sản phẩm (đơn vị chính), cũ trước mới sau, kèm tồn sau mỗi lần.
    kho_id: chỉ tính kho này (None là mọi kho). tu_ngay / den_ngay (YYYY-MM-DD): chỉ hiện trong khoảng, phần trước
    tu_ngay gộp thành "tồn đầu kỳ". Trả về {ton_dau, cac_dong, ton_cuoi}."""
    sp = ket_noi.execute("SELECT id, ten_san_pham, don_vi_tinh_chinh FROM san_pham WHERE id = ?", (san_pham_id,)).fetchone()
    if sp is None:
        raise ValueError("Không tìm thấy sản phẩm.")
    su_kien = []   # (thời điểm, thứ tự, loại, mã phiếu, id phiếu, số lượng đổi)
    for d in ket_noi.execute(
        """SELECT p.id, p.ma_phieu, COALESCE(p.ngay_gio_hoan_thanh, p.ngay_gio) AS tg, SUM(c.so_luong * c.he_so_quy_doi) AS so
           FROM chi_tiet_phieu_nhap c JOIN phieu_nhap p ON p.id = c.phieu_nhap_id
           WHERE p.trang_thai = 'hoan_thanh' AND c.san_pham_id = ? AND (? IS NULL OR p.kho_id = ?) GROUP BY p.id""",
        (san_pham_id, kho_id, kho_id)):
        su_kien.append((d["tg"], 0, "nhap", d["ma_phieu"], d["id"], d["so"]))
    for d in ket_noi.execute(
        """SELECT p.id, p.ma_phieu, COALESCE(p.ngay_gio_hoan_thanh, p.ngay_gio) AS tg, SUM(c.so_luong * c.he_so_quy_doi) AS so
           FROM chi_tiet_phieu_ban c JOIN phieu_ban p ON p.id = c.phieu_ban_id
           WHERE p.trang_thai = 'hoan_thanh' AND c.san_pham_id = ? AND (? IS NULL OR COALESCE(c.kho_id, p.kho_id) = ?) GROUP BY p.id""",
        (san_pham_id, kho_id, kho_id)):
        su_kien.append((d["tg"], 1, "ban", d["ma_phieu"], d["id"], -d["so"]))
    for d in ket_noi.execute(
        """SELECT t.id, t.ma_phieu, t.loai, t.ngay_gio AS tg, SUM(c.so_luong * c.he_so_quy_doi) AS so
           FROM chi_tiet_phieu_tra_hang c JOIN phieu_tra_hang t ON t.id = c.phieu_tra_hang_id
           WHERE t.trang_thai = 'hoan_thanh' AND c.san_pham_id = ? AND (? IS NULL OR COALESCE(c.kho_id, t.kho_id) = ?) GROUP BY t.id""",
        (san_pham_id, kho_id, kho_id)):
        if d["loai"] == "da_ban":
            su_kien.append((d["tg"], 2, "tra_ban", d["ma_phieu"], d["id"], d["so"]))
        else:
            su_kien.append((d["tg"], 2, "tra_nhap", d["ma_phieu"], d["id"], -d["so"]))
    for d in ket_noi.execute(
        """SELECT k.id, k.ma_phieu, k.ngay_gio_can_bang AS tg, c.chenh_lech AS so
           FROM chi_tiet_phieu_kiem_ke c JOIN phieu_kiem_ke k ON k.id = c.phieu_kiem_ke_id
           WHERE k.trang_thai = 'da_can_bang' AND c.san_pham_id = ? AND (? IS NULL OR k.kho_id = ?)""",
        (san_pham_id, kho_id, kho_id)):
        if d["so"]:
            su_kien.append((d["tg"], 3, "kiem_ke", d["ma_phieu"], d["id"], d["so"]))
    su_kien.sort(key=lambda s: (s[0] or "", s[1], s[4]))
    ton, ton_dau, cac_dong = 0.0, 0.0, []
    tu_ngay, den_ngay = (tu_ngay or "").strip(), (den_ngay or "").strip()
    for tg, _, loai, ma, pid, so in su_kien:
        ton = round(ton + so, 6)
        ngay = (tg or "")[:10]
        if tu_ngay and ngay < tu_ngay:
            ton_dau = ton
            continue
        if den_ngay and ngay > den_ngay:
            continue
        cac_dong.append({"ngay_gio": tg, "loai": loai, "ten_loai": TEN_THAO_TAC[loai], "ma_phieu": ma, "phieu_id": pid,
                         "so_luong": round(so, 6), "ton_sau": ton})
    return {"san_pham_id": sp["id"], "ten_san_pham": sp["ten_san_pham"], "don_vi": sp["don_vi_tinh_chinh"],
            "ton_dau": round(ton_dau, 6), "cac_dong": cac_dong, "ton_cuoi": cac_dong[-1]["ton_sau"] if cac_dong else round(ton_dau, 6)}


TEN_THAO_TAC = {"nhap": "Nhập hàng", "ban": "Bán hàng", "tra_ban": "Khách trả hàng", "tra_nhap": "Trả hàng nhà cung cấp",
                "kiem_ke": "Kiểm kê"}

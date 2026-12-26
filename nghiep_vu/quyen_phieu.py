"""Quyền sửa / xóa và lịch sử sửa của phiếu nhập, phiếu bán, phiếu thu, phiếu chi (nối vào các API có sẵn).
 - Sửa (và hủy, mở lại, hoàn thành): người lập phiếu hoặc Admin. Phiếu chưa có người lập (phiếu cũ, phiếu hệ thống tự tạo): chỉ Admin.
 - Xóa: chỉ Admin (đã chặn ở phan_quyen.py). Xóa là xóa mềm: phiếu ẩn khỏi giao diện nhưng vẫn nằm trong cơ sở dữ liệu.
 - Mỗi lần sửa / đổi trạng thái / xóa ghi một dòng vào bảng lich_su_sua_phieu (ai, lúc nào, đổi gì, nội dung trước và sau)."""
import json
from datetime import datetime

from nghiep_vu import phieu_nhap, phieu_ban, phieu_chi, phieu_thu
from nghiep_vu.co_so_du_lieu import mo_ket_noi

BANG_PHIEU = ("phieu_nhap", "phieu_ban", "phieu_thu", "phieu_chi")
TEN_LOAI = {"phieu_nhap": "phiếu nhập", "phieu_ban": "phiếu bán", "phieu_thu": "phiếu thu", "phieu_chi": "phiếu chi"}
TEN_TRANG_THAI = {"dat_hang": "Đặt hàng", "hoan_thanh": "Hoàn thành", "da_huy": "Đã hủy"}
TEN_HANH_DONG = {"sua": "Sửa", "doi_trang_thai": "Đổi trạng thái", "huy": "Hủy", "xoa": "Xóa"}

# Tên tiếng Việt của các trường khi ghi "đổi gì"; trường không có trong bảng này và không nằm trong _BO_QUA thì dùng tên trường
_NHAN = {
    "ngay_gio": "Ngày giờ", "trang_thai": "Trạng thái", "nha_cung_cap_id": "Nhà cung cấp", "ten_nha_cung_cap": "Nhà cung cấp",
    "kho_id": "Kho", "ten_kho": "Kho", "loai_chiet_khau": "Kiểu chiết khấu", "gia_tri_chiet_khau": "Chiết khấu",
    "thanh_toan_ngay": "Thanh toán ngay", "thanh_tien": "Thành tiền", "khach_hang_id": "Khách hàng", "ten_khach_hang": "Khách hàng",
    "ghi_chu": "Ghi chú", "loai_hinh": "Loại hình", "ten_bang_gia": "Bảng giá", "chiet_khau_kieu": "Kiểu chiết khấu",
    "chiet_khau_gia_tri": "Chiết khấu", "hinh_thuc_thanh_toan": "Hình thức thanh toán", "khach_tra": "Khách trả",
    "thu_tien_ngay": "Thu tiền ngay", "tong_thanh_toan": "Tổng thanh toán", "hang_muc": "Hạng mục", "gia_tri": "Giá trị",
    "dien_giai": "Diễn giải", "hinh_thuc": "Hình thức", "nguoi_chi_ten": "Người chi", "nguoi_nhan_ten": "Người nhận",
    "nguoi_thu_ten": "Người thu", "nguoi_nop_ten": "Người nộp", "giam_tru": "Làm tròn / giảm trừ",
}
# Trường bỏ qua: mã, id, số tính ra từ trường khác, tên hiển thị trùng với trường đã so
_BO_QUA = {
    "id", "ma_phieu", "ten_trang_thai", "tt_thanh_toan", "ten_tt_thanh_toan", "con_no", "da_tra", "da_thu", "so_dong",
    "cong_tien_hang", "chiet_khau_tong", "tien_chiet_khau", "cac_khoi", "ten_loai_hinh", "ma_khach_hang", "co_dinh_muc",
    "kho_da_chon", "bang_gia_id", "ngay_gio_hoan_thanh", "nguoi_lap_ten", "ma_phieu_nhap", "ma_phieu_ban",
    "nha_cung_cap_id", "khach_hang_id", "kho_id", "nguoi_chi_id", "nguoi_nhan_id", "nguoi_thu_id", "nguoi_nop_id",
    "phieu_nhap_id", "phieu_ban_id",
}


def chup(bang, phieu_id):
    """Nội dung hiện tại của phiếu dạng dict (có cả dòng hàng); None nếu không có hoặc đã xóa."""
    ket_noi = mo_ket_noi()
    try:
        if bang == "phieu_nhap":
            p = phieu_nhap.doc_phieu(ket_noi, phieu_id)
            return None if p is None else p.thanh_dict()
        if bang == "phieu_ban":
            return phieu_ban.doc_phieu_ban(ket_noi, phieu_id)
        if bang == "phieu_chi":
            p = phieu_chi.doc_phieu_chi(ket_noi, phieu_id)
            return None if p is None else p.thanh_dict()
        p = phieu_thu.doc_phieu_thu(ket_noi, phieu_id)
        return None if p is None else p.thanh_dict()
    finally:
        ket_noi.close()


def _thong_tin_phieu(bang, phieu_id):
    ket_noi = mo_ket_noi()
    try:
        return ket_noi.execute(f"SELECT nguoi_lap_id, da_xoa, trang_thai FROM {bang} WHERE id = ?", (phieu_id,)).fetchone()
    finally:
        ket_noi.close()


def duoc_sua(nguoi, nguoi_lap_id):
    return nguoi["vai_tro"] == "admin" or (nguoi_lap_id is not None and nguoi_lap_id == nguoi["id"])


def duoc_xoa(nguoi):
    return nguoi["vai_tro"] == "admin"


def kiem_tra_ghi(nguoi, bang, phieu_id, phuong_thuc="PUT"):
    """None nếu được phép; ngược lại (mã lỗi HTTP, câu báo lỗi)."""
    dong = _thong_tin_phieu(bang, phieu_id)
    if dong is None:
        return None            # để API tự báo 404 đúng câu của nó
    if dong["da_xoa"]:
        return 404, f"Không tìm thấy {TEN_LOAI[bang]}."
    if phuong_thuc == "DELETE" and nguoi["vai_tro"] != "admin" and dong["trang_thai"] != "hoan_thanh":
        return 403, "Chỉ Admin được xóa phiếu."          # DELETE trên phiếu thu/chi đã hủy là xóa thật
    if not duoc_sua(nguoi, dong["nguoi_lap_id"]):
        return 403, f"Chỉ người lập phiếu hoặc Admin được sửa {TEN_LOAI[bang]} này."
    return None


# ---------------------------------------------------------------- So sánh trước / sau

def _gia_tri(v):
    if v is None or v == "":
        return "(trống)"
    if isinstance(v, bool):
        return "Có" if v else "Không"
    if isinstance(v, float) and v == int(v):
        v = int(v)
    if isinstance(v, (int, float)):
        return f"{v:,}".replace(",", ".")
    return TEN_TRANG_THAI.get(v, str(v))


def _mo_ta_dong(d):
    ten = d.get("ten_san_pham") or "?"
    return f"{ten} {_gia_tri(d.get('so_luong'))} {d.get('ten_don_vi') or ''} x {_gia_tri(d.get('don_gia'))}".replace("  ", " ")


def tom_tat_thay_doi(truoc, sau):
    """Danh sách câu tiếng Việt mô tả điều gì đã đổi giữa hai bản chụp."""
    if truoc is None or sau is None:
        return []
    ket_qua, da_co = [], set()
    for khoa, moi in sau.items():
        if khoa in _BO_QUA or isinstance(moi, (list, dict)):
            continue
        cu = truoc.get(khoa)
        nhan = _NHAN.get(khoa, khoa.replace("_", " ").capitalize())
        if cu != moi and nhan not in da_co:
            da_co.add(nhan)
            ket_qua.append(f"{nhan}: {_gia_tri(cu)} → {_gia_tri(moi)}")
    if isinstance(sau.get("cac_dong"), list):
        cu = {(d.get("san_pham_id"), d.get("ten_don_vi")): d for d in truoc.get("cac_dong") or []}
        moi = {(d.get("san_pham_id"), d.get("ten_don_vi")): d for d in sau["cac_dong"]}
        for k, d in moi.items():
            if k not in cu:
                ket_qua.append(f"Thêm dòng: {_mo_ta_dong(d)}")
            elif _mo_ta_dong(cu[k]) != _mo_ta_dong(d):
                ket_qua.append(f"Sửa dòng: {_mo_ta_dong(cu[k])} → {_mo_ta_dong(d)}")
        for k, d in cu.items():
            if k not in moi:
                ket_qua.append(f"Bỏ dòng: {_mo_ta_dong(d)}")
    return ket_qua


def ghi_lich_su(nguoi, bang, phieu_id, phuong_thuc, duong_dan, truoc, sau):
    """Ghi một dòng lịch sử sau khi API đã thành công."""
    phieu = sau or truoc or {}
    if sau is None:                                        # phiếu biến mất: bị xóa mềm
        hanh_dong, tom_tat = "xoa", ["Xóa phiếu (ẩn khỏi giao diện, vẫn lưu trong cơ sở dữ liệu)"]
    else:
        tom_tat = tom_tat_thay_doi(truoc, sau)
        if sau.get("trang_thai") == "da_huy" and (truoc or {}).get("trang_thai") != "da_huy":
            hanh_dong = "huy"
        elif phuong_thuc == "PUT":
            hanh_dong = "sua"
        else:
            hanh_dong = "doi_trang_thai"
        if not tom_tat:
            tom_tat = ["Lưu lại, không đổi nội dung"]
    ket_noi = mo_ket_noi()
    try:
        ket_noi.execute(
            """INSERT INTO lich_su_sua_phieu (loai, phieu_id, ma_phieu, nguoi_dung_id, ten_nguoi_dung, thoi_gian, hanh_dong, tom_tat, truoc, sau)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (bang, phieu_id, phieu.get("ma_phieu", ""), nguoi["id"], nguoi["ten_hien_thi"],
             datetime.now().strftime("%Y-%m-%d %H:%M:%S"), hanh_dong, "\n".join(tom_tat),
             json.dumps(truoc, ensure_ascii=False, default=str), json.dumps(sau, ensure_ascii=False, default=str)))
        ket_noi.commit()
    finally:
        ket_noi.close()


def doc_lich_su(bang, phieu_id):
    ket_noi = mo_ket_noi()
    try:
        return [
            {"id": d["id"], "thoi_gian": d["thoi_gian"], "nguoi": d["ten_nguoi_dung"], "hanh_dong": d["hanh_dong"],
             "ten_hanh_dong": TEN_HANH_DONG.get(d["hanh_dong"], d["hanh_dong"]), "thay_doi": d["tom_tat"].split("\n") if d["tom_tat"] else []}
            for d in ket_noi.execute("SELECT * FROM lich_su_sua_phieu WHERE loai = ? AND phieu_id = ? ORDER BY id DESC", (bang, phieu_id))
        ]
    finally:
        ket_noi.close()


def bo_sung_danh_sach(danh_sach, nguoi, bang_theo_loai):
    """Thêm vào từng phiếu của /danh-sach-phieu: người lập, số lần sửa, và nút Sửa / Xóa có bấm được không."""
    ket_noi = mo_ket_noi()
    try:
        nguoi_lap = {b: {d["id"]: d["nguoi_lap_id"] for d in ket_noi.execute(f"SELECT id, nguoi_lap_id FROM {b}")} for b in set(bang_theo_loai.values())}
        ten = {d["id"]: d["ten_hien_thi"] for d in ket_noi.execute("SELECT id, ten_hien_thi FROM nguoi_dung")}
        so_sua = {(d["loai"], d["phieu_id"]): d["n"] for d in ket_noi.execute(
            "SELECT loai, phieu_id, COUNT(*) AS n FROM lich_su_sua_phieu WHERE hanh_dong != 'xoa' GROUP BY loai, phieu_id")}
    finally:
        ket_noi.close()
    for p in danh_sach:
        b = bang_theo_loai[p["loai"]]
        nl = nguoi_lap[b].get(p["id"])
        p["nguoi_lap_id"], p["nguoi_lap_ten"] = nl, ten.get(nl, "")
        p["so_lan_sua"] = so_sua.get((b, p["id"]), 0)
        p["duoc_sua"], p["duoc_xoa"] = duoc_sua(nguoi, nl), duoc_xoa(nguoi)
    return danh_sach

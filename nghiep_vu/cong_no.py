"""Công nợ: tiền còn phải thu của khách hàng và còn phải chi cho nhà cung cấp.
- Phải thu = các phiếu bán đã hoàn thành còn nợ (tổng thanh toán - đã thu). Phải chi = các phiếu nhập đã hoàn thành còn nợ.
- Phiếu đặt hàng / đã hủy chưa phát sinh nợ. Phiếu thu, phiếu chi (còn hiệu lực) làm giảm nợ; phiếu đã hủy không tính.
- Công nợ không lưu riêng: luôn tính từ phiếu và phiếu thu / chi nên không thể lệch.
- Thu / trả cả đối tác: nhập một số tiền, hệ thống chia cho các phiếu cũ trước (FIFO) hoặc theo số người dùng chỉnh,
  rồi tạo MỖI phiếu được chia tiền một phiếu thu (hoặc chi) riêng, trong một lần ghi duy nhất (lỗi thì không ghi gì).
- Phần còn lại rất nhỏ (<= NGUONG_GIAM_TRU) có thể "làm tròn / giảm trừ" để phiếu hết nợ; mặc định vẫn giữ công nợ."""
from nghiep_vu import phieu_ban, phieu_nhap, phieu_chi, phieu_thu
from nghiep_vu.co_so_du_lieu import mo_ket_noi

NGUONG_GIAM_TRU = phieu_thu.NGUONG_GIAM_TRU

LOAI = ("phai_thu", "phai_chi")
TEN_LOAI = {"phai_thu": "Công nợ phải thu", "phai_chi": "Công nợ phải chi"}


def _kiem_tra_loai(loai):
    if loai not in LOAI:
        raise ValueError("Loại công nợ không hợp lệ (phai_thu hoặc phai_chi).")


def _cac_phieu_con_no(ket_noi):
    """Mọi phiếu còn nợ, mỗi phiếu là dict chung: doi_tac_id (None là khách lẻ), ma/ten đối tác, mã phiếu..."""
    ma_doi_tac = {d["id"]: d["ma_doi_tac"] for d in ket_noi.execute("SELECT id, ma_doi_tac FROM doi_tac")}
    phai_thu, phai_chi = [], []
    for p in phieu_ban.tim_kiem_phieu_ban(ket_noi, "", "hoan_thanh"):
        if p["con_no"] > 0:
            phai_thu.append({
                "phieu_id": p["id"], "ma_phieu": p["ma_phieu"], "ngay_gio": p["ngay_gio"],
                "doi_tac_id": p["khach_hang_id"], "ma_doi_tac": p["ma_khach_hang"],
                "ten_doi_tac": p["ten_khach_hang"] or "Khách lẻ",
                "tong": p["tong_thanh_toan"], "da_tra": p["da_thu"], "con_no": p["con_no"],
            })
    for ph in phieu_nhap.tim_kiem_phieu(ket_noi, "", "hoan_thanh"):
        d = ph.thanh_dict()
        if d["con_no"] > 0:
            phai_chi.append({
                "phieu_id": d["id"], "ma_phieu": d["ma_phieu"], "ngay_gio": d["ngay_gio"],
                "doi_tac_id": d["nha_cung_cap_id"], "ma_doi_tac": ma_doi_tac.get(d["nha_cung_cap_id"], ""),
                "ten_doi_tac": d["ten_nha_cung_cap"],
                "tong": d["thanh_tien"], "da_tra": d["da_tra"], "con_no": d["con_no"],
            })
    return {"phai_thu": phai_thu, "phai_chi": phai_chi}


def phieu_con_no_cua_doi_tac(ket_noi, loai, doi_tac_id):
    """Các phiếu còn nợ của một đối tác, phiếu cũ nhất trước (thứ tự để chia tiền)."""
    cac = [p for p in _cac_phieu_con_no(ket_noi)[loai] if p["doi_tac_id"] == doi_tac_id]
    cac.sort(key=lambda p: (p["ngay_gio"], p["phieu_id"]))
    return cac


def danh_sach_cong_no(ket_noi, loai, tu_khoa=""):
    """Công nợ theo từng đối tác (nhiều nợ nhất trước), kèm các phiếu còn nợ và tổng cộng dồn của cả danh sách."""
    _kiem_tra_loai(loai)
    tu_khoa = " ".join((tu_khoa or "").split()).lower()
    nhom = {}
    for p in _cac_phieu_con_no(ket_noi)[loai]:
        nhom.setdefault(p["doi_tac_id"], []).append(p)
    cac_doi_tac = []
    for doi_tac_id, cac in nhom.items():
        cac.sort(key=lambda p: (p["ngay_gio"], p["phieu_id"]))
        ten, ma = cac[0]["ten_doi_tac"], cac[0]["ma_doi_tac"]
        if tu_khoa and tu_khoa not in f"{ma} {ten}".lower():
            continue
        cac_doi_tac.append({
            "doi_tac_id": doi_tac_id, "ma_doi_tac": ma, "ten_doi_tac": ten,
            "tong_no": sum(p["con_no"] for p in cac), "so_phieu": len(cac), "cac_phieu": cac,
        })
    cac_doi_tac.sort(key=lambda d: (-d["tong_no"], d["ten_doi_tac"]))
    return {
        "loai": loai, "ten_loai": TEN_LOAI[loai],
        "tong_no": sum(d["tong_no"] for d in cac_doi_tac), "so_doi_tac": len(cac_doi_tac), "cac_doi_tac": cac_doi_tac,
    }


def _so_tien(gia_tri):
    try:
        so = float(gia_tri)
    except (TypeError, ValueError):
        raise ValueError("Số tiền phải là số.")
    if not (so > 0) or so != so or so == float("inf"):
        raise ValueError("Số tiền phải lớn hơn 0.")
    return round(so, 2)


def phan_bo_fifo(cac_phieu, so_tien):
    """Chia số tiền cho các phiếu cũ trước. Mỗi dòng: phieu_id, ma_phieu, con_no, gia_tri (tiền chia), con_sau, giam_tru
    (0) và co_the_giam_tru (phần còn lại > 0 nhưng chỉ nhỏ hơn hoặc bằng ngưỡng nên có thể làm tròn). Vượt tổng nợ thì báo lỗi."""
    so_tien = _so_tien(so_tien)
    tong_no = sum(p["con_no"] for p in cac_phieu)
    if so_tien > tong_no + 0.005:
        raise ValueError(f"Số tiền vượt tổng công nợ ({int(round(tong_no)):,} đ).".replace(",", "."))
    con_lai, ket_qua = so_tien, []
    for p in cac_phieu:
        if con_lai <= 0.005:
            break
        chia = round(min(con_lai, p["con_no"]), 2)
        con_lai = round(con_lai - chia, 2)
        con_sau = round(p["con_no"] - chia, 2)
        ket_qua.append({
            "phieu_id": p["phieu_id"], "ma_phieu": p["ma_phieu"], "ngay_gio": p["ngay_gio"], "con_no": p["con_no"],
            "gia_tri": chia, "con_sau": con_sau, "giam_tru": 0,
            "co_the_giam_tru": 0 < con_sau <= NGUONG_GIAM_TRU,
        })
    return ket_qua


def xem_truoc(ket_noi, loai, doi_tac_id, so_tien):
    """Xem trước việc chia số tiền cho các phiếu của đối tác (chưa ghi gì)."""
    _kiem_tra_loai(loai)
    cac = phieu_con_no_cua_doi_tac(ket_noi, loai, doi_tac_id)
    if not cac:
        raise ValueError("Đối tác này không còn công nợ.")
    return {
        "tong_no": sum(p["con_no"] for p in cac), "so_tien": _so_tien(so_tien),
        "phan_bo": phan_bo_fifo(cac, so_tien), "nguong_giam_tru": NGUONG_GIAM_TRU,
    }


def thanh_toan(loai, doi_tac_id, so_tien=None, phan_bo=None, ngay_gio="", hinh_thuc="tien_mat",
               nguoi_id=None, nguoi_ten="", dien_giai=""):
    """Thu (phai_thu) hoặc trả (phai_chi) tiền cho cả một đối tác. Chia tự động theo phiếu cũ trước từ so_tien, hoặc theo
    phan_bo do người dùng chỉnh: danh sách {phieu_id, gia_tri, giam_tru}. Mỗi phiếu được chia tiền thành một phiếu thu / chi
    riêng. Tất cả được ghi trong một lần; sai ở đâu thì không ghi gì. Trả về danh sách phiếu thu / chi đã tạo."""
    _kiem_tra_loai(loai)
    ket_noi = mo_ket_noi()
    try:
        cac = phieu_con_no_cua_doi_tac(ket_noi, loai, doi_tac_id)
        if not cac:
            raise ValueError("Đối tác này không còn công nợ.")
        theo_id = {p["phieu_id"]: p for p in cac}
        if phan_bo is None:
            if so_tien is None:
                raise ValueError("Cần nhập số tiền hoặc bảng phân bổ.")
            phan_bo = phan_bo_fifo(cac, so_tien)
        cac_dong, da_co = [], set()
        for d in phan_bo:
            pid = d.get("phieu_id")
            if pid not in theo_id:
                raise ValueError("Có phiếu không thuộc công nợ của đối tác này.")
            if pid in da_co:
                raise ValueError("Một phiếu chỉ được chia tiền một lần.")
            da_co.add(pid)
            gia_tri = float(d.get("gia_tri") or 0)
            giam_tru = float(d.get("giam_tru") or 0)
            if gia_tri == 0 and giam_tru == 0:
                continue
            if gia_tri <= 0:
                raise ValueError(f"Số tiền của phiếu {theo_id[pid]['ma_phieu']} phải lớn hơn 0.")
            cac_dong.append((theo_id[pid], gia_tri, giam_tru))
        if not cac_dong:
            raise ValueError("Chưa có khoản tiền nào để ghi nhận.")

        ket_qua = []
        for p, gia_tri, giam_tru in cac_dong:
            if loai == "phai_thu":
                phieu = phieu_thu.PhieuThu(
                    hang_muc="thu_tien_hang", gia_tri=gia_tri, giam_tru=giam_tru, ngay_gio=ngay_gio, hinh_thuc=hinh_thuc,
                    dien_giai=dien_giai or f"Thu tiền bán hàng của {p['ma_phieu']}",
                    nguoi_thu_id=nguoi_id, nguoi_thu_ten=nguoi_ten, nguoi_nop_id=doi_tac_id, phieu_ban_id=p["phieu_id"],
                )
                phieu_thu.them_trong(ket_noi, phieu)
            else:
                phieu = phieu_chi.PhieuChi(
                    hang_muc="tra_tien_hang", gia_tri=gia_tri, giam_tru=giam_tru, ngay_gio=ngay_gio, hinh_thuc=hinh_thuc,
                    dien_giai=dien_giai or f"Thanh toán tiền nhập hàng của {p['ma_phieu']}",
                    nguoi_chi_id=nguoi_id, nguoi_chi_ten=nguoi_ten, nguoi_nhan_id=doi_tac_id, phieu_nhap_id=p["phieu_id"],
                )
                phieu_chi.them_trong(ket_noi, phieu)
            ket_qua.append(phieu.thanh_dict())
        ket_noi.commit()
        return ket_qua
    except Exception:
        ket_noi.rollback()
        raise
    finally:
        ket_noi.close()

"""Số liệu cho trang Tổng quan (dashboard). Chỉ đọc, không ghi gì; dùng lại cách tính của Báo cáo và Công nợ
nên số trên dashboard luôn khớp với các báo cáo.
- Doanh thu = doanh thu thuần của phiếu bán hoàn thành trong kỳ (đã trừ chiết khấu hóa đơn và hàng khách trả lại).
- Chi phí = phiếu chi còn hiệu lực trong kỳ, không tính "Trả tiền hàng" (giống Báo cáo lợi nhuận).
- Giá trị tồn kho = tồn x giá vốn bình quân; công nợ phải thu = tổng còn nợ của phiếu bán hoàn thành. Hai số này là số hiện tại."""
from datetime import date, datetime, timedelta
import calendar

from nghiep_vu import bao_cao, cong_no, phieu_ban, phieu_nhap
from nghiep_vu.co_so_du_lieu import mo_ket_noi
from nghiep_vu.ton_kho import tinh_ton_kho

KY_HOP_LE = ("hom_nay", "thang_nay", "thang_truoc", "nam_nay")


def khoang_ky(ky, hom_nay=None):
    """(từ ngày, đến ngày, từ ngày kỳ trước, đến ngày kỳ trước) dạng date. Kỳ trước có độ dài tương đương để so sánh công bằng."""
    h = hom_nay or date.today()
    if ky == "hom_nay":
        return h, h, h - timedelta(days=1), h - timedelta(days=1)
    if ky == "thang_nay":
        tu = h.replace(day=1)
        thang_truoc_cuoi = tu - timedelta(days=1)
        tu_truoc = thang_truoc_cuoi.replace(day=1)
        return tu, h, tu_truoc, tu_truoc.replace(day=min(h.day, thang_truoc_cuoi.day))
    if ky == "thang_truoc":
        den = h.replace(day=1) - timedelta(days=1)
        tu = den.replace(day=1)
        den_truoc = tu - timedelta(days=1)
        return tu, den, den_truoc.replace(day=1), den_truoc
    if ky == "nam_nay":
        tu = h.replace(month=1, day=1)
        ngay = min(h.day, calendar.monthrange(h.year - 1, h.month)[1])
        return tu, h, tu.replace(year=h.year - 1), h.replace(year=h.year - 1, day=ngay)
    raise ValueError("Kỳ không hợp lệ (hom_nay, thang_nay, thang_truoc, nam_nay).")


def _doanh_thu_theo_ngay(kn, tu, den):
    """dict ngày (YYYY-MM-DD) -> doanh thu thuần của ngày đó."""
    kq = {}
    for p in bao_cao._phieu_ban_trong_ky(kn, tu, den):
        kq[p["ngay"]] = kq.get(p["ngay"], 0) + p["doanh_thu"]
    for t in bao_cao._tra_hang_trong_ky(kn, "da_ban", tu, den):
        kq[t["ngay"]] = kq.get(t["ngay"], 0) - t["tong"]
    return kq


def _chi_phi_theo_ngay(kn, tu, den):
    return {d["ngay"]: d["t"] for d in kn.execute(
        """SELECT substr(ngay_gio, 1, 10) AS ngay, SUM(gia_tri) AS t FROM phieu_chi
           WHERE trang_thai = 'hoan_thanh' AND da_xoa = 0 AND hang_muc != 'tra_tien_hang'
             AND substr(ngay_gio, 1, 10) BETWEEN ? AND ? GROUP BY ngay""", (tu, den))}


def _phan_tram(moi, cu):
    """% thay đổi so với kỳ trước; kỳ trước bằng 0 thì không so sánh được (None)."""
    if not cu:
        return None
    return round((moi - cu) / abs(cu) * 100, 1)


def _vet(theo_ngay, tu, den, so_diem=8):
    """Đường xu hướng nhỏ trên thẻ: chia kỳ thành so_diem đoạn đều nhau, cộng giá trị từng đoạn."""
    so_ngay = (den - tu).days + 1
    if so_ngay < 2:
        return []
    buoc = max(1, -(-so_ngay // so_diem))
    kq = []
    d = tu
    while d <= den:
        kq.append(sum(theo_ngay.get((d + timedelta(days=i)).isoformat(), 0) for i in range(buoc) if d + timedelta(days=i) <= den))
        d += timedelta(days=buoc)
    return kq


def _the_theo_ky(theo_ngay, tu, den, tu_truoc, den_truoc):
    gia_tri = sum(v for k, v in theo_ngay.items() if tu.isoformat() <= k <= den.isoformat())
    cu = sum(v for k, v in theo_ngay.items() if tu_truoc.isoformat() <= k <= den_truoc.isoformat())
    return {"gia_tri": round(gia_tri), "so_sanh": _phan_tram(gia_tri, cu), "vet": _vet(theo_ngay, tu, den)}


def _ma_dau_tien(kn):
    kq = {}
    for d in kn.execute("SELECT san_pham_id, ma FROM ma_san_pham ORDER BY rowid"):
        kq.setdefault(d["san_pham_id"], d["ma"])
    return kq


def _gia_tri_ton_kho(kn):
    von = bao_cao._GiaVon(kn)
    tong = 0
    for kho in kn.execute("SELECT id FROM kho"):
        for sid, t in tinh_ton_kho(kn, kho["id"]).items():
            tong += t * von.cua(sid, kho["id"])
    return round(tong)


def _sap_het(kn, gioi_han=5):
    ton = tinh_ton_kho(kn)
    ma = _ma_dau_tien(kn)
    ds = []
    for s in kn.execute("SELECT id, ten_san_pham, dinh_muc_ton FROM san_pham WHERE dang_ban = 1 AND dinh_muc_ton > 0"):
        t = ton.get(s["id"], 0)
        if t < s["dinh_muc_ton"]:
            ds.append({"id": s["id"], "ma": ma.get(s["id"], ""), "ten": s["ten_san_pham"], "ton": round(t, 2),
                       "dinh_muc": s["dinh_muc_ton"], "tt": "Sắp hết" if t <= s["dinh_muc_ton"] / 2 else "Cần nhập"})
    ds.sort(key=lambda r: r["ton"] / r["dinh_muc"])
    return {"tong": len(ds), "dong": ds[:gioi_han]}


def _co_cau_va_top(kn, tu, den):
    """(doanh thu theo nhãn hàng, top 5 sản phẩm bán chạy theo số lượng) trong kỳ."""
    nhan = {d["id"]: (d["nhan_hang"] or "").strip() or "Chưa phân loại" for d in kn.execute("SELECT id, nhan_hang FROM san_pham")}
    theo_nhan, theo_sp = {}, {}
    for p in bao_cao._phieu_ban_trong_ky(kn, tu, den):
        for d in p["cac_dong"]:
            n = nhan.get(d["san_pham_id"], "Chưa phân loại")
            theo_nhan[n] = theo_nhan.get(n, 0) + d["doanh_thu"]
            m = theo_sp.setdefault(d["san_pham_id"], {"ten": d["ten"], "sl": 0})
            m["sl"] += d["so_luong"]
    tong = sum(theo_nhan.values())
    xep = sorted(theo_nhan.items(), key=lambda x: -x[1])
    co_cau = [{"ten": ten, "gia_tri": round(v), "ty_le": round(v / tong * 100, 1)} for ten, v in xep[:5] if v > 0] if tong > 0 else []
    phan_con_lai = sum(v for _, v in xep[5:] if v > 0)
    if co_cau and phan_con_lai > 0:
        co_cau.append({"ten": "Khác", "gia_tri": round(phan_con_lai), "ty_le": round(phan_con_lai / tong * 100, 1)})
    top = sorted(theo_sp.values(), key=lambda m: -m["sl"])[:5]
    return {"tong": round(tong), "nhom": co_cau}, [{"ten": m["ten"], "sl": round(m["sl"], 2)} for m in top if m["sl"] > 0]


def _hoat_dong(kn, so_dong=5):
    muc = []
    for r in kn.execute("""SELECT id FROM phieu_ban WHERE trang_thai = 'hoan_thanh' AND da_xoa = 0
                           ORDER BY COALESCE(ngay_gio_hoan_thanh, ngay_gio) DESC, id DESC LIMIT ?""", (so_dong,)):
        p = phieu_ban.doc_phieu_ban(kn, r["id"])
        muc.append({"loai": "ban", "ten": f"Bán hàng #{p['ma_phieu']}", "ngay_gio": p.get("ngay_gio_hoan_thanh") or p["ngay_gio"], "tien": p["tong_thanh_toan"]})
    for r in kn.execute("""SELECT id FROM phieu_nhap WHERE trang_thai = 'hoan_thanh' AND da_xoa = 0
                           ORDER BY COALESCE(ngay_gio_hoan_thanh, ngay_gio) DESC, id DESC LIMIT ?""", (so_dong,)):
        p = phieu_nhap.doc_phieu(kn, r["id"])
        muc.append({"loai": "nhap", "ten": f"Nhập hàng #{p.ma_phieu}", "ngay_gio": getattr(p, "ngay_gio_hoan_thanh", None) or p.ngay_gio,
                    "chu": f"{len(p.cac_dong)} mặt hàng"})
    for d in kn.execute("SELECT ma_phieu, ngay_gio, gia_tri, nguoi_nop_ten FROM phieu_thu WHERE trang_thai = 'hoan_thanh' AND da_xoa = 0 ORDER BY ngay_gio DESC, id DESC LIMIT ?", (so_dong,)):
        muc.append({"loai": "thu", "ten": f"Thu tiền #{d['ma_phieu']}" + (f" - {d['nguoi_nop_ten']}" if d["nguoi_nop_ten"] else ""), "ngay_gio": d["ngay_gio"], "tien": d["gia_tri"]})
    for d in kn.execute("SELECT ma_phieu, ngay_gio, gia_tri FROM phieu_chi WHERE trang_thai = 'hoan_thanh' AND da_xoa = 0 ORDER BY ngay_gio DESC, id DESC LIMIT ?", (so_dong,)):
        muc.append({"loai": "chi", "ten": f"Tạo phiếu chi #{d['ma_phieu']}", "ngay_gio": d["ngay_gio"], "tien": -d["gia_tri"]})
    muc.sort(key=lambda m: m["ngay_gio"], reverse=True)
    return muc[:so_dong]


def tong_quan(ky="thang_nay", hom_nay=None):
    """Toàn bộ số liệu của trang Tổng quan cho một kỳ."""
    if ky not in KY_HOP_LE:
        raise ValueError("Kỳ không hợp lệ (hom_nay, thang_nay, thang_truoc, nam_nay).")
    tu, den, tu_truoc, den_truoc = khoang_ky(ky, hom_nay)
    kn = mo_ket_noi()
    try:
        tu_s, den_s = tu_truoc.isoformat(), den.isoformat()    # lấy một lần cả kỳ này và kỳ trước
        dt = _doanh_thu_theo_ngay(kn, min(tu, tu_truoc).isoformat(), den_s)
        cp = _chi_phi_theo_ngay(kn, min(tu, tu_truoc).isoformat(), den_s)
        co_cau, top = _co_cau_va_top(kn, tu.isoformat(), den.isoformat())
        thu = sum(p["con_no"] for p in cong_no._cac_phieu_con_no(kn)["phai_thu"])
        return {
            "ky": ky, "tu_ngay": tu.isoformat(), "den_ngay": den.isoformat(),
            "doanh_thu": _the_theo_ky(dt, tu, den, tu_truoc, den_truoc),
            "chi_phi": _the_theo_ky(cp, tu, den, tu_truoc, den_truoc),
            "ton_kho": {"gia_tri": _gia_tri_ton_kho(kn)},
            "cong_no": {"gia_tri": round(thu)},
            "co_cau": co_cau, "top_ban_chay": top, "sap_het": _sap_het(kn), "hoat_dong": _hoat_dong(kn),
        }
    finally:
        kn.close()


def bieu_do(so_ngay=30, hom_nay=None):
    """Doanh thu và chi phí theo thời gian cho so_ngay ngày gần nhất (tính đến hôm nay): tối đa 31 ngày thì theo ngày,
    đến 93 ngày thì theo tuần, dài hơn thì theo tháng."""
    if so_ngay not in (7, 30, 90, 365):
        raise ValueError("Khoảng thời gian không hợp lệ (7, 30, 90 hoặc 365 ngày).")
    h = hom_nay or date.today()
    tu = h - timedelta(days=so_ngay - 1)
    kn = mo_ket_noi()
    try:
        dt = _doanh_thu_theo_ngay(kn, tu.isoformat(), h.isoformat())
        cp = _chi_phi_theo_ngay(kn, tu.isoformat(), h.isoformat())
    finally:
        kn.close()
    nhan, a, b = [], [], []
    if so_ngay <= 31:
        for i in range(so_ngay):
            d = tu + timedelta(days=i)
            nhan.append(d.strftime("%d/%m")); a.append(round(dt.get(d.isoformat(), 0))); b.append(round(cp.get(d.isoformat(), 0)))
    elif so_ngay <= 93:
        d = tu
        while d <= h:
            cuoi = min(d + timedelta(days=6), h)
            ngay = [(d + timedelta(days=i)).isoformat() for i in range((cuoi - d).days + 1)]
            nhan.append(d.strftime("%d/%m")); a.append(round(sum(dt.get(x, 0) for x in ngay))); b.append(round(sum(cp.get(x, 0) for x in ngay)))
            d = cuoi + timedelta(days=1)
    else:
        thang = {}
        for nguon, i in ((dt, 0), (cp, 1)):
            for k, v in nguon.items():
                thang.setdefault(k[:7], [0, 0])[i] += v
        y, m = tu.year, tu.month
        while (y, m) <= (h.year, h.month):
            k = f"{y:04d}-{m:02d}"
            nhan.append(f"T{m}/{y % 100:02d}"); a.append(round(thang.get(k, [0, 0])[0])); b.append(round(thang.get(k, [0, 0])[1]))
            m += 1
            if m > 12:
                y, m = y + 1, 1
    return {"so_ngay": so_ngay, "nhan": nhan, "doanh_thu": a, "chi_phi": b}

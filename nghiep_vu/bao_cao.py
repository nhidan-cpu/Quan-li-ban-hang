"""Báo cáo: chỉ ĐỌC, tổng hợp từ các phiếu đã có (không lưu số riêng nên luôn khớp với dữ liệu).
Mỗi báo cáo trả về cùng một dạng để trang dùng chung một bộ vẽ và xuất CSV:
    {"tieu_de", "tu_ngay", "den_ngay", "ghi_chu", "tom_tat": [{"nhan", "gia_tri", "kieu"}],
     "bang": [{"tieu_de", "cot": [{"ten", "kieu"}], "dong": [[...]]}]}
kieu của số / cột: "chu", "so" (số thường), "tien" (đồng).
- Bán hàng, nhập hàng, lợi nhuận, sổ quỹ tính theo khoảng ngày (tu_ngay, den_ngay dạng YYYY-MM-DD, gồm cả hai đầu); mặc định là tháng này.
  Phiếu bán / nhập tính vào ngày hoàn thành; phiếu trả hàng, phiếu thu / chi tính vào ngày ghi trên phiếu.
- Tồn kho và công nợ là số liệu hiện tại.
- Giá vốn hàng bán = số lượng bán x giá vốn bình quân của kho TẠI LÚC XEM báo cáo (giá vốn bình quân tức thời)."""
from datetime import date, datetime

from nghiep_vu import phieu_ban, phieu_nhap, cong_no
from nghiep_vu.co_so_du_lieu import mo_ket_noi
from nghiep_vu.gia_von import tinh_gia_von_kho
from nghiep_vu.ton_kho import tinh_ton_kho

LOAI_BAO_CAO = {
    "ban-hang": "Báo cáo bán hàng", "nhap-hang": "Báo cáo nhập hàng", "loi-nhuan": "Báo cáo lợi nhuận",
    "don-hang": "Lợi nhuận theo đơn hàng", "ton-kho": "Báo cáo tồn kho", "so-quy": "Sổ quỹ thu chi", "cong-no": "Báo cáo công nợ",
}
TEN_HANG_MUC_CHI = {"chi_phi_quan_ly": "Chi phí quản lý doanh nghiệp", "tra_tien_hang": "Trả tiền hàng",
                    "tra_tien_nhan_cong": "Trả tiền nhân công", "chi_khac": "Chi khác"}
TEN_HANG_MUC_THU = {"thu_tien_hang": "Thu tiền hàng", "thu_khac": "Thu khác"}
TEN_HINH_THUC = {"tien_mat": "Tiền mặt", "chuyen_khoan": "Chuyển khoản"}


def _khoang(tu_ngay, den_ngay):
    hom_nay = date.today()
    try:
        tu = datetime.strptime(tu_ngay, "%Y-%m-%d").date() if tu_ngay else hom_nay.replace(day=1)
        den = datetime.strptime(den_ngay, "%Y-%m-%d").date() if den_ngay else hom_nay
    except ValueError:
        raise ValueError("Ngày không hợp lệ (cần dạng năm-tháng-ngày).")
    if tu > den:
        raise ValueError("Từ ngày phải nhỏ hơn hoặc bằng đến ngày.")
    return tu.isoformat(), den.isoformat()


def _cot(*cac):
    return [{"ten": t, "kieu": k} for t, k in cac]


def _tt(nhan, gia_tri, kieu="tien"):
    return {"nhan": nhan, "gia_tri": gia_tri, "kieu": kieu}


class _GiaVon:
    """Giá vốn bình quân theo kho, tính một lần cho mỗi kho."""
    def __init__(self, ket_noi):
        self.kn = ket_noi
        self.cache = {}
        self.mac_dinh = ket_noi.execute("SELECT id FROM kho WHERE la_mac_dinh = 1").fetchone()["id"]
        self.thieu = set()

    def cua(self, san_pham_id, kho_id):
        kho_id = kho_id or self.mac_dinh
        if kho_id not in self.cache:
            self.cache[kho_id] = tinh_gia_von_kho(self.kn, kho_id)
        g = self.cache[kho_id].get(san_pham_id)
        if g is None:
            self.thieu.add(san_pham_id)
            return 0
        return g

    def khoa(self, d):
        """Giá vốn đã khóa trên dòng bán; chưa có thì tính 0 và ghi nhận là thiếu."""
        if d["gia_von"] is None:
            self.thieu.add(d["san_pham_id"])
            return 0
        return d["gia_von"]

    def tra(self, phieu_ban_id, san_pham_id, kho_id):
        """Hàng khách trả: lấy giá vốn đã khóa của hóa đơn gốc; không có hóa đơn gốc thì lấy giá hiện tại."""
        r = self.kn.execute(
            """SELECT SUM(gia_von * so_luong * he_so_quy_doi) / SUM(so_luong * he_so_quy_doi) AS g
               FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ? AND san_pham_id = ? AND gia_von IS NOT NULL""",
            (phieu_ban_id, san_pham_id)).fetchone()
        return r["g"] if r["g"] is not None else self.cua(san_pham_id, kho_id)


# ----------------------------------------------------------------------------------------------------------------
# Dữ liệu gốc trong kỳ
# ----------------------------------------------------------------------------------------------------------------

def _phieu_ban_trong_ky(kn, tu, den):
    """Các phiếu bán hoàn thành trong kỳ; mỗi phiếu: thông tin, doanh thu (sau chiết khấu), các dòng đã chia chiết khấu hóa đơn."""
    ket_qua = []
    for p in kn.execute(
        """SELECT p.id, p.ma_phieu, substr(COALESCE(p.ngay_gio_hoan_thanh, p.ngay_gio), 1, 10) AS ngay, p.kho_id, p.chiet_khau_kieu,
                  p.chiet_khau_gia_tri, p.khach_hang_id, d.ten_doi_tac
           FROM phieu_ban p LEFT JOIN doi_tac d ON d.id = p.khach_hang_id
           WHERE p.trang_thai = 'hoan_thanh' AND substr(COALESCE(p.ngay_gio_hoan_thanh, p.ngay_gio), 1, 10) BETWEEN ? AND ?
           ORDER BY p.id""", (tu, den)):
        cac_dong = kn.execute("SELECT * FROM chi_tiet_phieu_ban WHERE phieu_ban_id = ?", (p["id"],)).fetchall()
        cong = int(round(sum(c["thanh_tien"] for c in cac_dong)))
        ck = phieu_ban.tinh_chiet_khau_hoa_don(cong, p["chiet_khau_kieu"], p["chiet_khau_gia_tri"])
        ti_le = (cong - ck) / cong if cong > 0 else 1
        ket_qua.append({
            "id": p["id"], "ma_phieu": p["ma_phieu"], "ngay": p["ngay"], "khach_id": p["khach_hang_id"], "ten_khach": p["ten_doi_tac"] or "Khách lẻ",
            "cong": cong, "chiet_khau": ck, "doanh_thu": cong - ck,
            "cac_dong": [{"san_pham_id": c["san_pham_id"], "ten": c["ten_san_pham"], "kho_id": c["kho_id"] or p["kho_id"],
                          "so_luong": c["so_luong"] * c["he_so_quy_doi"], "doanh_thu": c["thanh_tien"] * ti_le,
                          "gia_von": c["gia_von"], "uoc_tinh": c["gia_von_uoc_tinh"]} for c in cac_dong],
        })
    return ket_qua


def _tra_hang_trong_ky(kn, loai, tu, den):
    ket_qua = []
    for t in kn.execute(
        """SELECT id, ma_phieu, substr(ngay_gio, 1, 10) AS ngay, kho_id, doi_tac_id, tong_tien, phieu_ban_id FROM phieu_tra_hang
           WHERE loai = ? AND trang_thai = 'hoan_thanh' AND substr(ngay_gio, 1, 10) BETWEEN ? AND ? ORDER BY id""", (loai, tu, den)):
        cac_dong = kn.execute("SELECT * FROM chi_tiet_phieu_tra_hang WHERE phieu_tra_hang_id = ?", (t["id"],)).fetchall()
        ket_qua.append({"id": t["id"], "phieu_ban_id": t["phieu_ban_id"], "ngay": t["ngay"], "doi_tac_id": t["doi_tac_id"], "tong": t["tong_tien"],
                        "cac_dong": [{"san_pham_id": c["san_pham_id"], "ten": c["ten_san_pham"], "kho_id": c["kho_id"] or t["kho_id"],
                                      "so_luong": c["so_luong"] * c["he_so_quy_doi"], "tien": c["thanh_tien"]} for c in cac_dong]})
    return ket_qua


def _phieu_nhap_trong_ky(kn, tu, den):
    ket_qua = []
    for r in kn.execute(
        """SELECT id, substr(COALESCE(ngay_gio_hoan_thanh, ngay_gio), 1, 10) AS ngay FROM phieu_nhap
           WHERE trang_thai = 'hoan_thanh' AND substr(COALESCE(ngay_gio_hoan_thanh, ngay_gio), 1, 10) BETWEEN ? AND ? ORDER BY id""", (tu, den)):
        p = phieu_nhap.doc_phieu(kn, r["id"])
        cong = p.cong_tien_hang()
        ti_le = 1 - p.chiet_khau_tong() / cong if cong > 0 else 1
        ket_qua.append({"id": p.id, "ngay": r["ngay"], "ncc_id": p.nha_cung_cap_id, "ten_ncc": p.ten_nha_cung_cap, "tong": p.thanh_tien(),
                        "cac_dong": [{"san_pham_id": d.san_pham_id, "ten": d.ten_san_pham, "so_luong": d.so_luong_chinh(),
                                      "gia_tri": d.thanh_tien() * ti_le} for d in p.cac_dong]})
    return ket_qua


def _cong_theo_ngay(cac_muc):
    """cac_muc: [(ngay, giá trị)] -> dict ngày -> tổng."""
    kq = {}
    for ngay, v in cac_muc:
        kq[ngay] = kq.get(ngay, 0) + v
    return kq


# ----------------------------------------------------------------------------------------------------------------
# Các báo cáo
# ----------------------------------------------------------------------------------------------------------------

def bao_cao_ban_hang(kn, tu, den):
    ban = _phieu_ban_trong_ky(kn, tu, den)
    tra = _tra_hang_trong_ky(kn, "da_ban", tu, den)
    doanh_thu = sum(p["doanh_thu"] for p in ban)
    chiet_khau = sum(p["chiet_khau"] for p in ban)
    hang_tra = sum(t["tong"] for t in tra)
    ngay_ban = _cong_theo_ngay([(p["ngay"], p["doanh_thu"]) for p in ban])
    ngay_so = _cong_theo_ngay([(p["ngay"], 1) for p in ban])
    ngay_tra = _cong_theo_ngay([(t["ngay"], t["tong"]) for t in tra])
    theo_ngay = [[n, ngay_so.get(n, 0), ngay_ban.get(n, 0), ngay_tra.get(n, 0), ngay_ban.get(n, 0) - ngay_tra.get(n, 0)]
                 for n in sorted(set(ngay_ban) | set(ngay_tra))]
    sp = {}
    for p in ban:
        for d in p["cac_dong"]:
            m = sp.setdefault(d["san_pham_id"], [d["ten"], 0, 0])
            m[1] += d["so_luong"]; m[2] += d["doanh_thu"]
    top_sp = sorted(([v[0], round(v[1], 6), round(v[2])] for v in sp.values()), key=lambda r: -r[2])[:20]
    kh = {}
    for p in ban:
        m = kh.setdefault(p["khach_id"], [p["ten_khach"], 0, 0]); m[1] += 1; m[2] += p["doanh_thu"]
    top_kh = sorted(([v[0], v[1], round(v[2])] for v in kh.values()), key=lambda r: -r[2])[:20]
    return {
        "tom_tat": [_tt("Số hóa đơn", len(ban), "so"), _tt("Doanh thu (sau chiết khấu)", doanh_thu), _tt("Chiết khấu hóa đơn", chiet_khau),
                    _tt("Hàng khách trả lại", hang_tra), _tt("Doanh thu thuần", doanh_thu - hang_tra),
                    _tt("Trung bình mỗi hóa đơn", round(doanh_thu / len(ban)) if ban else 0)],
        "bang": [
            {"tieu_de": "Theo ngày", "cot": _cot(("Ngày", "chu"), ("Số hóa đơn", "so"), ("Doanh thu", "tien"), ("Hàng trả", "tien"), ("Doanh thu thuần", "tien")), "dong": theo_ngay},
            {"tieu_de": "Sản phẩm bán nhiều nhất (theo doanh thu)", "cot": _cot(("Sản phẩm", "chu"), ("Số lượng bán", "so"), ("Doanh thu", "tien")), "dong": top_sp},
            {"tieu_de": "Khách hàng mua nhiều nhất", "cot": _cot(("Khách hàng", "chu"), ("Số hóa đơn", "so"), ("Doanh thu", "tien")), "dong": top_kh},
        ],
    }


def bao_cao_nhap_hang(kn, tu, den):
    nhap = _phieu_nhap_trong_ky(kn, tu, den)
    tra = _tra_hang_trong_ky(kn, "da_nhap", tu, den)
    tong = sum(p["tong"] for p in nhap)
    hang_tra = sum(t["tong"] for t in tra)
    ngay_nhap = _cong_theo_ngay([(p["ngay"], p["tong"]) for p in nhap])
    ngay_so = _cong_theo_ngay([(p["ngay"], 1) for p in nhap])
    ngay_tra = _cong_theo_ngay([(t["ngay"], t["tong"]) for t in tra])
    theo_ngay = [[n, ngay_so.get(n, 0), ngay_nhap.get(n, 0), ngay_tra.get(n, 0), ngay_nhap.get(n, 0) - ngay_tra.get(n, 0)]
                 for n in sorted(set(ngay_nhap) | set(ngay_tra))]
    ncc = {}
    for p in nhap:
        m = ncc.setdefault(p["ncc_id"], [p["ten_ncc"], 0, 0]); m[1] += 1; m[2] += p["tong"]
    theo_ncc = sorted(([v[0], v[1], round(v[2])] for v in ncc.values()), key=lambda r: -r[2])
    sp = {}
    for p in nhap:
        for d in p["cac_dong"]:
            m = sp.setdefault(d["san_pham_id"], [d["ten"], 0, 0]); m[1] += d["so_luong"]; m[2] += d["gia_tri"]
    theo_sp = sorted(([v[0], round(v[1], 6), round(v[2])] for v in sp.values()), key=lambda r: -r[2])[:30]
    return {
        "tom_tat": [_tt("Số phiếu nhập", len(nhap), "so"), _tt("Tổng giá trị nhập", tong), _tt("Hàng trả nhà cung cấp", hang_tra), _tt("Nhập thuần", tong - hang_tra)],
        "bang": [
            {"tieu_de": "Theo ngày", "cot": _cot(("Ngày", "chu"), ("Số phiếu", "so"), ("Giá trị nhập", "tien"), ("Hàng trả", "tien"), ("Nhập thuần", "tien")), "dong": theo_ngay},
            {"tieu_de": "Theo nhà cung cấp", "cot": _cot(("Nhà cung cấp", "chu"), ("Số phiếu", "so"), ("Giá trị nhập", "tien")), "dong": theo_ncc},
            {"tieu_de": "Sản phẩm nhập nhiều nhất (theo giá trị)", "cot": _cot(("Sản phẩm", "chu"), ("Số lượng nhập", "so"), ("Giá trị", "tien")), "dong": theo_sp},
        ],
    }


def bao_cao_loi_nhuan(kn, tu, den):
    ban = _phieu_ban_trong_ky(kn, tu, den)
    tra = _tra_hang_trong_ky(kn, "da_ban", tu, den)
    von = _GiaVon(kn)
    doanh_thu = sum(p["doanh_thu"] for p in ban)
    hang_tra = sum(t["tong"] for t in tra)
    sp = {}
    for p in ban:
        for d in p["cac_dong"]:
            m = sp.setdefault(d["san_pham_id"], {"ten": d["ten"], "sl": 0, "dt": 0, "gv": 0})
            m["sl"] += d["so_luong"]; m["dt"] += d["doanh_thu"]; m["gv"] += d["so_luong"] * von.khoa(d)
    gv_tra = 0
    for t in tra:
        for d in t["cac_dong"]:
            m = sp.setdefault(d["san_pham_id"], {"ten": d["ten"], "sl": 0, "dt": 0, "gv": 0})
            g = d["so_luong"] * von.tra(t["phieu_ban_id"], d["san_pham_id"], d["kho_id"])
            m["sl"] -= d["so_luong"]; m["dt"] -= d["tien"]; m["gv"] -= g; gv_tra += g
    gia_von_ban = sum(m["gv"] for m in sp.values())
    doanh_thu_thuan = doanh_thu - hang_tra
    loi_gop = doanh_thu_thuan - gia_von_ban

    chi = {}
    for d in kn.execute(
        """SELECT hang_muc, SUM(gia_tri) AS t FROM phieu_chi WHERE trang_thai = 'hoan_thanh' AND hang_muc != 'tra_tien_hang'
           AND substr(ngay_gio, 1, 10) BETWEEN ? AND ? GROUP BY hang_muc""", (tu, den)):
        chi[d["hang_muc"]] = d["t"]
    thu_khac = kn.execute("SELECT COALESCE(SUM(gia_tri), 0) AS t FROM phieu_thu WHERE trang_thai = 'hoan_thanh' AND hang_muc = 'thu_khac' AND substr(ngay_gio, 1, 10) BETWEEN ? AND ?", (tu, den)).fetchone()["t"]
    giam_tru_thu = kn.execute("SELECT COALESCE(SUM(giam_tru), 0) AS t FROM phieu_thu WHERE trang_thai = 'hoan_thanh' AND substr(ngay_gio, 1, 10) BETWEEN ? AND ?", (tu, den)).fetchone()["t"]
    giam_tru_chi = kn.execute("SELECT COALESCE(SUM(giam_tru), 0) AS t FROM phieu_chi WHERE trang_thai = 'hoan_thanh' AND substr(ngay_gio, 1, 10) BETWEEN ? AND ?", (tu, den)).fetchone()["t"]
    kiem_ke = 0
    for d in kn.execute(
        """SELECT k.kho_id, c.san_pham_id, c.chenh_lech FROM chi_tiet_phieu_kiem_ke c JOIN phieu_kiem_ke k ON k.id = c.phieu_kiem_ke_id
           WHERE k.trang_thai = 'da_can_bang' AND substr(k.ngay_gio_can_bang, 1, 10) BETWEEN ? AND ? AND c.chenh_lech != 0""", (tu, den)):
        kiem_ke += d["chenh_lech"] * von.cua(d["san_pham_id"], d["kho_id"])
    tong_chi = sum(chi.values())
    loi_rong = loi_gop - tong_chi + thu_khac + giam_tru_chi - giam_tru_thu + kiem_ke

    ket_qua = [["Doanh thu bán hàng (sau chiết khấu)", doanh_thu], ["Trừ: hàng khách trả lại", -hang_tra], ["Doanh thu thuần", doanh_thu_thuan],
               ["Trừ: giá vốn hàng bán", -round(gia_von_ban)], ["Lợi nhuận gộp", round(loi_gop)]]
    for ma, ten in TEN_HANG_MUC_CHI.items():
        if ma != "tra_tien_hang" and chi.get(ma):
            ket_qua.append([f"Trừ: {ten}", -chi[ma]])
    if giam_tru_thu:
        ket_qua.append(["Trừ: làm tròn / giảm trừ khi thu tiền khách", -giam_tru_thu])
    if thu_khac:
        ket_qua.append(["Cộng: thu khác", thu_khac])
    if giam_tru_chi:
        ket_qua.append(["Cộng: làm tròn / giảm trừ khi trả nhà cung cấp", giam_tru_chi])
    if kiem_ke:
        ket_qua.append(["Chênh lệch kiểm kê (thừa +, thiếu -)", round(kiem_ke)])
    ket_qua.append(["Lợi nhuận ròng", round(loi_rong)])
    theo_sp = sorted(([m["ten"], round(m["sl"], 6), round(m["dt"]), round(m["gv"]), round(m["dt"] - m["gv"]),
                       round((m["dt"] - m["gv"]) * 100 / m["dt"], 1) if m["dt"] else 0] for m in sp.values()), key=lambda r: -r[4])
    ghi_chu = "Giá vốn là giá đã khóa lúc hoàn thành hóa đơn (bình quân di động). Chi phí không gồm khoản trả tiền hàng cho nhà cung cấp (đã nằm trong giá vốn)."
    if von.thieu:
        ghi_chu += f" Có {len(von.thieu)} sản phẩm chưa có giá vốn (chưa nhập hàng) nên giá vốn tính bằng 0."
    return {
        "ghi_chu": ghi_chu,
        "tom_tat": [_tt("Doanh thu thuần", doanh_thu_thuan), _tt("Giá vốn hàng bán", round(gia_von_ban)), _tt("Lợi nhuận gộp", round(loi_gop)),
                    _tt("Tổng chi phí hoạt động", tong_chi), _tt("Lợi nhuận ròng", round(loi_rong))],
        "bang": [
            {"tieu_de": "Kết quả kinh doanh", "cot": _cot(("Chỉ tiêu", "chu"), ("Giá trị", "tien")), "dong": ket_qua},
            {"tieu_de": "Lợi nhuận theo sản phẩm", "cot": _cot(("Sản phẩm", "chu"), ("Số lượng bán ròng", "so"), ("Doanh thu", "tien"), ("Giá vốn", "tien"), ("Lợi nhuận", "tien"), ("Tỷ suất %", "so")), "dong": theo_sp},
        ],
    }


def bao_cao_don_hang(kn, tu, den):
    """Mỗi phiếu bán hoàn thành một dòng. Hàng trả của hóa đơn nào thì trừ vào doanh thu và giá vốn của hóa đơn đó.
    Trang tự lọc, sắp xếp, cộng tổng theo ngày."""
    von = _GiaVon(kn)
    don_hang = []
    for p in _phieu_ban_trong_ky(kn, tu, den):
        dong = kn.execute(
            """SELECT b.ngay_gio, b.ngay_gio_hoan_thanh, b.kho_id, b.nguoi_lap_id, u.ten_hien_thi, k.ten_kho
               FROM phieu_ban b LEFT JOIN nguoi_dung u ON u.id = b.nguoi_lap_id LEFT JOIN kho k ON k.id = b.kho_id
               WHERE b.id = ?""", (p["id"],)).fetchone()
        gia_von = sum(d["so_luong"] * von.khoa(d) for d in p["cac_dong"])
        tra_tien = 0
        for t in kn.execute(
                """SELECT id, kho_id, tong_tien FROM phieu_tra_hang
                   WHERE loai = 'da_ban' AND phieu_ban_id = ? AND trang_thai = 'hoan_thanh'""", (p["id"],)).fetchall():
            tra_tien += t["tong_tien"]
            for c in kn.execute("SELECT * FROM chi_tiet_phieu_tra_hang WHERE phieu_tra_hang_id = ?", (t["id"],)).fetchall():
                gia_von -= c["so_luong"] * c["he_so_quy_doi"] * von.tra(p["id"], c["san_pham_id"], c["kho_id"] or t["kho_id"])
        doanh_thu = p["doanh_thu"] - tra_tien
        don_hang.append({
            "ma_phieu": p["ma_phieu"], "thoi_gian": dong["ngay_gio_hoan_thanh"] or dong["ngay_gio"], "ngay": p["ngay"],
            "nguoi_tao": dong["ten_hien_thi"] or "(không rõ)", "kho": dong["ten_kho"] or "Kho chính",
            "khach": p["ten_khach"], "thieu_von": any(d["gia_von"] is None for d in p["cac_dong"]),
            "uoc_tinh": any(d["uoc_tinh"] for d in p["cac_dong"]), "chiet_khau": p["chiet_khau"], "tra_hang": tra_tien,
            "doanh_thu": round(doanh_thu), "gia_von": round(gia_von), "loi_nhuan": round(doanh_thu - gia_von),
        })
    ghi_chu = "Giá vốn là giá đã khóa lúc hoàn thành hóa đơn (bình quân di động). Doanh thu đã trừ chiết khấu hóa đơn và hàng khách trả."
    if von.thieu:
        ghi_chu += f" Có {len(von.thieu)} sản phẩm chưa có giá vốn nên giá vốn tính bằng 0."
    return {"ghi_chu": ghi_chu, "tom_tat": [], "bang": [], "don_hang": don_hang}


def bao_cao_ton_kho(kn, kho_id=None):
    von = _GiaVon(kn)
    khos = [d for d in kn.execute("SELECT id, ten_kho FROM kho ORDER BY id") if kho_id in (None, d["id"])]
    if kho_id is not None and not khos:
        raise ValueError("Không tìm thấy kho.")
    sp = {d["id"]: d for d in kn.execute("SELECT id, ten_san_pham, don_vi_tinh_chinh, dinh_muc_ton FROM san_pham")}
    tong = {}   # id -> [tồn, giá trị]
    for k in khos:
        for sid, t in tinh_ton_kho(kn, k["id"]).items():
            m = tong.setdefault(sid, [0, 0]); m[0] += t; m[1] += t * von.cua(sid, k["id"])
    dong, tong_gt, so_duoi, so_am = [], 0, 0, 0
    for sid, (t, gt) in tong.items():
        if abs(t) < 1e-9 or sid not in sp:
            continue
        s = sp[sid]
        canh_bao = "Tồn âm" if t < 0 else ("Dưới định mức" if s["dinh_muc_ton"] and t < s["dinh_muc_ton"] else "")
        so_am += t < 0; so_duoi += canh_bao == "Dưới định mức"
        tong_gt += gt
        dong.append([s["ten_san_pham"], s["don_vi_tinh_chinh"], round(t, 6), round(gt / t) if t else 0, round(gt), s["dinh_muc_ton"], canh_bao])
    dong.sort(key=lambda r: -r[4])
    return {
        "ghi_chu": "Giá trị tồn = tồn x giá vốn bình quân của từng kho. Số liệu tại thời điểm xem báo cáo.",
        "tom_tat": [_tt("Số sản phẩm còn tồn", len(dong), "so"), _tt("Tổng giá trị tồn", round(tong_gt)), _tt("Dưới định mức tồn", so_duoi, "so"), _tt("Tồn âm", so_am, "so")],
        "bang": [{"tieu_de": "Tồn kho" + (f" - {khos[0]['ten_kho']}" if kho_id is not None else " - tất cả kho"),
                  "cot": _cot(("Sản phẩm", "chu"), ("ĐVT", "chu"), ("Tồn", "so"), ("Giá vốn", "tien"), ("Giá trị tồn", "tien"), ("Định mức tồn", "so"), ("Cảnh báo", "chu")), "dong": dong}],
    }


def bao_cao_so_quy(kn, tu, den):
    def tong(bang, dieu_kien, tham_so):
        return kn.execute(f"SELECT COALESCE(SUM(gia_tri), 0) AS t FROM {bang} WHERE trang_thai = 'hoan_thanh' AND {dieu_kien}", tham_so).fetchone()["t"]
    dau_thu = tong("phieu_thu", "substr(ngay_gio, 1, 10) < ?", (tu,))
    dau_chi = tong("phieu_chi", "substr(ngay_gio, 1, 10) < ?", (tu,))
    gt = (tu, den)
    tien = {}
    for bang, nhan in (("phieu_thu", "thu"), ("phieu_chi", "chi")):
        for hinh in TEN_HINH_THUC:
            tien[(nhan, hinh)] = tong(bang, "substr(ngay_gio, 1, 10) BETWEEN ? AND ? AND hinh_thuc = ?", gt + (hinh,))
    tong_thu = sum(v for (n, _), v in tien.items() if n == "thu")
    tong_chi = sum(v for (n, _), v in tien.items() if n == "chi")
    theo_ngay = {}
    for bang, i in (("phieu_thu", 0), ("phieu_chi", 1)):
        for d in kn.execute(f"SELECT substr(ngay_gio, 1, 10) AS ngay, SUM(gia_tri) AS t FROM {bang} WHERE trang_thai = 'hoan_thanh' AND substr(ngay_gio, 1, 10) BETWEEN ? AND ? GROUP BY ngay", gt):
            theo_ngay.setdefault(d["ngay"], [0, 0])[i] = d["t"]
    ton, dong_ngay = dau_thu - dau_chi, []
    for n in sorted(theo_ngay):
        thu, chi = theo_ngay[n]; ton += thu - chi
        dong_ngay.append([n, thu, chi, thu - chi, ton])
    hang_muc = []
    for d in kn.execute("SELECT hang_muc, SUM(gia_tri) AS t, COUNT(*) AS n FROM phieu_thu WHERE trang_thai = 'hoan_thanh' AND substr(ngay_gio, 1, 10) BETWEEN ? AND ? GROUP BY hang_muc", gt):
        hang_muc.append(["Thu", TEN_HANG_MUC_THU[d["hang_muc"]], d["n"], d["t"]])
    for d in kn.execute("SELECT hang_muc, SUM(gia_tri) AS t, COUNT(*) AS n FROM phieu_chi WHERE trang_thai = 'hoan_thanh' AND substr(ngay_gio, 1, 10) BETWEEN ? AND ? GROUP BY hang_muc", gt):
        hang_muc.append(["Chi", TEN_HANG_MUC_CHI[d["hang_muc"]], d["n"], d["t"]])
    gt_thu = kn.execute("SELECT COALESCE(SUM(giam_tru), 0) AS t FROM phieu_thu WHERE trang_thai = 'hoan_thanh' AND substr(ngay_gio, 1, 10) BETWEEN ? AND ?", gt).fetchone()["t"]
    gt_chi = kn.execute("SELECT COALESCE(SUM(giam_tru), 0) AS t FROM phieu_chi WHERE trang_thai = 'hoan_thanh' AND substr(ngay_gio, 1, 10) BETWEEN ? AND ?", gt).fetchone()["t"]
    mat_ton = ton_hinh = 0
    ton_dau_hinh = {}
    for hinh in TEN_HINH_THUC:
        ton_dau_hinh[hinh] = (tong("phieu_thu", "substr(ngay_gio, 1, 10) < ? AND hinh_thuc = ?", (tu, hinh)) - tong("phieu_chi", "substr(ngay_gio, 1, 10) < ? AND hinh_thuc = ?", (tu, hinh)))
    cuoi_hinh = [[TEN_HINH_THUC[h], ton_dau_hinh[h], tien[("thu", h)], tien[("chi", h)], ton_dau_hinh[h] + tien[("thu", h)] - tien[("chi", h)]] for h in TEN_HINH_THUC]
    return {
        "ghi_chu": "Tiền làm tròn / giảm trừ không vào quỹ (chỉ là khoản bỏ qua công nợ), nên được thống kê riêng bên dưới." +
                   (f" Làm tròn / giảm trừ khi thu khách: {gt_thu:,.0f} đ; khi trả nhà cung cấp: {gt_chi:,.0f} đ.".replace(",", ".") if gt_thu or gt_chi else ""),
        "tom_tat": [_tt("Tồn quỹ đầu kỳ", dau_thu - dau_chi), _tt("Tổng thu", tong_thu), _tt("Tổng chi", tong_chi), _tt("Tồn quỹ cuối kỳ", dau_thu - dau_chi + tong_thu - tong_chi)],
        "bang": [
            {"tieu_de": "Theo hình thức", "cot": _cot(("Hình thức", "chu"), ("Tồn đầu kỳ", "tien"), ("Thu", "tien"), ("Chi", "tien"), ("Tồn cuối kỳ", "tien")), "dong": cuoi_hinh},
            {"tieu_de": "Theo ngày", "cot": _cot(("Ngày", "chu"), ("Thu", "tien"), ("Chi", "tien"), ("Thu - chi", "tien"), ("Tồn quỹ cuối ngày", "tien")), "dong": dong_ngay},
            {"tieu_de": "Theo hạng mục", "cot": _cot(("Loại", "chu"), ("Hạng mục", "chu"), ("Số phiếu", "so"), ("Giá trị", "tien")), "dong": hang_muc},
        ],
    }


def bao_cao_cong_no(kn):
    hom_nay = date.today()
    cac = cong_no._cac_phieu_con_no(kn)
    moc = [("Trong 30 ngày", 0, 30), ("31 - 60 ngày", 31, 60), ("61 - 90 ngày", 61, 90), ("Trên 90 ngày", 91, 10 ** 6)]
    def tuoi(p):
        return (hom_nay - datetime.strptime(p["ngay_gio"][:10], "%Y-%m-%d").date()).days
    def theo_tuoi(ds):
        return [[ten, sum(1 for p in ds if a <= tuoi(p) <= b), sum(p["con_no"] for p in ds if a <= tuoi(p) <= b)] for ten, a, b in moc]
    def theo_doi_tac(ds):
        nhom = {}
        for p in ds:
            m = nhom.setdefault(p["doi_tac_id"], [p["ten_doi_tac"], 0, 0]); m[1] += 1; m[2] += p["con_no"]
        return sorted(([v[0], v[1], round(v[2])] for v in nhom.values()), key=lambda r: -r[2])[:20]
    thu, chi = cac["phai_thu"], cac["phai_chi"]
    t_thu, t_chi = sum(p["con_no"] for p in thu), sum(p["con_no"] for p in chi)
    cot_tuoi = _cot(("Tuổi nợ", "chu"), ("Số phiếu", "so"), ("Số tiền", "tien"))
    cot_dt = lambda ten: _cot((ten, "chu"), ("Số phiếu", "so"), ("Còn nợ", "tien"))
    return {
        "ghi_chu": "Tuổi nợ tính từ ngày lập phiếu đến hôm nay. Số liệu tại thời điểm xem báo cáo.",
        "tom_tat": [_tt("Tổng phải thu", round(t_thu)), _tt("Tổng phải chi", round(t_chi)), _tt("Chênh lệch (thu - chi)", round(t_thu - t_chi)),
                    _tt("Số khách còn nợ", len({p["doi_tac_id"] for p in thu}), "so"), _tt("Số nhà cung cấp còn nợ", len({p["doi_tac_id"] for p in chi}), "so")],
        "bang": [
            {"tieu_de": "Phải thu theo tuổi nợ", "cot": cot_tuoi, "dong": theo_tuoi(thu)},
            {"tieu_de": "Phải chi theo tuổi nợ", "cot": cot_tuoi, "dong": theo_tuoi(chi)},
            {"tieu_de": "Khách hàng nợ nhiều nhất", "cot": cot_dt("Khách hàng"), "dong": theo_doi_tac(thu)},
            {"tieu_de": "Nhà cung cấp mình nợ nhiều nhất", "cot": cot_dt("Nhà cung cấp"), "dong": theo_doi_tac(chi)},
        ],
    }


def tao_bao_cao(loai, tu_ngay="", den_ngay="", kho_id=None):
    """Báo cáo theo loại (xem LOAI_BAO_CAO). Khoảng ngày chỉ áp dụng cho báo cáo có thời gian."""
    if loai not in LOAI_BAO_CAO:
        raise ValueError("Loại báo cáo không hợp lệ.")
    kn = mo_ket_noi()
    try:
        tu, den = _khoang(tu_ngay, den_ngay)
        if loai == "ban-hang":
            kq = bao_cao_ban_hang(kn, tu, den)
        elif loai == "nhap-hang":
            kq = bao_cao_nhap_hang(kn, tu, den)
        elif loai == "loi-nhuan":
            kq = bao_cao_loi_nhuan(kn, tu, den)
        elif loai == "don-hang":
            kq = bao_cao_don_hang(kn, tu, den)
        elif loai == "so-quy":
            kq = bao_cao_so_quy(kn, tu, den)
        elif loai == "ton-kho":
            kq = bao_cao_ton_kho(kn, kho_id)
        else:
            kq = bao_cao_cong_no(kn)
        kq.setdefault("ghi_chu", "")
        kq.update({"loai": loai, "tieu_de": LOAI_BAO_CAO[loai], "tu_ngay": tu, "den_ngay": den,
                   "co_khoang_ngay": loai in ("ban-hang", "nhap-hang", "loi-nhuan", "don-hang", "so-quy")})
        return kq
    finally:
        kn.close()

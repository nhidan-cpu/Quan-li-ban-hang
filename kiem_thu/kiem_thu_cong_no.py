"""Kiểm thử công nợ: tính nợ theo đối tác, chia tiền theo phiếu cũ trước, làm tròn / giảm trừ, thu / trả cả đối tác.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_cong_no"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.bang_gia import dat_gia_don_vi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu, doc_phieu
from nghiep_vu.phieu_ban import PhieuBan, DongPhieuBan, luu_phieu_ban_moi, doi_trang_thai_phieu_ban, doc_phieu_ban
from nghiep_vu.phieu_thu import PhieuThu, them_phieu_thu, xoa_phieu_thu
from nghiep_vu.phieu_chi import PhieuChi, them_phieu_chi
from nghiep_vu import cong_no


def kiem_tra(mo_ta, dieu_kien):
    print(("ĐẠT   " if dieu_kien else "LỖI   ") + mo_ta)
    assert dieu_kien, mo_ta


def phai_bao_loi(mo_ta, ham, noi_dung_loi):
    try:
        ham()
    except ValueError as loi:
        kiem_tra(mo_ta, noi_dung_loi in str(loi))
    else:
        kiem_tra(mo_ta + " (đáng lẽ phải báo lỗi)", False)


def cn(loai, tu_khoa=""):
    kn = mo_ket_noi()
    try:
        return cong_no.danh_sach_cong_no(kn, loai, tu_khoa)
    finally:
        kn.close()


def con_no_ban(pid):
    kn = mo_ket_noi()
    try:
        return doc_phieu_ban(kn, pid)["con_no"]
    finally:
        kn.close()


tao_bang()
kn = mo_ket_noi()
BAN_LE = kn.execute("SELECT id FROM bang_gia WHERE ma_mac_dinh = 'ban_le'").fetchone()["id"]
kn.close()
ncc = DoiTac("NCC A", la_nha_cung_cap=True); luu_doi_tac_moi(ncc)
ka = DoiTac("Khách A", la_khach_hang=True); luu_doi_tac_moi(ka)
kb = DoiTac("Khách B", la_khach_hang=True); luu_doi_tac_moi(kb)
nv = DoiTac("Lan", la_noi_bo=True, tab="nhan_vien"); luu_doi_tac_moi(nv)
sp = SanPham("Hàng A", "chai", ["A01"]); luu_san_pham_moi(sp)
dat_gia_don_vi(BAN_LE, sp.id, "", 1000)
n = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 100000, "chai", don_gia=1)]); luu_phieu_moi(n); doi_trang_thai_phieu(n.id, "hoan_thanh")


def ban(khach, tien, hoan_thanh=True):
    """Phiếu bán tổng thanh toán = tien (giá 1.000đ/đv nên số lượng = tien/1000 khi chia hết)."""
    p = PhieuBan(khach_hang_id=khach.id if khach else None, cac_dong=[DongPhieuBan(sp.id, tien / 1000)])
    luu_phieu_ban_moi(p)
    if hoan_thanh:
        doi_trang_thai_phieu_ban(p.id, "hoan_thanh")
    return p


# ---- Tính công nợ phải thu
kiem_tra("chưa có phiếu: công nợ rỗng", cn("phai_thu")["tong_no"] == 0)
d1 = ban(ka, 10_000_000)
d2 = ban(ka, 20_000_000)
dat = ban(ka, 5_000_000, hoan_thanh=False)
kb1 = ban(kb, 3_000_000)
le = ban(None, 1_000_000)
c = cn("phai_thu")
kiem_tra("phiếu đặt hàng chưa phát sinh nợ", c["tong_no"] == 34_000_000 and c["so_doi_tac"] == 3)
ds = {d["ten_doi_tac"]: d for d in c["cac_doi_tac"]}
kiem_tra("khách A nợ 30tr trên 2 phiếu, phiếu cũ trước", ds["Khách A"]["tong_no"] == 30_000_000 and [p["ma_phieu"] for p in ds["Khách A"]["cac_phieu"]] == [d1.ma_phieu, d2.ma_phieu])
kiem_tra("khách lẻ gom riêng", ds["Khách lẻ"]["doi_tac_id"] is None and ds["Khách lẻ"]["tong_no"] == 1_000_000)
kiem_tra("sắp nhiều nợ nhất trước", c["cac_doi_tac"][0]["ten_doi_tac"] == "Khách A")
kiem_tra("tìm theo tên đối tác", [d["ten_doi_tac"] for d in cn("phai_thu", "khách b")["cac_doi_tac"]] == ["Khách B"])

# ---- Case 1: khách A trả 5tr -> dồn vào đơn 1
kn = mo_ket_noi(); xt = cong_no.xem_truoc(kn, "phai_thu", ka.id, 5_000_000); kn.close()
kiem_tra("xem trước case 1: chỉ đơn 1 nhận 5tr, còn 5tr", [(x["gia_tri"], x["con_sau"]) for x in xt["phan_bo"]] == [(5_000_000, 5_000_000)])
cong_no.thanh_toan("phai_thu", ka.id, so_tien=5_000_000, nguoi_id=nv.id)
kiem_tra("case 1: đơn 1 còn 5tr, đơn 2 còn 20tr", con_no_ban(d1.id) == 5_000_000 and con_no_ban(d2.id) == 20_000_000)
kiem_tra("case 1: tổng nợ khách A 25tr", {d["ten_doi_tac"]: d for d in cn("phai_thu")["cac_doi_tac"]}["Khách A"]["tong_no"] == 25_000_000)

# ---- Case 2: trả 25tr -> đơn 1 hết 5tr, đơn 2 nhận 20tr (làm lại từ đầu trên khách B)
b1 = ban(kb, 10_000_000); b2 = ban(kb, 20_000_000)       # khách B: 3tr + 10tr + 20tr = 33tr
r = cong_no.thanh_toan("phai_thu", kb.id, so_tien=28_000_000)
kiem_tra("case 2: chia 3tr + 10tr + 15tr thành 3 phiếu thu", [x["gia_tri"] for x in r] == [3_000_000, 10_000_000, 15_000_000])
kiem_tra("case 2: còn 5tr ở phiếu cuối", con_no_ban(kb1.id) == 0 and con_no_ban(b1.id) == 0 and con_no_ban(b2.id) == 5_000_000)
kiem_tra("mỗi phiếu thu gắn đúng phiếu bán, mã PT tăng dần", [x["phieu_ban_id"] for x in r] == [kb1.id, b1.id, b2.id] and r[0]["ma_phieu"] < r[2]["ma_phieu"])

# ---- Vượt tổng nợ / lỗi
phai_bao_loi("thu vượt tổng nợ bị chặn", lambda: cong_no.thanh_toan("phai_thu", kb.id, so_tien=5_000_001), "vượt tổng công nợ")
phai_bao_loi("số tiền phải > 0", lambda: cong_no.thanh_toan("phai_thu", kb.id, so_tien=0), "lớn hơn 0")
phai_bao_loi("loại công nợ sai", lambda: cong_no.thanh_toan("abc", kb.id, so_tien=1), "Loại công nợ")
phai_bao_loi("đối tác không còn nợ", lambda: cong_no.thanh_toan("phai_thu", nv.id, so_tien=1), "không còn công nợ")
kiem_tra("lỗi thì không ghi gì (vẫn còn nợ 5tr)", con_no_ban(b2.id) == 5_000_000)

# ---- Làm tròn / giảm trừ
# Nợ 10.000.358: tiền thu 10.000.000 + giảm trừ 358; đơn mới của khách A
e = ban(ka, 10_000_358 // 1000 * 1000)           # 10.000.000 (giá nguyên nghìn) -> dùng phiếu 9.999.000 + số lẻ bằng giảm trừ bên dưới
e_no = con_no_ban(e.id)
pt = them_phieu_thu(PhieuThu("thu_tien_hang", e_no - 358, giam_tru=358, phieu_ban_id=e.id))
kiem_tra("thu thiếu 358đ kèm giảm trừ: phiếu hết nợ", con_no_ban(e.id) == 0 and pt.giam_tru == 358)
kiem_tra("giảm trừ không vào số tiền thực thu", pt.gia_tri == e_no - 358)
g = ban(ka, 6_000_000)
phai_bao_loi("giảm trừ chỉ để tất toán", lambda: them_phieu_thu(PhieuThu("thu_tien_hang", 1_000_000, giam_tru=500, phieu_ban_id=g.id)), "thu nốt")
phai_bao_loi("giảm trừ > 10.000 bị chặn", lambda: them_phieu_thu(PhieuThu("thu_tien_hang", 6_000_000 - 10_001, giam_tru=10_001, phieu_ban_id=g.id)), "tối đa")
phai_bao_loi("giảm trừ âm", lambda: them_phieu_thu(PhieuThu("thu_tien_hang", 100, giam_tru=-1, phieu_ban_id=g.id)), "không được âm")
phai_bao_loi("giảm trừ cho phiếu thu lẻ", lambda: them_phieu_thu(PhieuThu("thu_khac", 100, giam_tru=5)), "phiếu bán")
them_phieu_thu(PhieuThu("thu_tien_hang", 6_000_000 - 10_000, giam_tru=10_000, phieu_ban_id=g.id))
kiem_tra("giảm trừ đúng ngưỡng 10.000 được", con_no_ban(g.id) == 0)
xoa_phieu_thu(pt.id)
kiem_tra("hủy phiếu thu có giảm trừ: nợ trở lại đủ", con_no_ban(e.id) == e_no)

# ---- Trong thu cả đối tác: bảng phân bổ chỉnh tay có giảm trừ
kn = mo_ket_noi()
xt = cong_no.xem_truoc(kn, "phai_thu", ka.id, 25_000_000 + e_no - 4_000)
kn.close()
kiem_tra("xem trước báo phần còn lại nhỏ có thể làm tròn", xt["phan_bo"][-1]["con_sau"] == 4_000 and xt["phan_bo"][-1]["co_the_giam_tru"] is True)
kiem_tra("phần còn lại lớn không gợi ý giảm trừ", cong_no.phan_bo_fifo(cong_no.phieu_con_no_cua_doi_tac(mo_ket_noi(), "phai_thu", ka.id), 1000)[0]["co_the_giam_tru"] is False)
pb = [{"phieu_id": x["phieu_id"], "gia_tri": x["gia_tri"], "giam_tru": x["con_sau"] if x["co_the_giam_tru"] else 0} for x in xt["phan_bo"]]
r = cong_no.thanh_toan("phai_thu", ka.id, phan_bo=pb)
kiem_tra("thu cả đối tác với giảm trừ ở phiếu cuối: phiếu cuối hết nợ", r[-1]["giam_tru"] == 4_000 and con_no_ban(e.id) == 0)
h = ban(ka, 2_000_000)
phai_bao_loi("phân bổ sai phiếu", lambda: cong_no.thanh_toan("phai_thu", ka.id, phan_bo=[{"phieu_id": kb1.id, "gia_tri": 1}]), "không thuộc")

# ---- Công nợ phải chi
m1 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 10, "chai", don_gia=1_000_000)]); luu_phieu_moi(m1); doi_trang_thai_phieu(m1.id, "hoan_thanh")
m2 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 20, "chai", don_gia=1_000_000)]); luu_phieu_moi(m2); doi_trang_thai_phieu(m2.id, "hoan_thanh")
m3 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 5, "chai", don_gia=1_000_000)]); luu_phieu_moi(m3)     # đặt hàng
c = cn("phai_chi")
kiem_tra("phải chi: chỉ phiếu nhập hoàn thành còn nợ (100.000 đ phiếu đầu + 30tr)", c["tong_no"] == 100_000 + 30_000_000 and c["so_doi_tac"] == 1)
cong_no.thanh_toan("phai_chi", ncc.id, so_tien=100_000 + 10_000_000 + 15_000_000, nguoi_id=nv.id, hinh_thuc="chuyen_khoan")
kn = mo_ket_noi()
kiem_tra("trả NCC chia theo phiếu cũ: phiếu 1 hết, phiếu 2 còn 5tr", doc_phieu(kn, n.id).thanh_dict()["con_no"] == 0 and doc_phieu(kn, m1.id).thanh_dict()["con_no"] == 0
         and doc_phieu(kn, m2.id).thanh_dict()["con_no"] == 5_000_000)
kn.close()
kiem_tra("phải chi còn 5tr", cn("phai_chi")["tong_no"] == 5_000_000)
# giảm trừ phiếu chi: nợ 5tr, trả 4.996.000 + 4.000
r = cong_no.thanh_toan("phai_chi", ncc.id, phan_bo=[{"phieu_id": m2.id, "gia_tri": 4_996_000, "giam_tru": 4_000}])
kiem_tra("phiếu chi có giảm trừ: hết nợ NCC", cn("phai_chi")["tong_no"] == 0 and r[0]["giam_tru"] == 4_000 and r[0]["hinh_thuc"] == "tien_mat")
phai_bao_loi("giảm trừ phiếu chi chỉ để tất toán", lambda: them_phieu_chi(PhieuChi("tra_tien_hang", 100, giam_tru=5, phieu_nhap_id=m1.id)), "phiếu hết nợ")
print("\nTất cả kiểm thử công nợ đều đạt.")

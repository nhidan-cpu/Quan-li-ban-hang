"""Kiểm thử phiếu chi và thanh toán phiếu nhập: trả một phần / nhiều lần, thanh toán ngay, chặn hủy khi đã trả.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_phieu_chi"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, luu_sua_phieu, doi_trang_thai_phieu, xoa_phieu, doc_phieu
from nghiep_vu.phieu_chi import PhieuChi, them_phieu_chi, sua_phieu_chi, xoa_phieu_chi, doc_phieu_chi, tim_kiem
from nghiep_vu import danh_sach_phieu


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


def phieu(pid):
    kn = mo_ket_noi()
    try:
        return doc_phieu(kn, pid).thanh_dict()
    finally:
        kn.close()


tao_bang()
ncc = DoiTac("Công ty A", la_nha_cung_cap=True); luu_doi_tac_moi(ncc)
khach = DoiTac("Khách X", la_khach_hang=True); luu_doi_tac_moi(khach)
nv = DoiTac("Lan", la_noi_bo=True, tab="nhan_vien"); luu_doi_tac_moi(nv)
sp = SanPham("Hàng A", "chai", ["A01"]); luu_san_pham_moi(sp)


def tao_nhap(thanh_toan_ngay=False, so_luong=10):
    p = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, so_luong, "chai", don_gia=100000)], thanh_toan_ngay=thanh_toan_ngay)
    luu_phieu_moi(p)
    return p


# ---- Chưa thanh toán -> trả nhiều lần
n1 = tao_nhap()
kiem_tra("phiếu đặt hàng chưa có tình trạng thanh toán", phieu(n1.id)["tt_thanh_toan"] == "")
phai_bao_loi("phiếu chưa hoàn thành chưa trả tiền được", lambda: them_phieu_chi(
    PhieuChi("tra_tien_hang", 1000, phieu_nhap_id=n1.id)), "chưa hoàn thành")
doi_trang_thai_phieu(n1.id, "hoan_thanh")
d = phieu(n1.id)
kiem_tra("hoàn thành xong: Chưa thanh toán, còn nợ 1.000.000", d["tt_thanh_toan"] == "chua_thanh_toan" and d["con_no"] == 1000000)

pc1 = them_phieu_chi(PhieuChi("tra_tien_hang", 400000, dien_giai="Thanh toán tiền nhập hàng của " + n1.ma_phieu,
                              nguoi_chi_id=nv.id, nguoi_nhan_id=ncc.id, phieu_nhap_id=n1.id))
kiem_tra("mã phiếu chi dạng PC0001", pc1.ma_phieu == "PC0001")
kiem_tra("tên người chi / nhận tự điền theo danh sách", pc1.nguoi_chi_ten == "Lan" and pc1.nguoi_nhan_ten == "Công ty A")
d = phieu(n1.id)
kiem_tra("trả một phần: Thanh toán một phần, còn nợ 600.000", d["tt_thanh_toan"] == "thanh_toan_mot_phan" and d["con_no"] == 600000)
phai_bao_loi("chi vượt số còn nợ bị chặn", lambda: them_phieu_chi(PhieuChi("tra_tien_hang", 600001, phieu_nhap_id=n1.id)), "vượt số còn nợ")
phai_bao_loi("gắn phiếu nhập thì hạng mục phải là Trả tiền hàng", lambda: them_phieu_chi(PhieuChi("chi_khac", 1000, phieu_nhap_id=n1.id)), "Trả tiền hàng")
them_phieu_chi(PhieuChi("tra_tien_hang", 600000, phieu_nhap_id=n1.id))
kiem_tra("trả đủ: Đã thanh toán", phieu(n1.id)["tt_thanh_toan"] == "da_thanh_toan" and phieu(n1.id)["con_no"] == 0)

# ---- Mở lại / hủy bị chặn khi còn phiếu chi
phai_bao_loi("phiếu đã trả tiền không mở lại được", lambda: doi_trang_thai_phieu(n1.id, "dat_hang"), "hủy phiếu chi trước")
phai_bao_loi("báo đúng mã phiếu chi cần hủy", lambda: doi_trang_thai_phieu(n1.id, "dat_hang"), "PC0001")
xoa_phieu_chi(pc1.id)
kiem_tra("hủy phiếu chi: còn nợ tăng lại 400.000", phieu(n1.id)["con_no"] == 400000 and phieu(n1.id)["tt_thanh_toan"] == "thanh_toan_mot_phan")
kn = mo_ket_noi(); kiem_tra("phiếu chi hủy vẫn còn dấu vết", doc_phieu_chi(kn, pc1.id).trang_thai == "da_huy"); kn.close()
phai_bao_loi("phiếu chi đã hủy không sửa được", lambda: sua_phieu_chi(PhieuChi("chi_khac", 5, id=pc1.id)), "đã hủy")

# ---- Sửa phiếu chi
cac = [p for p in tim_kiem(mo_ket_noi()) if p.phieu_nhap_id == n1.id and p.trang_thai == "hoan_thanh"]
pc3 = cac[0]
pc3.gia_tri = 500000; pc3.dien_giai = "sửa tay"; pc3.nguoi_chi_id = None; pc3.nguoi_chi_ten = "Người ngoài"
p = sua_phieu_chi(pc3)
kiem_tra("sửa giá trị / diễn giải / người chi nhập tay", p.gia_tri == 500000 and p.dien_giai == "sửa tay" and p.nguoi_chi_ten == "Người ngoài" and p.nguoi_chi_id is None)
pc3.gia_tri = 1000001
phai_bao_loi("sửa vượt số tiền phiếu nhập bị chặn", lambda: sua_phieu_chi(pc3), "vượt số còn nợ")

# ---- Phiếu chi từ tab Chi (không gắn phiếu nhập)
c = them_phieu_chi(PhieuChi("chi_phi_quan_ly", 250000, ngay_gio="2026-12-01T08:30", dien_giai="Tiền điện", nguoi_nhan_ten="EVN"))
kiem_tra("phiếu chi lẻ: ngày giờ chuẩn hóa, người nhận nhập tay", c.ngay_gio == "2026-12-01 08:30:00" and c.nguoi_nhan_id is None and c.nguoi_nhan_ten == "EVN")
phai_bao_loi("giá trị phải > 0", lambda: them_phieu_chi(PhieuChi("chi_khac", 0)), "lớn hơn 0")
phai_bao_loi("hạng mục sai", lambda: them_phieu_chi(PhieuChi("abc", 10)), "Hạng mục")
phai_bao_loi("ngày giờ sai", lambda: them_phieu_chi(PhieuChi("chi_khac", 10, ngay_gio="hôm qua")), "Ngày giờ")
phai_bao_loi("người chi phải là nhân viên", lambda: them_phieu_chi(PhieuChi("chi_khac", 10, nguoi_chi_id=khach.id)), "nhân viên")
phai_bao_loi("người nhận phải là nhà cung cấp", lambda: them_phieu_chi(PhieuChi("chi_khac", 10, nguoi_nhan_id=khach.id)), "nhà cung cấp")
kiem_tra("tìm theo diễn giải", [x.ma_phieu for x in tim_kiem(mo_ket_noi(), "tiền điện")] == [c.ma_phieu])
kiem_tra("lọc theo hạng mục", all(x.hang_muc == "chi_phi_quan_ly" for x in tim_kiem(mo_ket_noi(), "", "", "chi_phi_quan_ly")))

# ---- Thanh toán ngay
n2 = tao_nhap(thanh_toan_ngay=True, so_luong=3)
kiem_tra("lưu cờ thanh toán ngay", phieu(n2.id)["thanh_toan_ngay"] is True)
kiem_tra("đặt hàng chưa tạo phiếu chi", phieu(n2.id)["da_tra"] == 0)
doi_trang_thai_phieu(n2.id, "hoan_thanh")
d = phieu(n2.id)
kiem_tra("hoàn thành: tự tạo phiếu chi trả đủ", d["da_tra"] == 300000 and d["tt_thanh_toan"] == "da_thanh_toan")
pc = [x for x in tim_kiem(mo_ket_noi()) if x.phieu_nhap_id == n2.id][0]
kiem_tra("phiếu chi tự tạo điền đủ field", pc.hang_muc == "tra_tien_hang" and pc.nguoi_nhan_ten == "Công ty A"
         and pc.dien_giai == f"Thanh toán tiền nhập hàng của {n2.ma_phieu}" and pc.gia_tri == 300000)
phai_bao_loi("phiếu thanh toán ngay cũng phải hủy phiếu chi mới mở lại được", lambda: doi_trang_thai_phieu(n2.id, "dat_hang"), pc.ma_phieu)
xoa_phieu_chi(pc.id)
doi_trang_thai_phieu(n2.id, "dat_hang")
doi_trang_thai_phieu(n2.id, "hoan_thanh")
kiem_tra("hoàn thành lại: tạo thêm 1 phiếu chi mới", phieu(n2.id)["da_tra"] == 300000)

# ---- Xóa hẳn phiếu chi đã hủy; xóa phiếu nhập giữ phiếu chi đã hủy
xoa_phieu_chi(pc1.id)
kn = mo_ket_noi(); kiem_tra("xóa phiếu chi đã hủy: ẩn khỏi giao diện", doc_phieu_chi(kn, pc1.id) is None and kn.execute("SELECT da_xoa FROM phieu_chi WHERE id = ?", (pc1.id,)).fetchone()["da_xoa"] == 1); kn.close()
n3 = tao_nhap()
doi_trang_thai_phieu(n3.id, "hoan_thanh")
x = them_phieu_chi(PhieuChi("tra_tien_hang", 1000, phieu_nhap_id=n3.id)); xoa_phieu_chi(x.id)
doi_trang_thai_phieu(n3.id, "dat_hang")
phai_bao_loi("xóa phiếu nhập còn chứng từ chi thì phải hỏi lại", lambda: xoa_phieu(n3.id), "đã phát sinh chứng từ liên quan chi, bạn có muốn xóa không?")
kn = mo_ket_noi(); kiem_tra("chưa đồng ý thì phiếu nhập và phiếu chi còn nguyên", doc_phieu(kn, n3.id) is not None and doc_phieu_chi(kn, x.id) is not None); kn.close()
xoa_phieu(n3.id, xoa_kem_chung_tu=True)
kn = mo_ket_noi(); kiem_tra("đồng ý thì xóa mềm cả phiếu chi (còn trong db, ẩn khỏi giao diện)", doc_phieu(kn, n3.id) is None and doc_phieu_chi(kn, x.id) is None
    and kn.execute("SELECT da_xoa, phieu_nhap_id FROM phieu_chi WHERE id = ?", (x.id,)).fetchone()["da_xoa"] == 1); kn.close()

# ---- Danh sách phiếu
kn = mo_ket_noi()
ds = danh_sach_phieu.liet_ke_phieu(kn, "", "phieu_chi")
kiem_tra("danh sách phiếu có loại Phiếu chi", len(ds) > 0 and all(p["ten_loai"] == "Phiếu chi" for p in ds))
ds = danh_sach_phieu.liet_ke_phieu(kn, "", "nhap_hang")
kiem_tra("danh sách phiếu nhập có tt thanh toán", {p["ma_phieu"]: p["ten_tt_thanh_toan"] for p in ds}[n1.ma_phieu] == "Thanh toán một phần")
kiem_tra("lọc Đặt hàng không có phiếu chi", all(p["loai"] != "phieu_chi" for p in danh_sach_phieu.liet_ke_phieu(kn, "", "", "dat_hang")))
kn.close()
print("\nTất cả kiểm thử phiếu chi đều đạt.")

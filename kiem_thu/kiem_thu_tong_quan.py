"""Kiểm thử số liệu trang Tổng quan (dashboard). Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_tong_quan"""
import tempfile
from datetime import date, timedelta
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.bang_gia import dat_gia_don_vi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu
from nghiep_vu.phieu_ban import PhieuBan, DongPhieuBan, luu_phieu_ban_moi, doi_trang_thai_phieu_ban
from nghiep_vu.phieu_thu import PhieuThu, them_phieu_thu
from nghiep_vu.phieu_chi import PhieuChi, them_phieu_chi
from nghiep_vu import tong_quan


def kiem_tra(mo_ta, dieu_kien):
    print(("ĐẠT   " if dieu_kien else "LỖI   ") + mo_ta)
    assert dieu_kien, mo_ta


def phai_bao_loi(mo_ta, ham, doan):
    try:
        ham()
    except ValueError as loi:
        kiem_tra(mo_ta, doan in str(loi))
        return
    kiem_tra(mo_ta + " (đáng lẽ phải báo lỗi)", False)


tao_bang()
ncc = DoiTac("NCC A", la_nha_cung_cap=True); luu_doi_tac_moi(ncc)
ka = DoiTac("Khách A", la_khach_hang=True); luu_doi_tac_moi(ka)
a = SanPham("Nước A", "chai", ["A01"], nhan_hang="Aqua", dinh_muc_ton=100); luu_san_pham_moi(a)
b = SanPham("Bánh B", "gói", ["B01"], nhan_hang="", dinh_muc_ton=0); luu_san_pham_moi(b)
dat_gia_don_vi(2, a.id, "", 50000); dat_gia_don_vi(2, b.id, "", 20000)

# Trước khi có dữ liệu: mọi số bằng 0, không lỗi
tq = tong_quan.tong_quan("thang_nay")
kiem_tra("chưa có dữ liệu: doanh thu 0, không so sánh được, danh sách trống",
         tq["doanh_thu"]["gia_tri"] == 0 and tq["doanh_thu"]["so_sanh"] is None and tq["co_cau"]["nhom"] == [] and tq["top_ban_chay"] == [] and tq["hoat_dong"] == [])

n1 = PhieuNhap(ncc.id, [DongPhieuNhap(a.id, 60, "chai", 1, 10000), DongPhieuNhap(b.id, 50, "gói", 1, 5000)])
luu_phieu_moi(n1); doi_trang_thai_phieu(n1.id, "hoan_thanh")          # tồn A 60 (< định mức 100), B 50; giá trị = 600.000 + 250.000
p1 = PhieuBan(khach_hang_id=ka.id, cac_dong=[DongPhieuBan(a.id, 10), DongPhieuBan(b.id, 5)])
luu_phieu_ban_moi(p1); doi_trang_thai_phieu_ban(p1.id, "hoan_thanh")   # 500.000 + 100.000 = 600.000
them_phieu_thu(PhieuThu("thu_tien_hang", 200000, phieu_ban_id=p1.id))
them_phieu_chi(PhieuChi("chi_phi_quan_ly", 70000, dien_giai="Điện"))
them_phieu_chi(PhieuChi("tra_tien_hang", 300000, phieu_nhap_id=n1.id))   # trả tiền hàng không tính vào chi phí

tq = tong_quan.tong_quan("thang_nay")
kiem_tra("doanh thu 600.000, chi phí 70.000 (không tính trả tiền hàng)", tq["doanh_thu"]["gia_tri"] == 600000 and tq["chi_phi"]["gia_tri"] == 70000)
kiem_tra("công nợ phải thu = 600.000 - 200.000 = 400.000", tq["cong_no"]["gia_tri"] == 400000)
kiem_tra("giá trị tồn: A còn 50 x 10.000, B còn 45 x 5.000 = 725.000", tq["ton_kho"]["gia_tri"] == 725000)
kiem_tra("cơ cấu theo nhãn hàng: Aqua 500.000 (83,3%), Chưa phân loại 100.000",
         [(m["ten"], m["gia_tri"]) for m in tq["co_cau"]["nhom"]] == [("Aqua", 500000), ("Chưa phân loại", 100000)] and tq["co_cau"]["nhom"][0]["ty_le"] == 83.3)
kiem_tra("top bán chạy theo số lượng: Nước A 10, Bánh B 5", [(m["ten"], m["sl"]) for m in tq["top_ban_chay"]] == [("Nước A", 10), ("Bánh B", 5)])
kiem_tra("sắp hết: chỉ Nước A (tồn 50 < định mức 100), 50 = đúng nửa định mức nên là Sắp hết",
         [(m["ten"], m["ton"], m["tt"]) for m in tq["sap_het"]["dong"]] == [("Nước A", 50, "Sắp hết")] and tq["sap_het"]["tong"] == 1)
loai = [m["loai"] for m in tq["hoat_dong"]]
kiem_tra("hoạt động gần đây có đủ bán, nhập, thu, chi", {"ban", "nhap", "thu", "chi"} <= set(loai) and len(loai) <= 5)
kiem_tra("kỳ trước chưa có gì nên chưa so sánh được", tq["doanh_thu"]["so_sanh"] is None)

# Phiếu đặt hàng chưa hoàn thành không làm số đổi
p2 = PhieuBan(khach_hang_id=ka.id, cac_dong=[DongPhieuBan(a.id, 1)]); luu_phieu_ban_moi(p2)
kiem_tra("phiếu đặt hàng không tính vào doanh thu", tong_quan.tong_quan("thang_nay")["doanh_thu"]["gia_tri"] == 600000)

# Kỳ: so sánh với kỳ trước
hn = date(2026, 3, 31)
t, d, tt, dt = tong_quan.khoang_ky("thang_nay", hn)
kiem_tra("tháng này 31/3: kỳ trước là 1/2 - 28/2 (kẹp theo số ngày của tháng trước)", (t, d, tt, dt) == (date(2026, 3, 1), hn, date(2026, 2, 1), date(2026, 2, 28)))
t, d, tt, dt = tong_quan.khoang_ky("thang_truoc", hn)
kiem_tra("tháng trước: cả tháng 2 so với cả tháng 1", (t, d, tt, dt) == (date(2026, 2, 1), date(2026, 2, 28), date(2026, 1, 1), date(2026, 1, 31)))
t, d, tt, dt = tong_quan.khoang_ky("nam_nay", date(2024, 2, 29))
kiem_tra("năm nay 29/2/2024: kỳ trước kẹp về 28/2/2023", (tt, dt) == (date(2023, 1, 1), date(2023, 2, 28)))
t, d, tt, dt = tong_quan.khoang_ky("hom_nay", hn)
kiem_tra("hôm nay so với hôm qua", (t, d, tt, dt) == (hn, hn, hn - timedelta(days=1), hn - timedelta(days=1)))
kiem_tra("so sánh %: 150 so với 100 là +50%", tong_quan._phan_tram(150, 100) == 50.0 and tong_quan._phan_tram(50, 100) == -50.0 and tong_quan._phan_tram(5, 0) is None)
phai_bao_loi("kỳ không hợp lệ", lambda: tong_quan.tong_quan("quy_nay"), "Kỳ không hợp lệ")

# Biểu đồ
bd = tong_quan.bieu_do(7)
kiem_tra("biểu đồ 7 ngày: 7 điểm, hôm nay có doanh thu 600.000 và chi phí 70.000",
         len(bd["nhan"]) == 7 and bd["doanh_thu"][-1] == 600000 and bd["chi_phi"][-1] == 70000 and sum(bd["doanh_thu"][:-1]) == 0)
kiem_tra("biểu đồ 30 ngày: theo ngày, 30 điểm", len(tong_quan.bieu_do(30)["nhan"]) == 30)
bd90 = tong_quan.bieu_do(90)
kiem_tra("biểu đồ 3 tháng: theo tuần, tổng doanh thu vẫn 600.000", 12 <= len(bd90["nhan"]) <= 14 and sum(bd90["doanh_thu"]) == 600000)
bd365 = tong_quan.bieu_do(365)
kiem_tra("biểu đồ 1 năm: theo tháng, 12-13 điểm, tổng doanh thu 600.000", 12 <= len(bd365["nhan"]) <= 13 and sum(bd365["doanh_thu"]) == 600000 and sum(bd365["chi_phi"]) == 70000)
phai_bao_loi("khoảng ngày không hợp lệ", lambda: tong_quan.bieu_do(10), "không hợp lệ")

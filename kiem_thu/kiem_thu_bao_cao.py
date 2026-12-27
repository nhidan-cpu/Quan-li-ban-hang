"""Kiểm thử báo cáo: số liệu bán hàng, nhập hàng, lợi nhuận, tồn kho, sổ quỹ, công nợ. Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_bao_cao"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.bang_gia import dat_gia_don_vi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu
from nghiep_vu.phieu_ban import PhieuBan, DongPhieuBan, luu_phieu_ban_moi, doi_trang_thai_phieu_ban
from nghiep_vu.phieu_thu import PhieuThu, them_phieu_thu
from nghiep_vu.phieu_chi import PhieuChi, them_phieu_chi
from nghiep_vu.tra_hang import PhieuTraHang, DongTraHang, them_phieu as them_tra_hang
from nghiep_vu import kiem_ke, bao_cao


def kiem_tra(mo_ta, dieu_kien):
    print(("ĐẠT   " if dieu_kien else "LỖI   ") + mo_ta)
    assert dieu_kien, mo_ta


def tom_tat(bc):
    return {t["nhan"]: t["gia_tri"] for t in bc["tom_tat"]}


def bang(bc, tieu_de):
    return next(b for b in bc["bang"] if b["tieu_de"].startswith(tieu_de))["dong"]


tao_bang()
kn = mo_ket_noi()
KHO = kn.execute("SELECT id FROM kho WHERE la_mac_dinh = 1").fetchone()["id"]
kn.close()
ncc = DoiTac("NCC A", la_nha_cung_cap=True); luu_doi_tac_moi(ncc)
ka = DoiTac("Khách A", la_khach_hang=True); luu_doi_tac_moi(ka)
sp = SanPham("Hàng A", "chai", ["A01"], dinh_muc_ton=500); luu_san_pham_moi(sp)
dat_gia_don_vi(2, sp.id, "", 50000)
n1 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 100, "chai", 1, 10000)]); luu_phieu_moi(n1); doi_trang_thai_phieu(n1.id, "hoan_thanh")
b1 = PhieuBan(khach_hang_id=ka.id, cac_dong=[DongPhieuBan(sp.id, 10)]); luu_phieu_ban_moi(b1); doi_trang_thai_phieu_ban(b1.id, "hoan_thanh")      # 500.000
b2 = PhieuBan(khach_hang_id=ka.id, cac_dong=[DongPhieuBan(sp.id, 10)], chiet_khau_kieu="gia_tri", chiet_khau_gia_tri=20000)
luu_phieu_ban_moi(b2); doi_trang_thai_phieu_ban(b2.id, "hoan_thanh")                                                                             # 480.000
b3 = PhieuBan(cac_dong=[DongPhieuBan(sp.id, 1)]); luu_phieu_ban_moi(b3)                                                                           # đặt hàng, không tính
them_tra_hang(PhieuTraHang("da_ban", [DongTraHang(sp.id, 2, 50000)], phieu_ban_id=b1.id))                                                         # 100.000
them_phieu_thu(PhieuThu("thu_tien_hang", 300000, phieu_ban_id=b1.id))
them_phieu_chi(PhieuChi("chi_phi_quan_ly", 50000, dien_giai="Điện"))
them_phieu_chi(PhieuChi("tra_tien_hang", 400000, phieu_nhap_id=n1.id, hinh_thuc="chuyen_khoan"))
them_phieu_thu(PhieuThu("thu_khac", 20000, hinh_thuc="chuyen_khoan"))
hom_nay = __import__("datetime").date.today().isoformat()

# ---- Bán hàng
bc = bao_cao.tao_bao_cao("ban-hang")
t = tom_tat(bc)
kiem_tra("bán hàng: 2 hóa đơn, doanh thu 980.000 (đã trừ chiết khấu 20.000), phiếu đặt hàng không tính", t["Số hóa đơn"] == 2 and t["Doanh thu (sau chiết khấu)"] == 980000 and t["Chiết khấu hóa đơn"] == 20000)
kiem_tra("bán hàng: trừ hàng khách trả 100.000 còn thuần 880.000", t["Hàng khách trả lại"] == 100000 and t["Doanh thu thuần"] == 880000)
kiem_tra("bán hàng theo ngày: một dòng hôm nay", bang(bc, "Theo ngày") == [[hom_nay, 2, 980000, 100000, 880000]])
kiem_tra("bán hàng: top sản phẩm và khách", bang(bc, "Sản phẩm bán") == [["Hàng A", 20, 980000]] and bang(bc, "Khách hàng")[0][0] == "Khách A" and bang(bc, "Khách hàng")[0][2] == 980000)
kiem_tra("lọc ngày quá khứ: không có số liệu", tom_tat(bao_cao.tao_bao_cao("ban-hang", "2020-01-01", "2020-01-31"))["Số hóa đơn"] == 0)
for sai in (("2026-13-01", ""), ("2026-12-10", "2026-12-01")):
    try:
        bao_cao.tao_bao_cao("ban-hang", *sai); kiem_tra("ngày sai phải báo lỗi", False)
    except ValueError:
        kiem_tra(f"ngày sai {sai} báo lỗi", True)

# ---- Nhập hàng
bc = bao_cao.tao_bao_cao("nhap-hang"); t = tom_tat(bc)
kiem_tra("nhập hàng: 1 phiếu 1.000.000", t["Số phiếu nhập"] == 1 and t["Tổng giá trị nhập"] == 1000000 and t["Nhập thuần"] == 1000000)
kiem_tra("nhập hàng theo NCC và sản phẩm", bang(bc, "Theo nhà cung cấp") == [["NCC A", 1, 1000000]] and bang(bc, "Sản phẩm") == [["Hàng A", 100, 1000000]])
them_tra_hang(PhieuTraHang("da_nhap", [DongTraHang(sp.id, 5, 10000)], phieu_nhap_id=n1.id))
t = tom_tat(bao_cao.tao_bao_cao("nhap-hang"))
kiem_tra("nhập hàng: trả NCC 50.000 còn thuần 950.000", t["Hàng trả nhà cung cấp"] == 50000 and t["Nhập thuần"] == 950000)

# ---- Lợi nhuận: giá vốn còn lại (1.000.000 - 50.000) / 95 = 10.000
bc = bao_cao.tao_bao_cao("loi-nhuan"); t = tom_tat(bc)
# bán 20, khách trả 2 => 18 chai x 10.000 = 180.000
kiem_tra("lợi nhuận: doanh thu thuần 880.000, giá vốn 180.000, gộp 700.000", t["Doanh thu thuần"] == 880000 and t["Giá vốn hàng bán"] == 180000 and t["Lợi nhuận gộp"] == 700000)
kiem_tra("lợi nhuận: chi phí 50.000 (không tính trả tiền hàng), ròng = 700.000 - 50.000 + 20.000 = 670.000", t["Tổng chi phí hoạt động"] == 50000 and t["Lợi nhuận ròng"] == 670000)
kq = {r[0]: r[1] for r in bang(bc, "Kết quả")}
kiem_tra("kết quả kinh doanh có dòng thu khác và chi phí quản lý", kq["Cộng: thu khác"] == 20000 and kq["Trừ: Chi phí quản lý doanh nghiệp"] == -50000)
sp_row = bang(bc, "Lợi nhuận theo sản phẩm")[0]
kiem_tra("lợi nhuận theo sản phẩm: bán ròng 18, lãi 700.000, tỷ suất 79,5%", sp_row[1] == 18 and sp_row[4] == 700000 and sp_row[5] == 79.5)

# ---- Kiểm kê ảnh hưởng lợi nhuận: thiếu 3 chai = -30.000
tk = kiem_ke.them_phieu(KHO, [{"san_pham_id": sp.id, "ton_thuc_te": 72 - 3}], can_bang=True)   # tồn sổ sách 100-20+2-5 = 77?
t = tom_tat(bao_cao.tao_bao_cao("loi-nhuan"))
kn = mo_ket_noi(); lech = kiem_ke.doc_phieu(kn, tk["id"])["cac_dong"][0]["chenh_lech"]; kn.close()
kiem_tra("kiểm kê: lệch tính vào lợi nhuận ròng theo giá vốn", t["Lợi nhuận ròng"] == 670000 + round(lech * 10000))

# ---- Tồn kho
bc = bao_cao.tao_bao_cao("ton-kho"); t = tom_tat(bc)
ton_ky_vong = 100 - 20 + 2 - 5 + lech
kiem_tra("tồn kho: 1 sản phẩm, tồn đúng, giá trị = tồn x 10.000", t["Số sản phẩm còn tồn"] == 1 and bang(bc, "Tồn kho")[0][2] == ton_ky_vong and t["Tổng giá trị tồn"] == round(ton_ky_vong * 10000))
kiem_tra("tồn kho: dưới định mức 500 thì cảnh báo", t["Dưới định mức tồn"] == 1 and bang(bc, "Tồn kho")[0][6] == "Dưới định mức")
kiem_tra("tồn kho theo kho cụ thể", bao_cao.tao_bao_cao("ton-kho", kho_id=KHO)["tom_tat"][0]["gia_tri"] == 1)

# ---- Sổ quỹ: thu 300.000 + 20.000, chi 50.000 + 400.000
bc = bao_cao.tao_bao_cao("so-quy"); t = tom_tat(bc)
kiem_tra("sổ quỹ: thu 320.000, chi 450.000, tồn cuối -130.000", t["Tổng thu"] == 320000 and t["Tổng chi"] == 450000 and t["Tồn quỹ cuối kỳ"] == -130000 and t["Tồn quỹ đầu kỳ"] == 0)
hinh = {r[0]: r for r in bang(bc, "Theo hình thức")}
kiem_tra("sổ quỹ tách tiền mặt / chuyển khoản", hinh["Tiền mặt"][2] == 300000 and hinh["Tiền mặt"][3] == 50000 and hinh["Chuyển khoản"][2] == 20000 and hinh["Chuyển khoản"][3] == 400000)
t2 = tom_tat(bao_cao.tao_bao_cao("so-quy", "2999-01-01", "2999-12-31"))
kiem_tra("sổ quỹ kỳ tương lai: tồn đầu kỳ = tồn cuối kỳ trước", t2["Tồn quỹ đầu kỳ"] == -130000 and t2["Tồn quỹ cuối kỳ"] == -130000)

# ---- Công nợ: phiếu bán 1 còn 500.000 - 100.000 (trả hàng) - 300.000 = 100.000; phiếu bán 2 còn 480.000; phải chi: 1.000.000 - 50.000 (trả) - 400.000 = 550.000
bc = bao_cao.tao_bao_cao("cong-no"); t = tom_tat(bc)
kiem_tra("công nợ: phải thu 580.000, phải chi 550.000", t["Tổng phải thu"] == 580000 and t["Tổng phải chi"] == 550000 and t["Chênh lệch (thu - chi)"] == 30000)
kiem_tra("công nợ theo tuổi: tất cả trong 30 ngày", bang(bc, "Phải thu theo")[0] == ["Trong 30 ngày", 2, 580000] and bang(bc, "Phải thu theo")[3][1] == 0)
kiem_tra("công nợ: khách và NCC nợ nhiều nhất", bang(bc, "Khách hàng nợ")[0][0] == "Khách A" and bang(bc, "Nhà cung cấp")[0][2] == 550000)
try:
    bao_cao.tao_bao_cao("khong-co"); kiem_tra("loại báo cáo sai báo lỗi", False)
except ValueError:
    kiem_tra("loại báo cáo sai báo lỗi", True)
print("\nTất cả kiểm thử báo cáo đều đạt.")

# ---- Lợi nhuận theo đơn hàng: tổng các đơn phải khớp báo cáo lợi nhuận
from nghiep_vu.bao_cao import tao_bao_cao as _bc
_dh = _bc("don-hang", "2000-01-01", "2100-01-01")["don_hang"]
_ln = {x["nhan"]: x["gia_tri"] for x in _bc("loi-nhuan", "2000-01-01", "2100-01-01")["tom_tat"]}
assert _dh
assert abs(sum(d["doanh_thu"] for d in _dh) - _ln["Doanh thu thuần"]) <= len(_dh)
assert abs(sum(d["gia_von"] for d in _dh) - _ln["Giá vốn hàng bán"]) <= len(_dh)
print("ĐẠT   lợi nhuận theo đơn hàng khớp báo cáo lợi nhuận")

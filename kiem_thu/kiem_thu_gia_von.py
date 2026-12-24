"""Kiểm thử giá vốn bình quân và gợi ý nhập gần nhất. Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_gia_von"""
import tempfile
from datetime import datetime
from pathlib import Path

# Trỏ cơ sở dữ liệu sang file tạm TRƯỚC khi dùng bất kỳ hàm nào khác
from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, DonViChuyenDoi, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu
from nghiep_vu.gia_von import tinh_gia_von, goi_y_nhap_gan_nhat


def kiem_tra(mo_ta, dieu_kien):
    """In ĐẠT hoặc LỖI cho từng kiểm thử; LỖI thì dừng ngay."""
    print(("ĐẠT   " if dieu_kien else "LỖI   ") + mo_ta)
    assert dieu_kien, mo_ta


def gan_bang(a, b):
    """Hai số gần bằng nhau (bỏ qua sai số rất nhỏ của số thập phân)."""
    return abs(a - b) < 1e-6


def gia_von():
    ket_noi = mo_ket_noi()
    ket_qua = tinh_gia_von(ket_noi)
    ket_noi.close()
    return ket_qua


def goi_y():
    ket_noi = mo_ket_noi()
    ket_qua = goi_y_nhap_gan_nhat(ket_noi)
    ket_noi.close()
    return ket_qua


def lap_phieu(ncc, cac_dong, loai_ck="phan_tram", gia_tri_ck=0, hoan_thanh_luc=None):
    """Lập một phiếu nhập; có hoan_thanh_luc thì hoàn thành luôn vào thời điểm đó."""
    phieu = PhieuNhap(ncc.id, cac_dong, loai_ck, gia_tri_ck)
    luu_phieu_moi(phieu, datetime(2026, 11, 30, 8, 0))
    if hoan_thanh_luc is not None:
        doi_trang_thai_phieu(phieu.id, "hoan_thanh", hoan_thanh_luc)
    return phieu


# ---------------------------------------------------------------- Dữ liệu mẫu
tao_bang()
ncc_a = DoiTac("Công ty ABC", la_nha_cung_cap=True)
ncc_b = DoiTac("Công ty XYZ", la_nha_cung_cap=True)
luu_doi_tac_moi(ncc_a)
luu_doi_tac_moi(ncc_b)
sp = SanPham("Nước xả Comfort túi", "túi", ["893001"], [DonViChuyenDoi("893099", "thùng", 12)])
sp2 = SanPham("Nước suối", "chai", ["111"])
sp3 = SanPham("Bột giặt Omo", "gói", ["222"], [DonViChuyenDoi("222-T", "thùng", 24)])
sp_chua_nhap = SanPham("Chưa từng nhập", "cái", ["333"])
for san_pham in (sp, sp2, sp3, sp_chua_nhap):
    luu_san_pham_moi(san_pham)

# ---------------------------------------------------------------- Chưa có phiếu hoàn thành
kiem_tra("chưa có phiếu hoàn thành thì chưa có giá vốn", gia_von() == {})
kiem_tra("chưa có phiếu hoàn thành thì chưa có gợi ý", goi_y() == {})

# ---------------------------------------------------------------- Một phiếu: 10 thùng x 275.004 (= 120 túi)
p1 = lap_phieu(ncc_a, [DongPhieuNhap(sp.id, 10, "thùng", 12, 275004)], hoan_thanh_luc=datetime(2026, 12, 1, 9, 0))
kiem_tra("giá vốn một phiếu: 2.750.040 / 120 túi = 22.917", gan_bang(gia_von()[sp.id], 22917))
kiem_tra("gợi ý lấy từ phiếu đó, kiểu chia thẳng, 22.917/túi",
         goi_y()[sp.id]["ten_nha_cung_cap"] == "Công ty ABC"
         and goi_y()[sp.id]["kieu"] == "chia_thang"
         and "22.917/túi" in goi_y()[sp.id]["mo_ta"])

# ---------------------------------------------------------------- Phiếu chưa hoàn thành và phiếu hủy không tính
lap_phieu(ncc_b, [DongPhieuNhap(sp.id, 100, "túi", 1, 1000)])
p_huy = lap_phieu(ncc_b, [DongPhieuNhap(sp.id, 100, "túi", 1, 1000)])
doi_trang_thai_phieu(p_huy.id, "da_huy")
kiem_tra("phiếu đặt hàng và phiếu đã hủy không làm đổi giá vốn", gan_bang(gia_von()[sp.id], 22917))

# ---------------------------------------------------------------- Hai phiếu: bình quân
p2 = lap_phieu(ncc_b, [DongPhieuNhap(sp.id, 60, "túi", 1, 24000)], hoan_thanh_luc=datetime(2026, 12, 2, 9, 0))
kiem_tra("bình quân hai phiếu: (2.750.040 + 1.440.000) / 180 = 23.278", gan_bang(gia_von()[sp.id], 23278))
kiem_tra("gợi ý là lần nhập gần nhất (Công ty XYZ, chia thẳng 24.000/túi)",
         goi_y()[sp.id]["ten_nha_cung_cap"] == "Công ty XYZ"
         and "chia thẳng" in goi_y()[sp.id]["mo_ta"]
         and "24.000/túi" in goi_y()[sp.id]["mo_ta"])

# ---------------------------------------------------------------- Mở lại phiếu thì tính lại
doi_trang_thai_phieu(p2.id, "dat_hang")
kiem_tra("mở lại phiếu 2 thì giá vốn về 22.917", gan_bang(gia_von()[sp.id], 22917))
kiem_tra("mở lại phiếu 2 thì gợi ý quay về Công ty ABC", goi_y()[sp.id]["ten_nha_cung_cap"] == "Công ty ABC")
doi_trang_thai_phieu(p2.id, "hoan_thanh", datetime(2026, 12, 5, 9, 0))
kiem_tra("hoàn thành lại phiếu 2 thì giá vốn lại là 23.278", gan_bang(gia_von()[sp.id], 23278))

# ---------------------------------------------------------------- Chiết khấu dòng và chiết khấu tổng của phiếu
# Dòng 1: 10 chai x 10.000 = 100.000. Dòng 2: 10 chai x 40.000, chiết khấu 25% = 300.000.
# Tiền hàng 400.000, chiết khấu tổng 10% = 40.000, còn 360.000 cho 20 chai = 18.000/chai.
lap_phieu(ncc_a, [DongPhieuNhap(sp2.id, 10, "chai", 1, 10000), DongPhieuNhap(sp2.id, 10, "chai", 1, 40000, 25)],
          "phan_tram", 10, hoan_thanh_luc=datetime(2026, 12, 3, 9, 0))
kiem_tra("chiết khấu tổng chia vào các dòng: 360.000 / 20 chai = 18.000", gan_bang(gia_von()[sp2.id], 18000))

# ---------------------------------------------------------------- Gợi ý kiểu chiết khấu
# 2 thùng (24 gói/thùng) giá niêm yết 917.808/thùng (= 38.242/gói), chiết khấu 18%
lap_phieu(ncc_a, [DongPhieuNhap(sp3.id, 2, "thùng", 24, 917808, 18)], hoan_thanh_luc=datetime(2026, 12, 4, 9, 0))
g = goi_y()[sp3.id]
kiem_tra("gợi ý kiểu chiết khấu: đúng kiểu và 18%", g["kieu"] == "chiet_khau" and gan_bang(g["chiet_khau_phan_tram"], 18))
kiem_tra("gợi ý: giá niêm yết 38.242/gói, sau chiết khấu 31.358,44/gói",
         gan_bang(g["gia_truoc_chiet_khau"], 38242) and abs(g["gia_sau_chiet_khau"] - 31358.44) < 0.001)
kiem_tra("câu mô tả có chiết khấu 18% và giá", "chiết khấu 18%" in g["mo_ta"] and "38.242" in g["mo_ta"]
         and "31.358,44" in g["mo_ta"])
kiem_tra("giá vốn tính theo thành tiền đã làm tròn: 1.505.205 / 48 gói", gan_bang(gia_von()[sp3.id], 1505205 / 48))

# ---------------------------------------------------------------- Sản phẩm chưa từng nhập
kiem_tra("sản phẩm chưa có phiếu hoàn thành thì không có giá vốn và gợi ý",
         sp_chua_nhap.id not in gia_von() and sp_chua_nhap.id not in goi_y())

print("\nTất cả kiểm thử đều đạt.")
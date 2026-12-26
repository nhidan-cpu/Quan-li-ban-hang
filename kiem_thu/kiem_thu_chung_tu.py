"""Kiểm thử: phiếu nhập không chọn nhà cung cấp, danh sách chứng từ phát sinh, mẫu in trong cài đặt.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_chung_tu"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu, doc_phieu, lay_ncc_le
from nghiep_vu.phieu_chi import PhieuChi, them_phieu_chi
from nghiep_vu import chung_tu, cai_dat


def kiem_tra(mo_ta, dieu_kien):
    print(("ĐẠT   " if dieu_kien else "LỖI   ") + mo_ta)
    assert dieu_kien, mo_ta


tao_bang()
sp = SanPham("Hàng thử", "cái", ["T01"]); luu_san_pham_moi(sp)

# Nhà cung cấp lẻ: tạo một lần, dùng lại
a = lay_ncc_le(); b = lay_ncc_le()
kiem_tra("nhà cung cấp lẻ chỉ tạo một lần", a == b)
kn = mo_ket_noi()
kiem_tra("nhà cung cấp lẻ là nhà cung cấp đang giao dịch", kn.execute("SELECT la_nha_cung_cap, dang_giao_dich FROM doi_tac WHERE id = ?", (a,)).fetchone()[:] == (1, 1))
kn.close()
p = PhieuNhap(lay_ncc_le(), [DongPhieuNhap(sp.id, 2, "cái", don_gia=1000)])
luu_phieu_moi(p); pid = p.id
doi_trang_thai_phieu(pid, "hoan_thanh")
x = them_phieu_chi(PhieuChi("tra_tien_hang", 500, phieu_nhap_id=pid))

kn = mo_ket_noi()
ds = chung_tu.liet_ke(kn, "phieu_nhap", pid)
kiem_tra("liệt kê chứng từ: có 1 phiếu chi, đúng số tiền", len(ds) == 1 and ds[0]["loai"] == "phieu_chi" and ds[0]["gia_tri"] == 500 and ds[0]["id"] == x.id)
kn.close()

# Mẫu in
kiem_tra("mẫu in mặc định là A4", cai_dat.doc_tat_ca()["mau_in"] == "a4")
cai_dat.luu({"mau_in": "nhiet58"})
kiem_tra("lưu mẫu in nhiệt 58mm", cai_dat.doc_tat_ca()["mau_in"] == "nhiet58")
try:
    cai_dat.luu({"mau_in": "khac"})
except ValueError:
    kiem_tra("mẫu in lạ bị từ chối", cai_dat.doc_tat_ca()["mau_in"] == "nhiet58")
else:
    kiem_tra("mẫu in lạ bị từ chối", False)

print("\nTất cả kiểm thử chứng từ đều đạt.")

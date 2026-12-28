"""Kiểm thử trả hàng: trả hàng đã bán (tồn tăng) và trả hàng đã nhập (tồn giảm, giá vốn tính lại), theo hóa đơn và không theo hóa đơn.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_tra_hang"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, DonViChuyenDoi, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.bang_gia import dat_gia_don_vi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu, doc_phieu as doc_phieu_nhap
from nghiep_vu.phieu_ban import PhieuBan, DongPhieuBan, luu_phieu_ban_moi, doi_trang_thai_phieu_ban, doc_phieu_ban
from nghiep_vu.phieu_chi import PhieuChi, them_phieu_chi
from nghiep_vu.phieu_thu import PhieuThu, them_phieu_thu
from nghiep_vu.ton_kho import ton_cua_san_pham
from nghiep_vu.gia_von import tinh_gia_von
from nghiep_vu import tra_hang
from nghiep_vu.tra_hang import PhieuTraHang, DongTraHang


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


def ton():
    kn = mo_ket_noi()
    try:
        return ton_cua_san_pham(kn, sp.id)
    finally:
        kn.close()


def gia_von():
    kn = mo_ket_noi()
    try:
        return tinh_gia_von(kn)[sp.id]
    finally:
        kn.close()


def ban_goc(id_):
    kn = mo_ket_noi(); p = doc_phieu_ban(kn, id_); kn.close(); return p


def nhap_goc(id_):
    kn = mo_ket_noi(); p = doc_phieu_nhap(kn, id_).thanh_dict(); kn.close(); return p


tao_bang()
kn = mo_ket_noi()
BAN_LE = kn.execute("SELECT id FROM bang_gia WHERE ma_mac_dinh = 'ban_le'").fetchone()["id"]
kn.close()
ncc = DoiTac("NCC A", la_nha_cung_cap=True); luu_doi_tac_moi(ncc)
kh = DoiTac("Khách A", la_khach_hang=True); luu_doi_tac_moi(kh)
sp = SanPham("Hàng A", "chai", ["A01"], [DonViChuyenDoi("A01-T", "thùng", 12)]); luu_san_pham_moi(sp)
dat_gia_don_vi(BAN_LE, sp.id, "", 50000)

n1 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 100, "chai", 1, 10000)]); luu_phieu_moi(n1); doi_trang_thai_phieu(n1.id, "hoan_thanh")
b1 = PhieuBan(khach_hang_id=kh.id, cac_dong=[DongPhieuBan(sp.id, 10)]); luu_phieu_ban_moi(b1); doi_trang_thai_phieu_ban(b1.id, "hoan_thanh")
kiem_tra("tồn ban đầu 100 - 10 = 90, nợ phiếu bán 500.000", ton() == 90 and ban_goc(b1.id)["con_no"] == 500000)

# ---- Trả hàng đã bán theo hóa đơn
kn = mo_ket_noi(); hd = tra_hang.doc_hoa_don(kn, "da_ban", b1.id); kn.close()
kiem_tra("hóa đơn bán: dòng trả được 10, đơn giá mặc định 50.000", hd["cac_dong"][0]["con_tra_duoc"] == 10 and hd["cac_dong"][0]["don_gia"] == 50000)
t1 = tra_hang.them_phieu(PhieuTraHang("da_ban", [DongTraHang(sp.id, 3, 50000)], phieu_ban_id=b1.id))
kiem_tra("mã phiếu dạng THddmmyy-xxxx", t1["ma_phieu"].startswith("TH") and len(t1["ma_phieu"]) == 13 and t1["ma_phieu"].endswith("-0001"))
kiem_tra("trả 3: tồn 93, tổng 150.000", ton() == 93 and t1["tong_tien"] == 150000 and t1["cac_dong"][0]["thanh_tien"] == 150000)
kiem_tra("trả hàng trừ vào công nợ phiếu bán: còn nợ 350.000", ban_goc(b1.id)["con_no"] == 350000 and ban_goc(b1.id)["da_thu"] == 150000)
phai_bao_loi("không trả quá số đã bán", lambda: tra_hang.them_phieu(PhieuTraHang("da_ban", [DongTraHang(sp.id, 8, 50000)], phieu_ban_id=b1.id)), "tối đa 7")
phai_bao_loi("hóa đơn có phiếu trả thì không mở lại", lambda: doi_trang_thai_phieu_ban(b1.id, "dat_hang"), t1["ma_phieu"])
phai_bao_loi("hóa đơn có phiếu trả thì không hủy", lambda: doi_trang_thai_phieu_ban(b1.id, "da_huy"), "phiếu trả hàng")
t2 = tra_hang.them_phieu(PhieuTraHang("da_ban", [DongTraHang(sp.id, 7, 40000)], phieu_ban_id=b1.id))
kiem_tra("trả nốt 7 giá sửa tay 40.000: tồn 100, nợ còn 70.000", ton() == 100 and ban_goc(b1.id)["con_no"] == 70000 and t2["tong_tien"] == 280000)
kiem_tra("mã phiếu thứ hai trong ngày", t2["ma_phieu"].endswith("-0002"))
phai_bao_loi("hết hàng để trả", lambda: tra_hang.them_phieu(PhieuTraHang("da_ban", [DongTraHang(sp.id, 1, 1)], phieu_ban_id=b1.id)), "tối đa 0")
# Hủy phiếu trả: tồn và công nợ trở lại
p, da_xoa = tra_hang.xoa_phieu(t2["id"])
kiem_tra("hủy phiếu trả: tồn 93, nợ 350.000", not da_xoa and ton() == 93 and ban_goc(b1.id)["con_no"] == 350000)
p, da_xoa = tra_hang.xoa_phieu(t2["id"])
kiem_tra("xóa lần hai là xóa hẳn", da_xoa and tra_hang.doc_phieu(mo_ket_noi(), t2["id"]) is None)
# Sửa phiếu trả
t1s = tra_hang.sua_phieu(t1["id"], PhieuTraHang("da_ban", [DongTraHang(sp.id, 2, 50000)]))
kiem_tra("sửa phiếu trả còn 2: tồn 92, tổng 100.000", ton() == 92 and t1s["tong_tien"] == 100000 and t1s["phieu_ban_id"] == b1.id)

# ---- Hoàn lại: khách đã trả đủ rồi mới trả hàng
b2 = PhieuBan(khach_hang_id=kh.id, cac_dong=[DongPhieuBan(sp.id, 4)]); luu_phieu_ban_moi(b2); doi_trang_thai_phieu_ban(b2.id, "hoan_thanh")
them_phieu_thu(PhieuThu("thu_tien_hang", 200000, phieu_ban_id=b2.id))
kiem_tra("phiếu bán 2 đã thu đủ", ban_goc(b2.id)["con_no"] == 0)
t3 = tra_hang.them_phieu(PhieuTraHang("da_ban", [DongTraHang(sp.id, 1, 50000)], phieu_ban_id=b2.id))
kiem_tra("trả khi đã thu đủ: báo phải hoàn lại 50.000", t3["hoan_lai"] == 50000)

# ---- Trả hàng đã bán không theo hóa đơn (đơn vị thùng = 12 chai)
ton_truoc = ton()
t4 = tra_hang.them_phieu(PhieuTraHang("da_ban", [DongTraHang(sp.id, 1, 550000, "thùng")], doi_tac_id=kh.id))
kiem_tra("không theo hóa đơn: 1 thùng = 12 chai, tồn +12, không đụng công nợ", ton() == ton_truoc + 12 and t4["phieu_ban_id"] is None and t4["hoan_lai"] == 0)
phai_bao_loi("đơn vị không có", lambda: tra_hang.them_phieu(PhieuTraHang("da_ban", [DongTraHang(sp.id, 1, 1, "bao")])), "không có đơn vị")
phai_bao_loi("không có dòng", lambda: tra_hang.them_phieu(PhieuTraHang("da_ban", [])), "ít nhất một dòng")
phai_bao_loi("sản phẩm lặp", lambda: tra_hang.them_phieu(PhieuTraHang("da_ban", [DongTraHang(sp.id, 1, 1), DongTraHang(sp.id, 2, 1)])), "lặp")
phai_bao_loi("số lượng phải > 0", lambda: tra_hang.them_phieu(PhieuTraHang("da_ban", [DongTraHang(sp.id, 0, 1)])), "lớn hơn 0")
phai_bao_loi("đơn giá không âm", lambda: tra_hang.them_phieu(PhieuTraHang("da_ban", [DongTraHang(sp.id, 1, -1)])), "không được âm")
b_dat = PhieuBan(cac_dong=[DongPhieuBan(sp.id, 1)]); luu_phieu_ban_moi(b_dat)
phai_bao_loi("phiếu bán chưa hoàn thành", lambda: tra_hang.them_phieu(PhieuTraHang("da_ban", [DongTraHang(sp.id, 1, 1)], phieu_ban_id=b_dat.id)), "chưa hoàn thành")
kn = mo_ket_noi()
ds = tra_hang.tim_san_pham(kn, "da_ban", "a01"); ds2 = tra_hang.tim_san_pham(kn, "da_nhap", ""); hdn = tra_hang.danh_sach_hoa_don(kn, "da_nhap"); kn.close()
kiem_tra("danh sách sản phẩm: giá bán lẻ 50.000, có đơn vị thùng", ds[0]["cac_don_vi"][0]["don_gia"] == 50000 and ds[0]["cac_don_vi"][1]["he_so_quy_doi"] == 12)
kiem_tra("trả đã nhập: giá mặc định là giá nhập gần nhất (10.000, thùng 120.000)", ds2[0]["cac_don_vi"][0]["don_gia"] == 10000 and ds2[0]["cac_don_vi"][1]["don_gia"] == 120000)
kiem_tra("danh sách hóa đơn nhập để chọn", [h["ma_phieu"] for h in hdn] == [n1.ma_phieu] and hdn[0]["tong"] == 1000000)

# ---- Trả hàng đã nhập
ton_truoc = ton()
phai_bao_loi("không trả quá số đã nhập", lambda: tra_hang.them_phieu(PhieuTraHang("da_nhap", [DongTraHang(sp.id, 101, 10000)], phieu_nhap_id=n1.id)), "tối đa 100")
phai_bao_loi("sai loại hóa đơn", lambda: tra_hang.them_phieu(PhieuTraHang("da_nhap", [DongTraHang(sp.id, 1, 1)], phieu_ban_id=b1.id)), "không đúng loại")
n_con = nhap_goc(n1.id)["con_no"]
r1 = tra_hang.them_phieu(PhieuTraHang("da_nhap", [DongTraHang(sp.id, 20, 10000)], phieu_nhap_id=n1.id))
kiem_tra("trả NCC 20: tồn giảm 20", ton() == ton_truoc - 20 and r1["loai"] == "da_nhap" and r1["tong_tien"] == 200000)
kiem_tra("trả NCC trừ vào công nợ phiếu nhập: 1.000.000 -> 800.000", n_con == 1000000 and nhap_goc(n1.id)["con_no"] == 800000)
kiem_tra("giá vốn vẫn 10.000 khi trả đúng giá nhập", abs(gia_von() - 10000) < 0.01)
phai_bao_loi("phiếu nhập có phiếu trả thì không mở lại", lambda: doi_trang_thai_phieu(n1.id, "dat_hang"), r1["ma_phieu"])
T = ton()
r2 = tra_hang.them_phieu(PhieuTraHang("da_nhap", [DongTraHang(sp.id, 10, 12000)]))
kiem_tra("trả NCC không theo hóa đơn giá 12.000: giá vốn di động tính lại trên tồn lúc trả", abs(gia_von() - (T * 10000 - 120000) / (T - 10)) < 0.01)
tra_hang.xoa_phieu(r2["id"])
kiem_tra("hủy phiếu trả: giá vốn về 10.000", abs(gia_von() - 10000) < 0.01)
them_phieu_chi(PhieuChi("tra_tien_hang", 800000, phieu_nhap_id=n1.id))
r3 = tra_hang.them_phieu(PhieuTraHang("da_nhap", [DongTraHang(sp.id, 5, 10000)], phieu_nhap_id=n1.id))
kiem_tra("đã trả đủ NCC rồi trả hàng 50.000: phải đòi lại 50.000", r3["hoan_lai"] == 50000)

# ---- Danh sách, tìm kiếm
kn = mo_ket_noi(); ds_ban = tra_hang.tim_kiem(kn, "da_ban"); ds_nhap = tra_hang.tim_kiem(kn, "da_nhap", "", "hoan_thanh"); kn.close()
kiem_tra("danh sách tách theo loại, mới nhất trước", len(ds_ban) >= 3 and all(p["loai"] == "da_ban" for p in ds_ban) and ds_ban[0]["id"] > ds_ban[-1]["id"] and len(ds_nhap) == 2)
print("\nTất cả kiểm thử trả hàng đều đạt.")

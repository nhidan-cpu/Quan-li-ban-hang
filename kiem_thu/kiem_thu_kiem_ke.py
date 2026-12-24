"""Kiểm thử kiểm kê kho và thẻ kho (lịch sử làm đổi tồn). Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_kiem_ke"""
import tempfile
import time
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.bang_gia import dat_gia_don_vi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, doi_trang_thai_phieu
from nghiep_vu.phieu_ban import PhieuBan, DongPhieuBan, luu_phieu_ban_moi, doi_trang_thai_phieu_ban
from nghiep_vu.ton_kho import ton_cua_san_pham
from nghiep_vu.gia_von import tinh_gia_von_kho
from nghiep_vu.tra_hang import PhieuTraHang, DongTraHang, them_phieu as them_tra_hang
from nghiep_vu import kiem_ke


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


def ton(sp_id=None):
    kn = mo_ket_noi()
    try:
        return ton_cua_san_pham(kn, sp_id or sp.id)
    finally:
        kn.close()


tao_bang()
kn = mo_ket_noi()
BAN_LE = kn.execute("SELECT id FROM bang_gia WHERE ma_mac_dinh = 'ban_le'").fetchone()["id"]
KHO = kn.execute("SELECT id FROM kho WHERE la_mac_dinh = 1").fetchone()["id"]
kn.close()
ncc = DoiTac("NCC A", la_nha_cung_cap=True); luu_doi_tac_moi(ncc)
sp = SanPham("Hàng A", "chai", ["A01"]); luu_san_pham_moi(sp)
sp2 = SanPham("Hàng B", "hộp", ["B01"]); luu_san_pham_moi(sp2)
dat_gia_don_vi(BAN_LE, sp.id, "", 50000)
n1 = PhieuNhap(ncc.id, [DongPhieuNhap(sp.id, 100, "chai", 1, 10000)]); luu_phieu_moi(n1); doi_trang_thai_phieu(n1.id, "hoan_thanh")
time.sleep(1.1)   # mỗi thao tác cách nhau ít nhất một giây để thẻ kho xếp đúng thứ tự
b1 = PhieuBan(cac_dong=[DongPhieuBan(sp.id, 10)]); luu_phieu_ban_moi(b1); doi_trang_thai_phieu_ban(b1.id, "hoan_thanh")
kiem_tra("tồn ban đầu 100 - 10 = 90", ton() == 90)

kn = mo_ket_noi(); ds = kiem_ke.san_pham_cua_kho(kn, KHO); kn.close()
kiem_tra("danh sách sản phẩm để kiểm kê kèm tồn sổ sách", {d["san_pham_id"]: d["ton_so_sach"] for d in ds}.get(sp.id) == 90)

# ---- Phiếu nháp không đổi tồn
k1 = kiem_ke.them_phieu(KHO, [{"san_pham_id": sp.id, "ton_thuc_te": 85}, {"san_pham_id": sp2.id, "ton_thuc_te": ""}], ghi_chu="Kiểm cuối ngày")
kiem_tra("mã phiếu KKddmmyy-0001", k1["ma_phieu"].startswith("KK") and len(k1["ma_phieu"]) == 13 and k1["ma_phieu"].endswith("-0001"))
kiem_tra("nháp: tồn chưa đổi, chênh lệch -5 x giá vốn 10.000 = -50.000", ton() == 90 and k1["trang_thai"] == "nhap"
         and k1["cac_dong"][0]["chenh_lech"] == -5 and k1["cac_dong"][0]["gia_tri_lech"] == -50000 and k1["so_dong_kiem"] == 1)
kiem_tra("dòng để trống thực tế thì không kiểm", k1["cac_dong"][1]["ton_thuc_te"] is None and k1["cac_dong"][1]["chenh_lech"] is None)
k1 = kiem_ke.sua_phieu(k1["id"], [{"san_pham_id": sp.id, "ton_thuc_te": 95}], ghi_chu="Đếm lại")
kiem_tra("sửa nháp: thực tế 95, chênh +5", k1["cac_dong"][0]["chenh_lech"] == 5 and k1["ghi_chu"] == "Đếm lại" and ton() == 90)

# ---- Cân bằng kho
phai_bao_loi("chưa nhập thực tế thì chưa cân bằng được", lambda: kiem_ke.them_phieu(KHO, [{"san_pham_id": sp.id, "ton_thuc_te": None}], can_bang=True), "chưa cân bằng")
time.sleep(1.1)
k1 = kiem_ke.sua_phieu(k1["id"], [{"san_pham_id": sp.id, "ton_thuc_te": 95}], can_bang=True)
kiem_tra("cân bằng kho: tồn = 95 đúng số thực tế", ton() == 95 and k1["trang_thai"] == "da_can_bang" and k1["cac_dong"][0]["ton_so_sach"] == 90)
phai_bao_loi("phiếu đã cân bằng không sửa nữa", lambda: kiem_ke.sua_phieu(k1["id"], [{"san_pham_id": sp.id, "ton_thuc_te": 1}]), "không sửa được")
time.sleep(1.1)
b2 = PhieuBan(cac_dong=[DongPhieuBan(sp.id, 5)]); luu_phieu_ban_moi(b2); doi_trang_thai_phieu_ban(b2.id, "hoan_thanh")
kn = mo_ket_noi(); k1d = kiem_ke.doc_phieu(kn, k1["id"]); kn.close()
kiem_tra("bán thêm 5 sau kiểm kê: tồn 90, phiếu đã cân bằng giữ nguyên số liệu lúc cân bằng", ton() == 90 and k1d["cac_dong"][0]["ton_so_sach"] == 90 and k1d["cac_dong"][0]["chenh_lech"] == 5)

# ---- Kiểm kê thiếu: kiểm kê thứ hai (thực tế 80 so với 90 -> -10)
time.sleep(1.1)
k2 = kiem_ke.them_phieu(KHO, [{"san_pham_id": sp.id, "ton_thuc_te": 80}, {"san_pham_id": sp2.id, "ton_thuc_te": 3}], can_bang=True)
kiem_tra("kiểm kê thứ hai: Hàng A -10 còn 80, Hàng B từ 0 lên 3", ton() == 80 and ton(sp2.id) == 3 and k2["ma_phieu"].endswith("-0002"))
kiem_tra("tổng hợp phiếu: 2 dòng lệch, tổng lệch -7", k2["so_dong_lech"] == 2 and k2["tong_lech"] == -7)

# ---- Thẻ kho: cộng đúng bằng tồn
tg = None
kn = mo_ket_noi(); tk = kiem_ke.the_kho(kn, sp.id); tkb = kiem_ke.the_kho(kn, sp2.id); kn.close()
kiem_tra("thẻ kho: nhập, bán, kiểm kê, bán, kiểm kê", [d["loai"] for d in tk["cac_dong"]] == ["nhap", "ban", "kiem_ke", "ban", "kiem_ke"])
kiem_tra("thẻ kho: tồn sau từng lần 100, 90, 95, 90, 80", [d["ton_sau"] for d in tk["cac_dong"]] == [100, 90, 95, 90, 80] and tk["ton_cuoi"] == ton())
kiem_tra("thẻ kho Hàng B chỉ có lần kiểm kê +3", [(d["loai"], d["so_luong"]) for d in tkb["cac_dong"]] == [("kiem_ke", 3)])
mai = "2999-01-01"
kn = mo_ket_noi(); tk2 = kiem_ke.the_kho(kn, sp.id, tu_ngay=mai); kn.close()
kiem_tra("lọc từ ngày xa: tồn đầu kỳ gộp hết, không có dòng", tk2["ton_dau"] == 80 and tk2["cac_dong"] == [])

# ---- Trả hàng cũng hiện trong thẻ kho
time.sleep(1.1)
them_tra_hang(PhieuTraHang("da_ban", [DongTraHang(sp.id, 2, 50000)], phieu_ban_id=b1.id))
kn = mo_ket_noi(); tk3 = kiem_ke.the_kho(kn, sp.id); kn.close()
kiem_tra("thẻ kho có dòng khách trả hàng, cuối cùng = tồn", tk3["cac_dong"][-1]["loai"] == "tra_ban" and tk3["ton_cuoi"] == ton() == 82)

# ---- Hủy phiếu kiểm kê: tồn tính lại
p, da_xoa = kiem_ke.xoa_phieu(k2["id"])
kiem_tra("hủy phiếu cân bằng: Hàng A về 90 + 2 trả = 92, Hàng B về 0", not da_xoa and ton() == 92 and ton(sp2.id) == 0)
p, da_xoa = kiem_ke.xoa_phieu(k2["id"])
kiem_tra("phiếu đã hủy xóa lần hai là xóa hẳn", da_xoa)
n = kiem_ke.them_phieu(KHO, [{"san_pham_id": sp.id, "ton_thuc_te": 1}])
p, da_xoa = kiem_ke.xoa_phieu(n["id"])
kiem_tra("phiếu nháp xóa hẳn ngay", da_xoa and ton() == 92)

# ---- Lỗi
phai_bao_loi("thực tế không được âm", lambda: kiem_ke.them_phieu(KHO, [{"san_pham_id": sp.id, "ton_thuc_te": -1}]), "không được âm")
phai_bao_loi("thực tế phải là số", lambda: kiem_ke.them_phieu(KHO, [{"san_pham_id": sp.id, "ton_thuc_te": "abc"}]), "phải là một số")
phai_bao_loi("không có dòng", lambda: kiem_ke.them_phieu(KHO, []), "chưa có sản phẩm")
phai_bao_loi("sản phẩm lặp", lambda: kiem_ke.them_phieu(KHO, [{"san_pham_id": sp.id, "ton_thuc_te": 1}, {"san_pham_id": sp.id, "ton_thuc_te": 2}]), "lặp")
phai_bao_loi("kho không có", lambda: kiem_ke.them_phieu(9999, [{"san_pham_id": sp.id, "ton_thuc_te": 1}]), "Không tìm thấy kho")
kn = mo_ket_noi(); ds = kiem_ke.tim_kiem(kn, "", "da_can_bang"); kn.close()
kiem_tra("danh sách lọc theo trạng thái", [p["ma_phieu"] for p in ds] == [k1["ma_phieu"]])
print("\nTất cả kiểm thử kiểm kê đều đạt.")

"""Kiểm thử kho (nhiều chi nhánh). Dùng file dữ liệu tạm nên không ảnh hưởng dữ liệu thật.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_kho"""
import tempfile
from pathlib import Path

# Trỏ cơ sở dữ liệu sang file tạm TRƯỚC khi dùng bất kỳ hàm nào khác
from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu.kho import (Kho, luu_kho_moi, luu_sua_kho, xoa_kho, tim_kiem_kho, doc_chi_tiet_kho,
                           them_san_pham_vao_kho, xoa_san_pham_khoi_kho, cac_san_pham_co_the_them)
from nghiep_vu.ton_kho import tinh_ton_kho
from nghiep_vu.gia_von import tinh_gia_von
from nghiep_vu.hang_hoa import SanPham, DonViChuyenDoi, luu_san_pham_moi
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi
from nghiep_vu.phieu_nhap import PhieuNhap, DongPhieuNhap, luu_phieu_moi, luu_sua_phieu, doc_phieu, doi_trang_thai_phieu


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


def chi_tiet(kho_id):
    ket_noi = mo_ket_noi()
    try:
        return doc_chi_tiet_kho(ket_noi, kho_id)
    finally:
        ket_noi.close()


def danh_sach(**bo_loc):
    ket_noi = mo_ket_noi()
    try:
        return tim_kiem_kho(ket_noi, **bo_loc)
    finally:
        ket_noi.close()


def phieu_hoan_thanh(ncc, kho_id, cac_dong, **kw):
    p = PhieuNhap(ncc.id, cac_dong, kho_id=kho_id, **kw)
    luu_phieu_moi(p)
    doi_trang_thai_phieu(p.id, "hoan_thanh")
    return p


tao_bang()
tao_bang()  # chạy lần hai: không được tạo thêm kho mặc định

# ---------------------------------------------------------------- Kho mặc định
ds = danh_sach()
kiem_tra("có sẵn đúng một kho mặc định, chạy tao_bang nhiều lần không tạo thêm",
         len(ds) == 1 and ds[0]["la_mac_dinh"] and ds[0]["ten_kho"] == "Kho chính" and ds[0]["ma_kho"] == "KHO0001")
mac_dinh = ds[0]["id"]

# ---------------------------------------------------------------- Thêm, sửa kho
k2 = Kho("Chi nhánh Quận 1", dia_chi=" 12 Lê Lợi ")
luu_kho_moi(k2)
kiem_tra("kho mới tự có mã KHOxxxx tiếp theo", k2.ma_kho == "KHO0002" and k2.id is not None)
kiem_tra("địa chỉ được cắt khoảng trắng", chi_tiet(k2.id)["dia_chi"] == "12 Lê Lợi")
kiem_tra("kho mới mặc định hoạt động, không phải kho mặc định",
         chi_tiet(k2.id)["trang_thai"] == "hoat_dong" and not chi_tiet(k2.id)["la_mac_dinh"])
k3 = Kho("Chi nhánh Quận 7", ma_kho="Q7")
luu_kho_moi(k3)
kiem_tra("tự đặt mã riêng được", chi_tiet(k3.id)["ma_kho"] == "Q7")
phai_bao_loi("thiếu tên kho bị chặn", lambda: luu_kho_moi(Kho("   ")), "Chưa nhập tên kho")
phai_bao_loi("trùng mã kho bị chặn", lambda: luu_kho_moi(Kho("Khác", ma_kho="Q7")), "đã được dùng cho kho")
phai_bao_loi("trạng thái lạ bị chặn", lambda: luu_kho_moi(Kho("Khác", trang_thai="abc")), "Trạng thái kho")
k3.ten_kho = "Chi nhánh Q7 (sửa)"
k3.dia_chi = "Phú Mỹ Hưng"
luu_sua_kho(k3)
kiem_tra("sửa tên và địa chỉ kho", chi_tiet(k3.id)["ten_kho"] == "Chi nhánh Q7 (sửa)" and chi_tiet(k3.id)["dia_chi"] == "Phú Mỹ Hưng")
phai_bao_loi("sửa trùng mã với kho khác bị chặn", lambda: luu_sua_kho(Kho("X", ma_kho="KHO0002", id=k3.id)), "đã được dùng")
luu_sua_kho(Kho("Chi nhánh Q7 (sửa)", ma_kho="Q7", dia_chi="Phú Mỹ Hưng", id=k3.id))
kiem_tra("giữ nguyên mã của chính mình khi sửa thì không báo trùng", True)
phai_bao_loi("sửa kho không tồn tại", lambda: luu_sua_kho(Kho("X", id=999)), "Không tìm thấy kho")
phai_bao_loi("kho mặc định không được ngừng hoạt động",
             lambda: luu_sua_kho(Kho("Kho chính", ma_kho="KHO0001", trang_thai="ngung_hoat_dong", id=mac_dinh)),
             "Kho mặc định không thể ngừng hoạt động")
luu_sua_kho(Kho("Kho chính (đổi tên)", ma_kho="KHO0001", id=mac_dinh))
kiem_tra("kho mặc định đổi tên được", chi_tiet(mac_dinh)["ten_kho"] == "Kho chính (đổi tên)")

# ---------------------------------------------------------------- Tìm kiếm
kiem_tra("tìm theo tên", [k["ma_kho"] for k in danh_sach(tu_khoa="quận 1")] == ["KHO0002"])
kiem_tra("tìm theo địa chỉ", [k["ma_kho"] for k in danh_sach(tu_khoa="phú mỹ")] == ["Q7"])
kiem_tra("tìm theo mã", [k["ten_kho"] for k in danh_sach(tu_khoa="q7")] == ["Chi nhánh Q7 (sửa)"])
luu_sua_kho(Kho("Chi nhánh Quận 1", ma_kho="KHO0002", dia_chi="12 Lê Lợi", trang_thai="ngung_hoat_dong", id=k2.id))
kiem_tra("chỉ hiện kho đang hoạt động", len(danh_sach()) == 3 and len(danh_sach(chi_hoat_dong=True)) == 2)
luu_sua_kho(Kho("Chi nhánh Quận 1", ma_kho="KHO0002", dia_chi="12 Lê Lợi", id=k2.id))

# ---------------------------------------------------------------- Tồn kho, giá trị tồn, giá vốn theo từng kho
ncc = DoiTac("NCC thử", la_nha_cung_cap=True)
luu_doi_tac_moi(ncc)
sp1 = SanPham("Sản phẩm 1", "chai", ["SP0001"], [DonViChuyenDoi("SP1-T", "thùng", 12)])
sp2 = SanPham("Sản phẩm 2", "túi", ["SP0002"])
luu_san_pham_moi(sp1)
luu_san_pham_moi(sp2)

# Ví dụ trong yêu cầu: lô 1 10 x 10.000, lô 2 20 x 11.000 -> tồn 30, giá trị 320.000, giá vốn 10.666,67
phieu_hoan_thanh(ncc, k2.id, [DongPhieuNhap(sp1.id, 10, "chai", 1, 10000)])
phieu_hoan_thanh(ncc, k2.id, [DongPhieuNhap(sp1.id, 20, "chai", 1, 11000)])
ct = chi_tiet(k2.id)
def sp_trong(chi_tiet_kho, san_pham_id):
    return next(s for s in chi_tiet_kho["cac_san_pham"] if s["san_pham_id"] == san_pham_id)


d = sp_trong(ct, sp1.id)
kiem_tra("kho do người dùng thêm: chỉ có sản phẩm đã nhập (phát sinh), chưa có sản phẩm khác",
         [s["san_pham_id"] for s in ct["cac_san_pham"]] == [sp1.id])
kiem_tra("kho mặc định luôn có đầy đủ sản phẩm của hàng hóa (đồng bộ)",
         sorted(s["san_pham_id"] for s in chi_tiet(mac_dinh)["cac_san_pham"]) == sorted([sp1.id, sp2.id]))
them_san_pham_vao_kho(k2.id, [sp2.id])
ct = chi_tiet(k2.id)
d2 = sp_trong(ct, sp2.id)
kiem_tra("sản phẩm đã thêm vào kho nhưng chưa nhập: tồn 0, giá trị tồn 0, giá vốn để trống",
         d2["so_luong_ton"] == 0 and d2["gia_tri_ton"] == 0 and d2["gia_von_binh_quan"] is None
         and d2["ma_san_pham"] == ["SP0002"] and d2["don_vi_tinh_chinh"] == "túi")
kiem_tra("thông tin sản phẩm: id, mã, tên, đơn vị tính chính",
         d["san_pham_id"] == sp1.id and d["ma_san_pham"] == ["SP0001"] and d["ten_san_pham"] == "Sản phẩm 1"
         and d["don_vi_tinh_chinh"] == "chai")
kiem_tra("số lượng tồn = 30", d["so_luong_ton"] == 30)
kiem_tra("giá trị tồn kho = 320.000", d["gia_tri_ton"] == 320000)
kiem_tra("giá vốn bình quân = 320.000 / 30 = 10.666,67", d["gia_von_binh_quan"] == 10666.67)
kiem_tra("tổng giá trị tồn của kho", ct["tong_gia_tri_ton"] == 320000)

# Sản phẩm thêm mới vào hàng hóa: kho mặc định tự có (tồn 0), kho người dùng thêm thì không tự có
sp_moi = SanPham("Sản phẩm mới", "gói", ["SP0003"])
luu_san_pham_moi(sp_moi)
kiem_tra("sản phẩm mới tự xuất hiện trong kho mặc định với tồn 0", sp_trong(chi_tiet(mac_dinh), sp_moi.id)["so_luong_ton"] == 0)
kiem_tra("nhưng không tự xuất hiện trong kho do người dùng thêm",
         all(s["san_pham_id"] != sp_moi.id for s in chi_tiet(k2.id)["cac_san_pham"]))

# ---------------------------------------------------------------- Thêm / xóa sản phẩm trong kho do người dùng thêm
kiem_tra("danh sách có thể thêm vào kho: sản phẩm chưa có trong kho",
         [x["san_pham_id"] for x in (lambda k: (cac_san_pham_co_the_them(k, k2.id), k.close())[0])(mo_ket_noi())] == [sp_moi.id])
them_san_pham_vao_kho(k2.id, [sp_moi.id, sp_moi.id])
kiem_tra("thêm sản phẩm vào kho (thêm trùng thì bỏ qua)",
         sorted(s["san_pham_id"] for s in chi_tiet(k2.id)["cac_san_pham"]) == sorted([sp1.id, sp2.id, sp_moi.id]))
them_san_pham_vao_kho(k2.id, [sp_moi.id])
kiem_tra("thêm lại sản phẩm đã có không báo lỗi và không nhân đôi", len(chi_tiet(k2.id)["cac_san_pham"]) == 3)
phai_bao_loi("thêm sản phẩm không tồn tại bị chặn", lambda: them_san_pham_vao_kho(k2.id, [sp_moi.id, 9999]), "Không tìm thấy sản phẩm")
phai_bao_loi("thêm mà không chọn sản phẩm nào bị chặn", lambda: them_san_pham_vao_kho(k2.id, []), "Chưa chọn sản phẩm nào")
phai_bao_loi("thêm vào kho không tồn tại", lambda: them_san_pham_vao_kho(999, [sp1.id]), "Không tìm thấy kho")
phai_bao_loi("kho mặc định không cần thêm sản phẩm", lambda: them_san_pham_vao_kho(mac_dinh, [sp1.id]),
             "Kho mặc định luôn có đầy đủ sản phẩm")

kiem_tra("sản phẩm chưa phát sinh được đánh dấu da_phat_sinh = False",
         sp_trong(chi_tiet(k2.id), sp_moi.id)["da_phat_sinh"] is False and sp_trong(chi_tiet(k2.id), sp1.id)["da_phat_sinh"] is True)
xoa_san_pham_khoi_kho(k2.id, sp_moi.id)
kiem_tra("xóa sản phẩm chưa phát sinh khỏi kho", all(s["san_pham_id"] != sp_moi.id for s in chi_tiet(k2.id)["cac_san_pham"]))
kiem_tra("xóa khỏi kho không xóa sản phẩm ở hàng hóa", sp_trong(chi_tiet(mac_dinh), sp_moi.id) is not None)
phai_bao_loi("xóa lần hai: sản phẩm không có trong kho", lambda: xoa_san_pham_khoi_kho(k2.id, sp_moi.id), "không có trong kho này")
phai_bao_loi("xóa sản phẩm đã phát sinh nhập khỏi kho bị chặn", lambda: xoa_san_pham_khoi_kho(k2.id, sp1.id),
             "Không thể xóa dữ liệu đã phát sinh.")
kiem_tra("sản phẩm đã phát sinh vẫn còn trong kho", sp_trong(chi_tiet(k2.id), sp1.id)["so_luong_ton"] == 30)
phai_bao_loi("kho mặc định không xóa được sản phẩm", lambda: xoa_san_pham_khoi_kho(mac_dinh, sp1.id),
             "Kho mặc định luôn có đầy đủ sản phẩm")
phai_bao_loi("xóa khỏi kho không tồn tại", lambda: xoa_san_pham_khoi_kho(999, sp1.id), "Không tìm thấy kho")

# Sản phẩm của kho cùng có số liệu từ phiếu: danh sách không giấu hàng đã phát sinh dù chưa được "thêm vào kho"
k_ps = Kho("Kho có phát sinh")
luu_kho_moi(k_ps)
phieu_hoan_thanh(ncc, k_ps.id, [DongPhieuNhap(sp2.id, 3, "túi", 1, 1000)])
kiem_tra("sản phẩm đã nhập vào kho tự có trong danh sách của kho dù chưa được thêm tay",
         [s["san_pham_id"] for s in chi_tiet(k_ps.id)["cac_san_pham"]] == [sp2.id])
kiem_tra("nên cũng không nằm trong danh sách có thể thêm",
         all(x["san_pham_id"] != sp2.id for x in (lambda k: (cac_san_pham_co_the_them(k, k_ps.id), k.close())[0])(mo_ket_noi())))

# Xóa kho dọn luôn danh sách sản phẩm đã chọn; xóa sản phẩm ở hàng hóa dọn khỏi mọi kho
from nghiep_vu.hang_hoa import xoa_san_pham
k_x = Kho("Kho tạm")
luu_kho_moi(k_x)
sp_tam = SanPham("SP tạm", "cái", ["SP9999"])
luu_san_pham_moi(sp_tam)
them_san_pham_vao_kho(k_x.id, [sp_tam.id])
xoa_san_pham(sp_tam.id)
kiem_tra("xóa sản phẩm ở hàng hóa thì cũng bỏ khỏi danh sách của kho", chi_tiet(k_x.id)["cac_san_pham"] == [])
them_san_pham_vao_kho(k_x.id, [sp_moi.id])
xoa_kho(k_x.id)
kiem_tra("xóa kho (chưa phát sinh) dọn luôn danh sách sản phẩm của kho", chi_tiet(k_x.id) is None)

# Kho khác độc lập: nhập sản phẩm 1 theo thùng (1 thùng = 12 chai), giá khác, có chiết khấu
phieu_hoan_thanh(ncc, k3.id, [DongPhieuNhap(sp1.id, 2, "thùng", 12, 120000)])
phieu_hoan_thanh(ncc, k3.id, [DongPhieuNhap(sp2.id, 5, "túi", 1, 2000)], loai_chiet_khau="phan_tram", gia_tri_chiet_khau=10)
ct3 = chi_tiet(k3.id)
theo_id = {s["san_pham_id"]: s for s in ct3["cac_san_pham"]}
kiem_tra("tồn tính theo đơn vị chính (2 thùng x 12 = 24 chai)", theo_id[sp1.id]["so_luong_ton"] == 24)
kiem_tra("giá trị tồn của kho 2 độc lập kho kia", theo_id[sp1.id]["gia_tri_ton"] == 240000 and theo_id[sp1.id]["gia_von_binh_quan"] == 10000)
kiem_tra("chiết khấu tổng được chia vào giá trị tồn (45% của 10.000 = 9.000)", theo_id[sp2.id]["gia_tri_ton"] == 9000 and theo_id[sp2.id]["gia_von_binh_quan"] == 1800)
kiem_tra("kho 2 không lẫn hàng của kho 1", sp_trong(chi_tiet(k2.id), sp1.id)["so_luong_ton"] == 30)

# Phiếu chưa hoàn thành và phiếu hủy không tính
p_dat = PhieuNhap(ncc.id, [DongPhieuNhap(sp2.id, 100, "túi", 1, 1)], kho_id=k2.id)
luu_phieu_moi(p_dat)
kiem_tra("phiếu đặt hàng chưa tính vào kho", sp_trong(chi_tiet(k2.id), sp2.id)["so_luong_ton"] == 0)
doi_trang_thai_phieu(p_dat.id, "hoan_thanh")
kiem_tra("hoàn thành rồi thì kho có tồn sản phẩm đó", sp_trong(chi_tiet(k2.id), sp2.id)["so_luong_ton"] == 100)
doi_trang_thai_phieu(p_dat.id, "dat_hang")
kiem_tra("mở lại phiếu thì tồn kho trừ lại", sp_trong(chi_tiet(k2.id), sp2.id)["so_luong_ton"] == 0)

# Tái sử dụng ton_kho.py / gia_von.py: có hoặc không truyền kho_id
ket_noi = mo_ket_noi()
tong = tinh_ton_kho(ket_noi)
rieng = tinh_ton_kho(ket_noi, k2.id)
gv_tong = tinh_gia_von(ket_noi)
gv_k2 = tinh_gia_von(ket_noi, k2.id)
ket_noi.close()
kiem_tra("tồn của mọi kho cộng lại (30 + 24 chai SP1; 5 + 3 túi SP2)", tong[sp1.id] == 54 and tong[sp2.id] == 8)
kiem_tra("tồn của một kho", rieng == {sp1.id: 30})
kiem_tra("giá vốn toàn bộ các kho vẫn như cũ (bình quân chung)", round(gv_tong[sp1.id], 2) == round((320000 + 240000) / 54, 2))
kiem_tra("giá vốn riêng của kho", round(gv_k2[sp1.id], 2) == 10666.67)

# ---------------------------------------------------------------- Phiếu nhập và kho
p_mac_dinh = PhieuNhap(ncc.id, [DongPhieuNhap(sp1.id, 1, "chai", 1, 1)])
luu_phieu_moi(p_mac_dinh)
kiem_tra("phiếu không ghi kho thì vào kho mặc định", p_mac_dinh.kho_id == mac_dinh)
ket_noi = mo_ket_noi()
kiem_tra("đọc lại phiếu có kho", doc_phieu(ket_noi, p_mac_dinh.id).kho_id == mac_dinh
         and doc_phieu(ket_noi, p_mac_dinh.id).thanh_dict()["kho_id"] == mac_dinh)
ket_noi.close()
phai_bao_loi("kho không tồn tại bị chặn khi lập phiếu",
             lambda: luu_phieu_moi(PhieuNhap(ncc.id, [DongPhieuNhap(sp1.id, 1, "chai", 1, 1)], kho_id=999)), "Không tìm thấy kho")
luu_sua_kho(Kho("Chi nhánh Q7 (sửa)", ma_kho="Q7", dia_chi="Phú Mỹ Hưng", trang_thai="ngung_hoat_dong", id=k3.id))
phai_bao_loi("kho ngừng hoạt động không nhận phiếu mới",
             lambda: luu_phieu_moi(PhieuNhap(ncc.id, [DongPhieuNhap(sp1.id, 1, "chai", 1, 1)], kho_id=k3.id)), "đã ngừng hoạt động")
luu_sua_kho(Kho("Chi nhánh Q7 (sửa)", ma_kho="Q7", dia_chi="Phú Mỹ Hưng", id=k3.id))

# Sửa phiếu: không gửi kho thì giữ kho cũ; gửi kho khác thì đổi
p_sua = PhieuNhap(ncc.id, [DongPhieuNhap(sp1.id, 2, "chai", 1, 5)], id=p_mac_dinh.id)
luu_sua_phieu(p_sua)
kiem_tra("sửa phiếu không gửi kho thì giữ kho cũ", p_sua.kho_id == mac_dinh)
p_sua = PhieuNhap(ncc.id, [DongPhieuNhap(sp1.id, 2, "chai", 1, 5)], kho_id=k2.id, id=p_mac_dinh.id)
luu_sua_phieu(p_sua)
ket_noi = mo_ket_noi()
kiem_tra("sửa phiếu đổi được kho", doc_phieu(ket_noi, p_mac_dinh.id).kho_id == k2.id)
ket_noi.close()

# ---------------------------------------------------------------- Xóa kho
k_trong = Kho("Kho chưa dùng")
luu_kho_moi(k_trong)
phai_bao_loi("xóa kho không tồn tại", lambda: xoa_kho(999), "Không tìm thấy kho cần xóa")
phai_bao_loi("kho mặc định không xóa được", lambda: xoa_kho(mac_dinh), "Không thể xóa kho mặc định")
phai_bao_loi("kho đã có phiếu nhập không xóa được", lambda: xoa_kho(k2.id), "Không thể xóa dữ liệu đã phát sinh.")
k_huy = Kho("Kho chỉ có phiếu hủy")
luu_kho_moi(k_huy)
p_huy = PhieuNhap(ncc.id, [DongPhieuNhap(sp1.id, 1, "chai", 1, 1)], kho_id=k_huy.id)
luu_phieu_moi(p_huy)
doi_trang_thai_phieu(p_huy.id, "da_huy")
phai_bao_loi("kho chỉ có phiếu đã hủy vẫn không xóa được", lambda: xoa_kho(k_huy.id), "Không thể xóa dữ liệu đã phát sinh.")
xoa_kho(k_trong.id)
kiem_tra("kho chưa phát sinh xóa được (xóa cứng)", chi_tiet(k_trong.id) is None)
phai_bao_loi("xóa lần hai báo không tìm thấy", lambda: xoa_kho(k_trong.id), "Không tìm thấy kho cần xóa")

# ---------------------------------------------------------------- Dữ liệu cũ: phiếu nhập chưa có kho
import sqlite3
duong_dan = Path(tempfile.mkdtemp()) / "cu.db"
co_so_du_lieu.DUONG_DAN_CSDL = duong_dan
ket = sqlite3.connect(duong_dan)
ket.executescript("""
CREATE TABLE doi_tac (id INTEGER PRIMARY KEY, ma_doi_tac TEXT, ten_doi_tac TEXT);
CREATE TABLE phieu_nhap (id INTEGER PRIMARY KEY AUTOINCREMENT, ma_phieu TEXT NOT NULL UNIQUE, ngay_gio TEXT NOT NULL,
  trang_thai TEXT NOT NULL DEFAULT 'dat_hang', nha_cung_cap_id INTEGER NOT NULL,
  loai_chiet_khau TEXT NOT NULL DEFAULT 'phan_tram', gia_tri_chiet_khau REAL NOT NULL DEFAULT 0, ngay_gio_hoan_thanh TEXT);
INSERT INTO phieu_nhap (ma_phieu, ngay_gio, nha_cung_cap_id) VALUES ('NK-CU-1', '2026-01-01 08:00:00', 1);
""")
ket.commit()
ket.close()
tao_bang()
ket_noi = mo_ket_noi()
kho_cua_phieu_cu = ket_noi.execute("SELECT kho_id FROM phieu_nhap").fetchone()["kho_id"]
kho_mac_dinh_cu = ket_noi.execute("SELECT id FROM kho WHERE la_mac_dinh = 1").fetchone()["id"]
ket_noi.close()
kiem_tra("database cũ: phiếu cũ được gán kho mặc định", kho_cua_phieu_cu == kho_mac_dinh_cu)

print("\nTất cả kiểm thử kho đều đạt.")

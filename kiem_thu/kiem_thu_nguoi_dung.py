"""Kiểm thử người dùng, đăng nhập, phân quyền theo vai trò và cài đặt hệ thống. Dùng file dữ liệu tạm.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_nguoi_dung"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu import nguoi_dung, phan_quyen, cai_dat
from nghiep_vu.doi_tac import DoiTac, luu_doi_tac_moi


def kiem_tra(mo_ta, dieu_kien):
    print(("ĐẠT   " if dieu_kien else "LỖI   ") + mo_ta)
    assert dieu_kien, mo_ta


def phai_bao_loi(mo_ta, ham, noi_dung_loi):
    try:
        ham()
    except ValueError as loi:
        kiem_tra(mo_ta, noi_dung_loi in str(loi))
        return
    kiem_tra(mo_ta, False)


tao_bang()
kiem_tra("Chưa có người dùng nào", not nguoi_dung.co_nguoi_dung_nao())

# --- Tạo tài khoản ---
phai_bao_loi("Mật khẩu quá ngắn bị từ chối", lambda: nguoi_dung.them("chu", "Chủ", "123", "admin"), "ít nhất 6")
phai_bao_loi("Tên đăng nhập có dấu bị từ chối", lambda: nguoi_dung.them("Chủ", "Chủ", "matkhau1", "admin"), "Tên đăng nhập")
phai_bao_loi("Vai trò lạ bị từ chối", lambda: nguoi_dung.them("chu", "Chủ", "matkhau1", "quan_tri"), "Vai trò")
id_admin = nguoi_dung.them("Chu", "Chủ cửa hàng", "matkhau1", "admin")
kiem_tra("Tên đăng nhập tự đổi về chữ thường", nguoi_dung.danh_sach()[0]["ten_dang_nhap"] == "chu")
phai_bao_loi("Tên đăng nhập trùng bị từ chối", lambda: nguoi_dung.them("chu", "Khác", "matkhau1", "ke_toan"), "đã có")
id_kt = nguoi_dung.them("ketoan", "Kế toán A", "matkhau2", "ke_toan")
id_bh = nguoi_dung.them("banhang", "Bán hàng B", "matkhau3", "ban_hang")
id_tk = nguoi_dung.them("thukho", "Thủ kho C", "matkhau4", "thu_kho")
kiem_tra("Đã có người dùng", nguoi_dung.co_nguoi_dung_nao())

ket_noi = mo_ket_noi()
mk = ket_noi.execute("SELECT mat_khau_bam FROM nguoi_dung WHERE id = ?", (id_admin,)).fetchone()[0]
ket_noi.close()
kiem_tra("Mật khẩu lưu dạng băm, không lưu chữ thật", "matkhau1" not in mk and mk.startswith("pbkdf2$"))

# --- Nhân viên liên kết ---
nv_id = luu_doi_tac_moi(DoiTac(ten_doi_tac="Nhân viên X", la_noi_bo=True, tab="nhan_vien"))
nguoi_dung.sua(id_bh, "Bán hàng B", "ban_hang", nv_id, True)
kiem_tra("Liên kết được với nhân viên", [n for n in nguoi_dung.danh_sach() if n["id"] == id_bh][0]["ten_nhan_vien"] == "Nhân viên X")
phai_bao_loi("Liên kết nhân viên không tồn tại bị từ chối", lambda: nguoi_dung.sua(id_bh, "Bán hàng B", "ban_hang", 9999, True), "không tồn tại")

# --- Đăng nhập, phiên ---
phai_bao_loi("Sai mật khẩu", lambda: nguoi_dung.dang_nhap("chu", "sai"), "chưa đúng")
phai_bao_loi("Tài khoản không tồn tại báo cùng một câu", lambda: nguoi_dung.dang_nhap("khong_co", "matkhau1"), "chưa đúng")
ma, nguoi = nguoi_dung.dang_nhap("CHU", "matkhau1")
kiem_tra("Đăng nhập đúng (không phân biệt hoa thường tên đăng nhập)", nguoi["vai_tro"] == "admin")
kiem_tra("Mã phiên tìm lại được người dùng", nguoi_dung.tim_theo_phien(ma)["ten_dang_nhap"] == "chu")
kiem_tra("Mã phiên lạ hoặc trống: không phải người dùng nào", nguoi_dung.tim_theo_phien("abc") is None and nguoi_dung.tim_theo_phien("") is None)
ket_noi = mo_ket_noi()
luu = ket_noi.execute("SELECT ma_bam FROM phien_dang_nhap").fetchall()
ket_noi.close()
kiem_tra("Cơ sở dữ liệu không lưu mã phiên thật", all(d["ma_bam"] != ma for d in luu))
nguoi_dung.dang_xuat(ma)
kiem_tra("Đăng xuất xong mã phiên hết hiệu lực", nguoi_dung.tim_theo_phien(ma) is None)

# Khóa tạm khi sai nhiều lần
for _ in range(nguoi_dung.SO_LAN_SAI_TOI_DA):
    try:
        nguoi_dung.dang_nhap("ketoan", "sai")
    except ValueError:
        pass
phai_bao_loi("Sai quá nhiều lần thì bị khóa tạm (kể cả khi nhập đúng)", lambda: nguoi_dung.dang_nhap("ketoan", "matkhau2"), "quá nhiều lần")

# --- Khóa tài khoản, đổi mật khẩu ---
ma_bh, _ = nguoi_dung.dang_nhap("banhang", "matkhau3")
nguoi_dung.sua(id_bh, "Bán hàng B", "ban_hang", None, False)
kiem_tra("Khóa tài khoản thì phiên đang dùng bị hủy", nguoi_dung.tim_theo_phien(ma_bh) is None)
phai_bao_loi("Tài khoản bị khóa không đăng nhập được", lambda: nguoi_dung.dang_nhap("banhang", "matkhau3"), "chưa đúng")
nguoi_dung.sua(id_bh, "Bán hàng B", "ban_hang", None, True, "matkhau9")
ma_bh, _ = nguoi_dung.dang_nhap("banhang", "matkhau9")
kiem_tra("Admin đặt lại mật khẩu xong đăng nhập được bằng mật khẩu mới", nguoi_dung.tim_theo_phien(ma_bh) is not None)
ma_bh2, _ = nguoi_dung.dang_nhap("banhang", "matkhau9")
phai_bao_loi("Đổi mật khẩu: mật khẩu cũ sai", lambda: nguoi_dung.doi_mat_khau_cua_toi(id_bh, "sai", "matkhau7"), "hiện tại")
nguoi_dung.doi_mat_khau_cua_toi(id_bh, "matkhau9", "matkhau7", giu_phien=nguoi_dung.ma_bam_cua(ma_bh))
kiem_tra("Đổi mật khẩu: giữ phiên đang dùng", nguoi_dung.tim_theo_phien(ma_bh) is not None)
kiem_tra("Đổi mật khẩu: các nơi khác bị đăng xuất", nguoi_dung.tim_theo_phien(ma_bh2) is None)

# --- Luôn còn một Admin ---
phai_bao_loi("Không khóa được Admin cuối cùng", lambda: nguoi_dung.sua(id_admin, "Chủ", "admin", None, False), "ít nhất một Admin")
phai_bao_loi("Không hạ quyền được Admin cuối cùng", lambda: nguoi_dung.sua(id_admin, "Chủ", "ke_toan", None, True), "ít nhất một Admin")
nguoi_dung.sua(id_kt, "Kế toán A", "admin", None, True)
nguoi_dung.sua(id_admin, "Chủ", "ke_toan", None, True)
kiem_tra("Có Admin khác thì hạ quyền được", True)
nguoi_dung.sua(id_admin, "Chủ", "admin", None, True)
nguoi_dung.sua(id_kt, "Kế toán A", "ke_toan", None, True)

# --- Đặt lại mật khẩu bằng lệnh (khi quên) ---
nguoi_dung.dat_lai_mat_khau_theo_ten("chu", "matkhaumoi")
nguoi_dung.dang_nhap("chu", "matkhaumoi")
kiem_tra("Đặt lại mật khẩu bằng lệnh: đăng nhập được, kể cả khi đang bị khóa tạm", True)
phai_bao_loi("Đặt lại cho tài khoản không có", lambda: nguoi_dung.dat_lai_mat_khau_theo_ten("khong_co", "matkhau1"), "Không có tài khoản")

# --- Phân quyền theo vai trò ---
def duoc(vai, pt, dd): return phan_quyen.kiem_tra(vai, pt, dd)[0]

kiem_tra("Admin: vào được Cài đặt và xóa phiếu", duoc("admin", "GET", "/trang/cai-dat") and duoc("admin", "DELETE", "/phieu-ban/1"))
for vai in ("ke_toan", "ban_hang", "thu_kho"):
    kiem_tra(f"{vai}: không vào được Cài đặt, người dùng, sao lưu",
             not duoc(vai, "GET", "/trang/cai-dat") and not duoc(vai, "GET", "/nguoi-dung") and not duoc(vai, "POST", "/sao-luu/khoi-phuc") and not duoc(vai, "PUT", "/cai-dat"))
    kiem_tra(f"{vai}: không xóa được phiếu (chỉ Admin)", not duoc(vai, "DELETE", "/phieu-ban/1") and not duoc(vai, "DELETE", "/phieu-nhap/1"))
    kiem_tra(f"{vai}: xem được thông tin và đổi mật khẩu của chính mình", duoc(vai, "GET", "/nguoi-dung/toi") and duoc(vai, "PUT", "/nguoi-dung/toi/mat-khau"))
kiem_tra("Kế toán: thu chi, công nợ, báo cáo lợi nhuận", duoc("ke_toan", "POST", "/phieu-chi") and duoc("ke_toan", "GET", "/cong-no/thu") and duoc("ke_toan", "GET", "/bao-cao/loi-nhuan"))
kiem_tra("Kế toán: chỉ xem hàng hóa và kho", duoc("ke_toan", "GET", "/hang-hoa") and not duoc("ke_toan", "POST", "/hang-hoa") and not duoc("ke_toan", "POST", "/kiem-ke"))
kiem_tra("Nhân viên bán hàng: lập phiếu bán, phiếu thu, trả hàng", duoc("ban_hang", "POST", "/phieu-ban") and duoc("ban_hang", "POST", "/phieu-thu") and duoc("ban_hang", "POST", "/tra-hang"))
kiem_tra("Nhân viên bán hàng: không vào phiếu nhập, phiếu chi, công nợ, báo cáo",
         not duoc("ban_hang", "GET", "/phieu-nhap") and not duoc("ban_hang", "GET", "/phieu-chi") and not duoc("ban_hang", "GET", "/cong-no/thu")
         and not duoc("ban_hang", "GET", "/bao-cao/loi-nhuan"))
kiem_tra("Nhân viên bán hàng: chỉ xem hàng hóa, bảng giá, kho", duoc("ban_hang", "GET", "/hang-hoa") and duoc("ban_hang", "GET", "/bang-gia")
         and not duoc("ban_hang", "PUT", "/hang-hoa/1") and not duoc("ban_hang", "POST", "/kho"))
kiem_tra("Thủ kho: nhập hàng, kiểm kê, sửa hàng hóa", duoc("thu_kho", "POST", "/phieu-nhap") and duoc("thu_kho", "POST", "/kiem-ke") and duoc("thu_kho", "PUT", "/hang-hoa/1"))
kiem_tra("Thủ kho: không vào phiếu bán, thu chi, công nợ", not duoc("thu_kho", "GET", "/phieu-ban") and not duoc("thu_kho", "GET", "/phieu-thu")
         and not duoc("thu_kho", "GET", "/cong-no/chi") and not duoc("thu_kho", "GET", "/trang/thu-chi"))
kiem_tra("Thủ kho: chỉ xem đối tác; chỉ báo cáo tồn kho", duoc("thu_kho", "GET", "/doi-tac") and not duoc("thu_kho", "POST", "/doi-tac")
         and duoc("thu_kho", "GET", "/bao-cao/ton-kho") and not duoc("thu_kho", "GET", "/bao-cao/loi-nhuan"))
kiem_tra("Trả hàng: nhân viên bán hàng chỉ vào 'đã bán', thủ kho chỉ vào 'đã nhập'",
         phan_quyen.kiem_tra("ban_hang", "GET", "/trang/tra-hang", {"loai": "da_ban"})[0] and not phan_quyen.kiem_tra("ban_hang", "GET", "/trang/tra-hang", {"loai": "da_nhap"})[0]
         and phan_quyen.kiem_tra("thu_kho", "GET", "/tra-hang", {"loai": "da_nhap"})[0] and not phan_quyen.kiem_tra("thu_kho", "GET", "/trang/tra-hang", {})[0]
         and not phan_quyen.kiem_tra("thu_kho", "GET", "/tra-hang/hoa-don/da_ban/3")[0] and phan_quyen.kiem_tra("ke_toan", "GET", "/tra-hang/hoa-don/da_nhap/3")[0])
kiem_tra("Trang báo cáo kiểm theo loại: thủ kho chỉ vào báo cáo tồn kho",
         phan_quyen.kiem_tra("thu_kho", "GET", "/trang/bao-cao", {"loai": "ton-kho"})[0] and not phan_quyen.kiem_tra("thu_kho", "GET", "/trang/bao-cao", {"loai": "loi-nhuan"})[0]
         and not phan_quyen.kiem_tra("thu_kho", "GET", "/trang/bao-cao", {})[0] and phan_quyen.kiem_tra("ke_toan", "GET", "/trang/bao-cao", {})[0])
kiem_tra("Đường dẫn gần giống không bị nhầm (/khoa không phải /kho)", phan_quyen.nhom_cua("/khoa") is None and phan_quyen.nhom_cua("/kho/3/san-pham") == "kho")
kiem_tra("Vai trò lạ không có quyền gì", not duoc("lạ", "GET", "/hang-hoa"))
trang = phan_quyen.cac_trang_duoc_phep("ban_hang")
kiem_tra("Danh sách trang của nhân viên bán hàng", "/trang/phieu-ban" in trang and "/trang/phieu-nhap" not in trang and "/trang/cai-dat" not in trang and "/" in trang)

# --- Cài đặt hệ thống ---
c = cai_dat.doc_tat_ca()
kiem_tra("Mặc định: hai nút bật/tắt của nhân viên bán hàng đều tắt", c["nvbh_sua_gia"] is False and c["nvbh_chiet_khau"] is False and c["ten_cua_hang"] == "")
cai_dat.luu({"ten_cua_hang": "  Cửa hàng ABC ", "nvbh_sua_gia": True, "khong_co_muc_nay": "x"})
c = cai_dat.doc_tat_ca()
kiem_tra("Lưu và đọc lại (cắt khoảng trắng, bỏ mục lạ)", c["ten_cua_hang"] == "Cửa hàng ABC" and c["nvbh_sua_gia"] is True and c["nvbh_chiet_khau"] is False and "khong_co_muc_nay" not in c)
cai_dat.luu({"nvbh_sua_gia": False})
kiem_tra("Tắt lại được; không làm mất mục khác", cai_dat.doc_tat_ca()["nvbh_sua_gia"] is False and cai_dat.doc_tat_ca()["ten_cua_hang"] == "Cửa hàng ABC")
phai_bao_loi("Nội dung quá dài bị từ chối", lambda: cai_dat.luu({"dia_chi": "x" * 301}), "quá dài")

print("\nTất cả kiểm thử người dùng và phân quyền đều đạt.")

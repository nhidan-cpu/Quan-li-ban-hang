"""Kiểm thử sao lưu và khôi phục dữ liệu. Dùng file dữ liệu và thư mục tạm.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_sao_luu"""
import sqlite3
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

from nghiep_vu import co_so_du_lieu
goc = Path(tempfile.mkdtemp())
(goc / "du_lieu").mkdir()
co_so_du_lieu.DUONG_DAN_CSDL = goc / "du_lieu" / "ban_hang.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu import sao_luu
from nghiep_vu.hang_hoa import SanPham, luu_san_pham_moi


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


def so_san_pham():
    ket_noi = mo_ket_noi()
    n = ket_noi.execute("SELECT COUNT(*) FROM san_pham").fetchone()[0]
    ket_noi.close()
    return n


tao_bang()
luu_san_pham_moi(SanPham(ten_san_pham="Nước suối", don_vi_tinh_chinh="chai"))

# --- Thư mục mặc định và cài đặt ---
kiem_tra("Mặc định: thư mục sao_luu cạnh thư mục du_lieu (không phải Windows có ổ D)",
         sao_luu.doc_thu_muc() == goc / "sao_luu")
thu_muc = goc / "kho_luu" / "con"
sao_luu.dat_thu_muc(str(thu_muc))
kiem_tra("Đổi thư mục sao lưu: tự tạo thư mục và nhớ lại", sao_luu.doc_thu_muc() == thu_muc and thu_muc.is_dir())
phai_bao_loi("Đường dẫn tương đối bị từ chối", lambda: sao_luu.dat_thu_muc("sao_luu_moi"), "đường dẫn đầy đủ")
phai_bao_loi("Để trống bị từ chối", lambda: sao_luu.dat_thu_muc("  "), "Chưa nhập")
kiem_tra("Cài đặt lỗi không làm mất thư mục đang dùng", sao_luu.doc_thu_muc() == thu_muc)

# --- Tự động sao lưu ---
d1 = date(2026, 12, 24)
tao = sao_luu.tu_dong_sao_luu(d1)
kiem_tra("Lần đầu trong ngày: tạo bản ngày và bản tháng", tao == ["ban_hang_2026-12-24.db", "ban_hang_2026-12.db"])
kiem_tra("Gọi lại trong cùng ngày thì không tạo thêm", sao_luu.tu_dong_sao_luu(d1) == [])

luu_san_pham_moi(SanPham(ten_san_pham="Bánh quy", don_vi_tinh_chinh="gói"))
sao_luu.tu_dong_sao_luu(d1 + timedelta(days=1))    # 25/12
ket_noi = sqlite3.connect(thu_muc / "thang" / "ban_hang_2026-12.db")
kiem_tra("Bản tháng được ghi đè mỗi ngày (chứa dữ liệu mới nhất của tháng)",
         ket_noi.execute("SELECT COUNT(*) FROM san_pham").fetchone()[0] == 2)
ket_noi.close()
ket_noi = sqlite3.connect(thu_muc / "ngay" / "ban_hang_2026-12-24.db")
kiem_tra("Bản ngày cũ giữ nguyên dữ liệu của ngày đó", ket_noi.execute("SELECT COUNT(*) FROM san_pham").fetchone()[0] == 1)
ket_noi.close()

# Giữ tối đa 14 bản ngày, 24 bản tháng
ngay = d1
for i in range(40):
    ngay = ngay + timedelta(days=30)
    sao_luu.tu_dong_sao_luu(ngay)
so_ngay = len(list((thu_muc / "ngay").glob("*.db")))
so_thang = len(list((thu_muc / "thang").glob("*.db")))
kiem_tra(f"Chỉ giữ 14 bản ngày (đang có {so_ngay})", so_ngay == 14)
kiem_tra(f"Chỉ giữ 24 bản tháng (đang có {so_thang})", so_thang == 24)
kiem_tra("Bản mới nhất vẫn còn", (thu_muc / "ngay" / f"ban_hang_{ngay:%Y-%m-%d}.db").exists())

# --- Sao lưu thủ công không bị dọn ---
ten_tay = sao_luu.sao_luu_ngay(datetime(2026, 1, 5, 9, 30, 0))
kiem_tra("Sao lưu thủ công có ngày giờ trong tên", ten_tay == "ban_hang_2026-01-05_09-30-00.db")
sao_luu.tu_dong_sao_luu(ngay + timedelta(days=1))
kiem_tra("Bản thủ công không bị dọn", (thu_muc / "thu_cong" / ten_tay).exists())

# --- Danh sách / trạng thái ---
tt = sao_luu.trang_thai()
kiem_tra("Trạng thái có đủ 4 nhóm", [n["nhom"] for n in tt["cac_nhom"]] == ["thang", "ngay", "thu_cong", "truoc_khoi_phuc"])
kiem_tra("Danh sách xếp mới nhất lên đầu", tt["cac_nhom"][1]["cac_ban"][0]["ten"] == f"ban_hang_{ngay + timedelta(days=1):%Y-%m-%d}.db")
kiem_tra("Có thời gian sao lưu gần nhất", tt["lan_cuoi"] != "")

# --- Tải về: chặn tên file nguy hiểm ---
phai_bao_loi("Chặn tên có ../", lambda: sao_luu.duong_dan_file("ngay", "../../du_lieu/ban_hang.db"), "không hợp lệ")
phai_bao_loi("Chặn nhóm lạ", lambda: sao_luu.duong_dan_file("khac", "ban_hang_1.db"), "Nhóm")
phai_bao_loi("File không tồn tại", lambda: sao_luu.duong_dan_file("ngay", "ban_hang_1999-01-01.db"), "Không tìm thấy")
kiem_tra("Tên hợp lệ trả đúng file", sao_luu.duong_dan_file("thu_cong", ten_tay) == thu_muc / "thu_cong" / ten_tay)

# --- Khôi phục ---
luu_san_pham_moi(SanPham(ten_san_pham="Sữa", don_vi_tinh_chinh="hộp"))
kiem_tra("Trước khôi phục có 3 sản phẩm", so_san_pham() == 3)
ten_an_toan = sao_luu.khoi_phuc("thu_cong", ten_tay, datetime(2026, 12, 24, 15, 0, 0))
kiem_tra("Khôi phục về bản thủ công: còn 2 sản phẩm", so_san_pham() == 2)
kiem_tra("Đã tự sao lưu dữ liệu hiện tại trước khi khôi phục", (thu_muc / "truoc_khoi_phuc" / ten_an_toan).exists())
ket_noi = sqlite3.connect(thu_muc / "truoc_khoi_phuc" / ten_an_toan)
kiem_tra("Bản an toàn chứa dữ liệu trước khôi phục (3 sản phẩm)", ket_noi.execute("SELECT COUNT(*) FROM san_pham").fetchone()[0] == 3)
ket_noi.close()
sao_luu.khoi_phuc("truoc_khoi_phuc", ten_an_toan, datetime(2026, 12, 24, 15, 0, 5))
kiem_tra("Khôi phục ngược lại bản an toàn: 3 sản phẩm", so_san_pham() == 3)

# File hỏng
(thu_muc / "thu_cong" / "ban_hang_hong.db").write_bytes(b"day khong phai sqlite" * 50)
phai_bao_loi("File hỏng không được khôi phục", lambda: sao_luu.khoi_phuc("thu_cong", "ban_hang_hong.db"), "bị hỏng")
kiem_tra("Dữ liệu vẫn nguyên sau khi từ chối file hỏng", so_san_pham() == 3)

print("\nTất cả kiểm thử sao lưu đều đạt.")

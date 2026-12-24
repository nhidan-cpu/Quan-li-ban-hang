"""Đặt lại mật khẩu một tài khoản khi quên (kể cả Admin). Chạy trên máy cài phần mềm, trong thư mục dự án:
    python dat_lai_mat_khau.py ten_dang_nhap
Lệnh này cũng mở khóa tài khoản và đăng xuất mọi nơi."""
import getpass
import sys

from nghiep_vu.co_so_du_lieu import tao_bang
from nghiep_vu import nguoi_dung

if len(sys.argv) != 2:
    sys.exit("Cách dùng: python dat_lai_mat_khau.py ten_dang_nhap")
tao_bang()
mat_khau = getpass.getpass("Mật khẩu mới: ")
if mat_khau != getpass.getpass("Nhập lại mật khẩu mới: "):
    sys.exit("Hai lần nhập không giống nhau.")
try:
    nguoi_dung.dat_lai_mat_khau_theo_ten(sys.argv[1], mat_khau)
except ValueError as loi:
    sys.exit(str(loi))
print("Đã đặt lại mật khẩu. Đăng nhập bằng mật khẩu mới.")

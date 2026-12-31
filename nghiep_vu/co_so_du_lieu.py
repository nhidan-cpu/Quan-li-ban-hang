# sqlite3: thư viện có sẵn của Python để làm việc với cơ sở dữ liệu SQLite
import sqlite3

# Path: ghép đường dẫn file, chạy đúng trên cả Windows và Mac
from pathlib import Path

# Vị trí file dữ liệu: du_lieu/ban_hang.db
# (từ file này đi ngược lên 2 cấp là thư mục dự án)
DUONG_DAN_CSDL = Path(__file__).parent.parent / "du_lieu" / "ban_hang.db"


# Các mức thuế suất chọn được (dropdown). Ô trống nghĩa là chưa chọn.
THUE_SUAT_HOP_LE = ["5%", "8%", "10%", "KCT", "KKKNT", "Khác"]


def chuan_hoa_thue_suat(gia_tri):
    """Đưa một giá trị thuế suất về đúng một mức trong THUE_SUAT_HOP_LE (không phân biệt hoa thường,
    "10" hay "10 %" đều thành "10%"). Trống thì trả về "". Không nhận ra được thì trả về None."""
    chu = str(gia_tri or "").strip().replace(" ", "")
    if chu == "":
        return ""
    for muc in THUE_SUAT_HOP_LE:
        if chu.lower() == muc.lower():
            return muc
    if chu.lower() == "khac":    # gõ không dấu
        return "Khác"
    so = chu[:-1] if chu.endswith("%") else chu    # bỏ đúng một dấu % ở cuối (nếu có)
    if so in ("5", "8", "10"):
        return so + "%"
    return None


def mo_ket_noi():
    """Mở kết nối đến file dữ liệu. Nơi nào cần đọc/ghi dữ liệu thì gọi hàm này."""
    # Mở file dữ liệu (chưa có thì tự tạo)
    ket_noi = sqlite3.connect(DUONG_DAN_CSDL)
    # Cho phép đọc dữ liệu theo tên cột, ví dụ dong['gia_tri']
    ket_noi.row_factory = sqlite3.Row
    # Bật kiểm tra liên kết giữa các bảng (SQLite mặc định tắt tính năng này)
    ket_noi.execute("PRAGMA foreign_keys = ON")
    return ket_noi


def tao_bang():
    """Tạo các bảng nếu chưa có. Chạy nhiều lần cũng không sao."""
    ket_noi = mo_ket_noi()
    ket_noi.executescript("""
        -- Bảng chính: thông tin của mỗi sản phẩm (mỗi sản phẩm có 1 id nội bộ)
        CREATE TABLE IF NOT EXISTS san_pham (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ten_san_pham TEXT NOT NULL,
            don_vi_tinh_chinh TEXT NOT NULL,
            dang_ban INTEGER NOT NULL DEFAULT 1,
            nhan_hang TEXT NOT NULL DEFAULT '',
            phan_loai TEXT NOT NULL DEFAULT '',
            dinh_muc_ton REAL NOT NULL DEFAULT 0,
            thue_suat TEXT NOT NULL DEFAULT '',
            -- Tính chất: hàng hóa, dịch vụ hoặc combo
            tinh_chat TEXT NOT NULL DEFAULT 'hang_hoa' CHECK (tinh_chat IN ('hang_hoa', 'dich_vu', 'combo')),
            -- Khối lượng của MỘT đơn vị chính: giữ giá trị và đơn vị người dùng nhập, kèm số đã quy đổi sang kg.
            -- Để trống (NULL) nghĩa là chưa khai báo khối lượng.
            khoi_luong_gia_tri REAL,
            khoi_luong_don_vi TEXT NOT NULL DEFAULT '',
            khoi_luong_kg REAL
        );

        -- Danh sách barcode của đơn vị chính. PRIMARY KEY ở cột "ma" để không mã nào bị trùng
        CREATE TABLE IF NOT EXISTS ma_san_pham (
            ma TEXT PRIMARY KEY,
            san_pham_id INTEGER NOT NULL REFERENCES san_pham(id)
        );

        -- Đơn vị chuyển đổi (thùng, lốc...). Mã đơn vị có thể để trống (lưu NULL); có mã thì không được trùng
        -- (SQLite cho phép nhiều dòng NULL nhưng không cho 2 mã thật giống nhau).
        CREATE TABLE IF NOT EXISTS don_vi_chuyen_doi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ma_don_vi TEXT UNIQUE,
            san_pham_id INTEGER NOT NULL REFERENCES san_pham(id),
            ten_don_vi TEXT NOT NULL,
            he_so_quy_doi REAL NOT NULL CHECK (he_so_quy_doi > 0)
        );

        -- Bộ đếm để tạo mã tự động (SPxxxx, NCCxxxx, KHxxxx, mã phiếu theo ngày...).
        -- Số chỉ tăng, không lùi, nên không cấp lại số cũ
        CREATE TABLE IF NOT EXISTS bo_dem (
            ten TEXT PRIMARY KEY,
            gia_tri INTEGER NOT NULL
        );

        -- Đối tác: MỘT hồ sơ chung cho nhà cung cấp, khách hàng và đối tượng nội bộ.
        -- Mỗi đối tác chỉ có MỘT hồ sơ và MỘT mã, dù thuộc một hay nhiều loại.
        -- Mã bắt đầu bằng NCC nếu hồ sơ được thêm ở tab nhà cung cấp, bằng KH nếu thêm ở tab khách hàng
        -- (hoặc là mã riêng do người dùng đặt); mã không được trùng.
        -- Mã số thuế để trống thì lưu NULL: SQLite cho phép nhiều dòng NULL
        -- nhưng không cho 2 mã số thuế có thật mà giống nhau.
        CREATE TABLE IF NOT EXISTS doi_tac (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ma_doi_tac TEXT NOT NULL UNIQUE,
            ten_doi_tac TEXT NOT NULL,
            ma_so_thue TEXT UNIQUE,
            dia_chi TEXT NOT NULL DEFAULT '',
            so_dien_thoai TEXT NOT NULL DEFAULT '',
            email TEXT NOT NULL DEFAULT '',
            ghi_chu TEXT NOT NULL DEFAULT '',
            dang_giao_dich INTEGER NOT NULL DEFAULT 1,
            la_khach_hang INTEGER NOT NULL DEFAULT 0,
            la_nha_cung_cap INTEGER NOT NULL DEFAULT 0,
            la_noi_bo INTEGER NOT NULL DEFAULT 0,
            -- Nhóm khách hàng (chỉ dùng cho khách hàng); để trống được
            nhom_khach_hang TEXT NOT NULL DEFAULT ''
                CHECK (nhom_khach_hang IN ('', 'khach_si', 'doanh_nghiep', 'dai_ly', 'cua_hang', 'tieu_dung')),
            -- Chỉ dành cho nhân viên (đối tượng nội bộ): nơi làm việc (nhập tự do) và chức danh; để trống được
            don_vi TEXT NOT NULL DEFAULT '',
            chuc_danh TEXT NOT NULL DEFAULT ''
                CHECK (chuc_danh IN ('', 'ke_toan', 'admin', 'nhan_vien_ban_hang')),
            -- Phải thuộc ít nhất một loại (cơ sở dữ liệu cũng chặn, ngoài việc kiểm tra bằng code)
            CHECK (la_khach_hang = 1 OR la_nha_cung_cap = 1 OR la_noi_bo = 1)
        );

        -- Kho (chi nhánh). Mỗi phiếu nhập thuộc về một kho; tồn kho của từng kho được tính từ các phiếu nhập
        -- hoàn thành của kho đó. Có một kho mặc định (la_mac_dinh = 1, "Kho chính") tự tạo sẵn,
        -- không xóa và không ngừng hoạt động được; phiếu nhập không ghi kho thì vào kho này.
        CREATE TABLE IF NOT EXISTS kho (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ma_kho TEXT NOT NULL UNIQUE,
            ten_kho TEXT NOT NULL,
            dia_chi TEXT NOT NULL DEFAULT '',
            trang_thai TEXT NOT NULL DEFAULT 'hoat_dong'
                CHECK (trang_thai IN ('hoat_dong', 'ngung_hoat_dong')),
            la_mac_dinh INTEGER NOT NULL DEFAULT 0 CHECK (la_mac_dinh IN (0, 1))
        );

        -- Sản phẩm mà một kho (không phải kho mặc định) có bán / lưu trữ. Kho mặc định luôn có đầy đủ mọi sản phẩm
        -- nên không lưu dòng nào ở đây. Số lượng và giá trị tồn KHÔNG lưu ở đây mà tính từ các phiếu.
        CREATE TABLE IF NOT EXISTS kho_san_pham (
            kho_id INTEGER NOT NULL REFERENCES kho(id),
            san_pham_id INTEGER NOT NULL REFERENCES san_pham(id),
            PRIMARY KEY (kho_id, san_pham_id)
        );

        -- Phiếu nhập hàng (phần đầu phiếu). Các số tiền tổng (cộng tiền hàng, chiết khấu,
        -- thành tiền) không lưu mà tính từ các dòng hàng, để không bao giờ bị lệch.
        -- Phiếu nối với đối tác (đóng vai nhà cung cấp) bằng id nội bộ, nên đổi mã đối tác phiếu vẫn đúng.
        CREATE TABLE IF NOT EXISTS phieu_nhap (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ma_phieu TEXT NOT NULL UNIQUE,
            ngay_gio TEXT NOT NULL,
            trang_thai TEXT NOT NULL DEFAULT 'dat_hang'
                CHECK (trang_thai IN ('dat_hang', 'hoan_thanh', 'da_huy')),
            nha_cung_cap_id INTEGER NOT NULL REFERENCES doi_tac(id),
            loai_chiet_khau TEXT NOT NULL DEFAULT 'phan_tram'
                CHECK (loai_chiet_khau IN ('phan_tram', 'so_tien')),
            gia_tri_chiet_khau REAL NOT NULL DEFAULT 0 CHECK (gia_tri_chiet_khau >= 0),
            -- Ngày giờ phiếu được hoàn thành (trống khi chưa hoàn thành hoặc đã mở lại)
            ngay_gio_hoan_thanh TEXT,
            -- Kho nhận hàng của phiếu
            kho_id INTEGER REFERENCES kho(id)
        );

        -- Bảng giá. Hai bảng mặc định (niêm yết và bán lẻ, có ma_mac_dinh) không xóa được.
        -- Bảng mặc định tự chứa mọi sản phẩm; bảng tự tạo chỉ chứa các sản phẩm đã thêm vào.
        CREATE TABLE IF NOT EXISTS bang_gia (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ten_bang_gia TEXT NOT NULL UNIQUE,
            ma_mac_dinh TEXT UNIQUE CHECK (ma_mac_dinh IN ('niem_yet', 'ban_le'))
        );

        -- Giá của từng sản phẩm theo từng đơn vị trong một bảng giá.
        -- ten_don_vi để trống nghĩa là đơn vị chính; đơn vị quy đổi thì ghi tên đơn vị (thùng, lốc...).
        -- gia để trống nghĩa là chưa nhập giá; khong_ban = 1 nghĩa là cố ý không bán đơn vị này.
        CREATE TABLE IF NOT EXISTS bang_gia_dong (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bang_gia_id INTEGER NOT NULL REFERENCES bang_gia(id),
            san_pham_id INTEGER NOT NULL REFERENCES san_pham(id),
            ten_don_vi TEXT NOT NULL DEFAULT '',
            gia REAL CHECK (gia IS NULL OR gia >= 0),
            khong_ban INTEGER NOT NULL DEFAULT 0 CHECK (khong_ban IN (0, 1)),
            UNIQUE (bang_gia_id, san_pham_id, ten_don_vi)
        );

        -- Tạo sẵn hai bảng giá mặc định (đã có rồi thì bỏ qua)
            INSERT INTO bang_gia (ten_bang_gia, ma_mac_dinh)
                SELECT 'Bảng giá niêm yết', 'niem_yet'
                WHERE NOT EXISTS (SELECT 1 FROM bang_gia WHERE ma_mac_dinh = 'niem_yet');
            INSERT INTO bang_gia (ten_bang_gia, ma_mac_dinh)
                SELECT 'Bảng giá bán lẻ', 'ban_le'
                WHERE NOT EXISTS (SELECT 1 FROM bang_gia WHERE ma_mac_dinh = 'ban_le');

        -- Các dòng hàng của phiếu nhập. Dòng lưu tên đơn vị và hệ số quy đổi tại lúc nhập,
        -- nên sau này đổi hệ số của sản phẩm thì phiếu cũ vẫn đúng.
        CREATE TABLE IF NOT EXISTS chi_tiet_phieu_nhap (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phieu_nhap_id INTEGER NOT NULL REFERENCES phieu_nhap(id),
            san_pham_id INTEGER NOT NULL REFERENCES san_pham(id),
            so_luong REAL NOT NULL CHECK (so_luong > 0),
            ten_don_vi TEXT NOT NULL,
            he_so_quy_doi REAL NOT NULL CHECK (he_so_quy_doi > 0),
            don_gia REAL NOT NULL DEFAULT 0 CHECK (don_gia >= 0),
            chiet_khau_phan_tram REAL NOT NULL DEFAULT 0
                CHECK (chiet_khau_phan_tram >= 0 AND chiet_khau_phan_tram <= 100)
        );

        -- Bảng định mức giá: mỗi bảng dành riêng cho MỘT phân loại trong MỘT nhãn hàng.
        -- Mỗi bảng có một danh sách công thức (các mức số lượng) và một danh sách sản phẩm.
        CREATE TABLE IF NOT EXISTS bang_dinh_muc (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nhan_hang TEXT NOT NULL,
            phan_loai TEXT NOT NULL
        );

        -- Các công thức của một bảng định mức, mỗi dòng là một mức: khi mua từ so_luong (tính theo
        -- đơn vị chính) trở lên thì giá tính theo công thức (phep_tinh, kieu_so, gia_tri) trên giá của
        -- bảng giá đang áp dụng, ví dụ: từ 6 trừ 500 (giá trị). Mỗi mức số lượng trong một bảng chỉ có một công thức.
        CREATE TABLE IF NOT EXISTS bang_dinh_muc_cong_thuc (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bang_dinh_muc_id INTEGER NOT NULL REFERENCES bang_dinh_muc(id),
            so_luong REAL NOT NULL CHECK (so_luong > 0),
            phep_tinh TEXT NOT NULL CHECK (phep_tinh IN ('cong', 'tru', 'nhan')),
            kieu_so TEXT NOT NULL CHECK (kieu_so IN ('phan_tram', 'gia_tri', 'he_so')),
            gia_tri REAL NOT NULL CHECK (gia_tri >= 0),
            UNIQUE (bang_dinh_muc_id, so_luong)
        );

        -- Sản phẩm thuộc từng bảng định mức. san_pham_id là khóa chính nên mỗi sản phẩm
        -- chỉ nằm trong một bảng định mức (SQLite tự chặn nhập trùng).
        CREATE TABLE IF NOT EXISTS bang_dinh_muc_san_pham (
            san_pham_id INTEGER PRIMARY KEY REFERENCES san_pham(id),
            bang_dinh_muc_id INTEGER NOT NULL REFERENCES bang_dinh_muc(id)
        );

        -- Phiếu bán (đầu phiếu): mã BHddmmyy-xxxx, ngày giờ, trạng thái, khách hàng và ghi chú.
        -- khach_hang_id để trống nghĩa là bán cho người tiêu dùng (không ghi tên khách).
        -- ngay_gio_hoan_thanh dùng ở phần hoàn thành phiếu (làm sau).
        CREATE TABLE IF NOT EXISTS phieu_ban (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ma_phieu TEXT NOT NULL UNIQUE,
            ngay_gio TEXT NOT NULL,
            trang_thai TEXT NOT NULL DEFAULT 'dat_hang'
                CHECK (trang_thai IN ('dat_hang', 'hoan_thanh', 'da_huy')),
            khach_hang_id INTEGER REFERENCES doi_tac(id),
            ghi_chu TEXT NOT NULL DEFAULT '',
            ngay_gio_hoan_thanh TEXT
        );

        -- Dòng hàng của phiếu bán. Mỗi dòng lưu "ảnh chụp" tại thời điểm chọn: mã, tên, đơn vị, hệ số quy đổi
        -- và giá bảng giá bán lẻ lúc đó, nên sau này đổi bảng giá, đổi tên sản phẩm... thì phiếu cũ không đổi.
        -- Mỗi sản phẩm chỉ có một dòng trong một phiếu. thu_tu là thứ tự dòng trên form (1 là dòng đầu).
        -- la_don_vi_chinh: 1 là đơn vị chính, 0 là đơn vị quy đổi (ten_don_vi là tên đơn vị đang bán).
        -- don_gia_bang_gia để trống nghĩa là lúc đó đơn vị này chưa có giá trong bảng giá bán lẻ (giá do người dùng nhập).
        CREATE TABLE IF NOT EXISTS chi_tiet_phieu_ban (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phieu_ban_id INTEGER NOT NULL REFERENCES phieu_ban(id),
            thu_tu INTEGER NOT NULL,
            san_pham_id INTEGER NOT NULL REFERENCES san_pham(id),
            ma_san_pham TEXT NOT NULL,
            ten_san_pham TEXT NOT NULL,
            ten_don_vi_chinh TEXT NOT NULL,
            ten_don_vi TEXT NOT NULL,
            la_don_vi_chinh INTEGER NOT NULL CHECK (la_don_vi_chinh IN (0, 1)),
            he_so_quy_doi REAL NOT NULL CHECK (he_so_quy_doi > 0),
            so_luong REAL NOT NULL CHECK (so_luong > 0),
            don_gia_bang_gia REAL,
            don_gia REAL NOT NULL CHECK (don_gia >= 0),
            thanh_tien REAL NOT NULL CHECK (thanh_tien >= 0),
            UNIQUE (phieu_ban_id, san_pham_id)
        );

        -- Ảnh chụp của từng khối định mức trong phiếu bán (chỉ có khi khối đã đạt mức). Lưu đủ các mức của
        -- bảng định mức tại thời điểm đó nên sau này đổi bảng định mức thì phiếu cũ không đổi.
        -- bang_dinh_muc_id không đặt khóa ngoại vì bảng định mức có thể bị xóa sau này.
        CREATE TABLE IF NOT EXISTS khoi_dinh_muc_phieu_ban (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phieu_ban_id INTEGER NOT NULL REFERENCES phieu_ban(id),
            bang_dinh_muc_id INTEGER NOT NULL,
            nhan_hang TEXT NOT NULL,
            phan_loai TEXT NOT NULL,
            cac_cong_thuc TEXT NOT NULL,
            so_luong_gop REAL NOT NULL,
            so_luong_dat REAL NOT NULL,
            phep_tinh TEXT NOT NULL,
            kieu_so TEXT NOT NULL,
            gia_tri REAL NOT NULL,
            khong_ap_dung INTEGER NOT NULL DEFAULT 0 CHECK (khong_ap_dung IN (0, 1)),
            UNIQUE (phieu_ban_id, bang_dinh_muc_id)
        );

        -- Tạo sẵn 3 bộ đếm mã (sản phẩm, nhà cung cấp, khách hàng) bắt đầu từ 0, đã có rồi thì bỏ qua
        INSERT OR IGNORE INTO bo_dem (ten, gia_tri) VALUES ('ma_sp', 0);
        INSERT OR IGNORE INTO bo_dem (ten, gia_tri) VALUES ('ma_ncc', 0);
        INSERT OR IGNORE INTO bo_dem (ten, gia_tri) VALUES ('ma_kh', 0);
        INSERT OR IGNORE INTO bo_dem (ten, gia_tri) VALUES ('ma_nv', 0);
        INSERT OR IGNORE INTO bo_dem (ten, gia_tri) VALUES ('ma_kho', 0);
        INSERT OR IGNORE INTO bo_dem (ten, gia_tri) VALUES ('ma_pc', 0);
        INSERT OR IGNORE INTO bo_dem (ten, gia_tri) VALUES ('ma_pt', 0);

        -- Phiếu thu (tiền thu vào), làm giống phiếu chi. Phiếu thu tiền hàng nối với phiếu bán bằng phieu_ban_id.
        -- Người thu (nhân viên) và người nộp (khách hàng) chọn từ danh sách (lưu id) hoặc nhập tay (chỉ lưu tên).
        CREATE TABLE IF NOT EXISTS phieu_thu (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ma_phieu TEXT NOT NULL UNIQUE,
            ngay_gio TEXT NOT NULL,
            hang_muc TEXT NOT NULL CHECK (hang_muc IN ('thu_tien_hang', 'thu_khac')),
            dien_giai TEXT NOT NULL DEFAULT '',
            gia_tri REAL NOT NULL CHECK (gia_tri > 0),
            hinh_thuc TEXT NOT NULL DEFAULT 'tien_mat' CHECK (hinh_thuc IN ('tien_mat', 'chuyen_khoan')),
            nguoi_thu_id INTEGER REFERENCES doi_tac(id),
            nguoi_thu_ten TEXT NOT NULL DEFAULT '',
            nguoi_nop_id INTEGER REFERENCES doi_tac(id),
            nguoi_nop_ten TEXT NOT NULL DEFAULT '',
            phieu_ban_id INTEGER REFERENCES phieu_ban(id),
            giam_tru REAL NOT NULL DEFAULT 0 CHECK (giam_tru >= 0),
            trang_thai TEXT NOT NULL DEFAULT 'hoan_thanh' CHECK (trang_thai IN ('hoan_thanh', 'da_huy'))
        );

        -- Phiếu chi (tiền chi ra). Phiếu chi trả tiền hàng nối với phiếu nhập bằng phieu_nhap_id (trống nếu chi khác).
        -- Người chi (nhân viên) và người nhận (nhà cung cấp) có thể chọn từ danh sách (lưu id) hoặc nhập tay (chỉ lưu tên).
        -- Phiếu chi không xóa mất dấu: hủy thì chuyển sang 'da_huy'.
        CREATE TABLE IF NOT EXISTS phieu_chi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ma_phieu TEXT NOT NULL UNIQUE,
            ngay_gio TEXT NOT NULL,
            hang_muc TEXT NOT NULL
                CHECK (hang_muc IN ('chi_phi_quan_ly', 'tra_tien_hang', 'tra_tien_nhan_cong', 'chi_khac')),
            dien_giai TEXT NOT NULL DEFAULT '',
            gia_tri REAL NOT NULL CHECK (gia_tri > 0),
            hinh_thuc TEXT NOT NULL DEFAULT 'tien_mat' CHECK (hinh_thuc IN ('tien_mat', 'chuyen_khoan')),
            nguoi_chi_id INTEGER REFERENCES doi_tac(id),
            nguoi_chi_ten TEXT NOT NULL DEFAULT '',
            nguoi_nhan_id INTEGER REFERENCES doi_tac(id),
            nguoi_nhan_ten TEXT NOT NULL DEFAULT '',
            phieu_nhap_id INTEGER REFERENCES phieu_nhap(id),
            giam_tru REAL NOT NULL DEFAULT 0 CHECK (giam_tru >= 0),
            trang_thai TEXT NOT NULL DEFAULT 'hoan_thanh' CHECK (trang_thai IN ('hoan_thanh', 'da_huy'))
        );

        -- Phiếu trả hàng: loai 'da_ban' (khách trả hàng đã mua, tồn tăng) hoặc 'da_nhap' (trả hàng cho nhà cung cấp, tồn giảm).
        -- Trả theo hóa đơn thì có phieu_ban_id / phieu_nhap_id; không theo hóa đơn thì để trống và chọn kho.
        -- Dòng hàng là "ảnh chụp" lúc trả (mã, tên, đơn vị, hệ số quy đổi, đơn giá) và có kho riêng của dòng.
        CREATE TABLE IF NOT EXISTS phieu_tra_hang (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ma_phieu TEXT NOT NULL UNIQUE,
            loai TEXT NOT NULL CHECK (loai IN ('da_ban', 'da_nhap')),
            ngay_gio TEXT NOT NULL,
            trang_thai TEXT NOT NULL DEFAULT 'hoan_thanh' CHECK (trang_thai IN ('hoan_thanh', 'da_huy')),
            phieu_ban_id INTEGER REFERENCES phieu_ban(id),
            phieu_nhap_id INTEGER REFERENCES phieu_nhap(id),
            doi_tac_id INTEGER REFERENCES doi_tac(id),
            kho_id INTEGER NOT NULL REFERENCES kho(id),
            ghi_chu TEXT NOT NULL DEFAULT '',
            tong_tien REAL NOT NULL DEFAULT 0 CHECK (tong_tien >= 0)
        );
        CREATE TABLE IF NOT EXISTS chi_tiet_phieu_tra_hang (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phieu_tra_hang_id INTEGER NOT NULL REFERENCES phieu_tra_hang(id),
            san_pham_id INTEGER NOT NULL REFERENCES san_pham(id),
            ma_san_pham TEXT NOT NULL DEFAULT '',
            ten_san_pham TEXT NOT NULL,
            ten_don_vi TEXT NOT NULL,
            he_so_quy_doi REAL NOT NULL CHECK (he_so_quy_doi > 0),
            so_luong REAL NOT NULL CHECK (so_luong > 0),
            don_gia REAL NOT NULL CHECK (don_gia >= 0),
            thanh_tien REAL NOT NULL CHECK (thanh_tien >= 0),
            kho_id INTEGER REFERENCES kho(id)
        );

        -- Phiếu kiểm kê kho (KKddmmyy-xxxx). 'nhap': đang nhập số thực tế, chưa đổi tồn; 'da_can_bang': đã cân bằng kho, chenh_lech
        -- (thực tế - sổ sách lúc cân bằng) được cộng vào tồn kho; 'da_huy': không còn tác dụng.
        CREATE TABLE IF NOT EXISTS phieu_kiem_ke (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ma_phieu TEXT NOT NULL UNIQUE,
            ngay_gio TEXT NOT NULL,
            kho_id INTEGER NOT NULL REFERENCES kho(id),
            trang_thai TEXT NOT NULL DEFAULT 'nhap' CHECK (trang_thai IN ('nhap', 'da_can_bang', 'da_huy')),
            ghi_chu TEXT NOT NULL DEFAULT '',
            ngay_gio_can_bang TEXT
        );
        CREATE TABLE IF NOT EXISTS chi_tiet_phieu_kiem_ke (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phieu_kiem_ke_id INTEGER NOT NULL REFERENCES phieu_kiem_ke(id),
            san_pham_id INTEGER NOT NULL REFERENCES san_pham(id),
            ma_san_pham TEXT NOT NULL DEFAULT '',
            ten_san_pham TEXT NOT NULL,
            don_vi TEXT NOT NULL,
            ton_so_sach REAL NOT NULL DEFAULT 0,
            ton_thuc_te REAL CHECK (ton_thuc_te IS NULL OR ton_thuc_te >= 0),
            chenh_lech REAL NOT NULL DEFAULT 0
        );
    """)

    # Phiếu nhập tạo từ trước chưa có cột "thanh toán ngay" thì thêm vào (phiếu cũ coi như chưa chọn)
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(phieu_nhap)")]
    if "thanh_toan_ngay" not in cac_cot:
        ket_noi.execute("ALTER TABLE phieu_nhap ADD COLUMN thanh_toan_ngay INTEGER NOT NULL DEFAULT 0")
    # Phiếu chi / phiếu thu đã có từ trước chưa có cột "làm tròn / giảm trừ" thì thêm vào (phiếu cũ là 0)
    for bang in ("phieu_chi", "phieu_thu"):
        cac_cot = [dong["name"] for dong in ket_noi.execute(f"PRAGMA table_info({bang})")]
        if "giam_tru" not in cac_cot:
            ket_noi.execute(f"ALTER TABLE {bang} ADD COLUMN giam_tru REAL NOT NULL DEFAULT 0")
    # Mọi loại phiếu ghi lại người lập (tài khoản đăng nhập). Phiếu tạo từ trước khi có đăng nhập để trống,
    # nên chỉ Admin và Kế toán thấy được
    for bang in ("phieu_nhap", "phieu_ban", "phieu_thu", "phieu_chi", "phieu_tra_hang", "phieu_kiem_ke"):
        cac_cot = [dong["name"] for dong in ket_noi.execute(f"PRAGMA table_info({bang})")]
        if "nguoi_lap_id" not in cac_cot:
            ket_noi.execute(f"ALTER TABLE {bang} ADD COLUMN nguoi_lap_id INTEGER")
    # "Xóa" phiếu nhập/bán/thu/chi là xóa mềm: phiếu biến mất khỏi giao diện nhưng vẫn nằm trong cơ sở dữ liệu (da_xoa = 1)
    for bang in ("phieu_nhap", "phieu_ban", "phieu_thu", "phieu_chi"):
        cac_cot = [dong["name"] for dong in ket_noi.execute(f"PRAGMA table_info({bang})")]
        if "da_xoa" not in cac_cot:
            ket_noi.execute(f"ALTER TABLE {bang} ADD COLUMN da_xoa INTEGER NOT NULL DEFAULT 0")
    # Lịch sử sửa phiếu: mỗi lần sửa / hủy / mở lại / xóa một phiếu ghi một dòng, kèm nội dung trước và sau khi đổi
    ket_noi.execute("""CREATE TABLE IF NOT EXISTS lich_su_sua_phieu (
        id INTEGER PRIMARY KEY AUTOINCREMENT, loai TEXT NOT NULL, phieu_id INTEGER NOT NULL, ma_phieu TEXT NOT NULL DEFAULT '',
        nguoi_dung_id INTEGER, ten_nguoi_dung TEXT NOT NULL DEFAULT '', thoi_gian TEXT NOT NULL,
        hanh_dong TEXT NOT NULL, tom_tat TEXT NOT NULL DEFAULT '', truoc TEXT, sau TEXT)""")
    ket_noi.execute("CREATE INDEX IF NOT EXISTS ix_lich_su_sua_phieu ON lich_su_sua_phieu (loai, phieu_id)")
    # Phiếu bán tạo từ trước chưa có cột "thu tiền ngay" thì thêm vào (phiếu cũ coi như chưa chọn)
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(phieu_ban)")]
    if "thu_tien_ngay" not in cac_cot:
        ket_noi.execute("ALTER TABLE phieu_ban ADD COLUMN thu_tien_ngay INTEGER NOT NULL DEFAULT 0")

    # Giá vốn khóa trên từng dòng phiếu bán (NULL: chưa khóa hoặc chưa có giá vốn)
    can_dien_gia_von = "gia_von" not in [d["name"] for d in ket_noi.execute("PRAGMA table_info(chi_tiet_phieu_ban)")]
    if can_dien_gia_von:
        ket_noi.execute("ALTER TABLE chi_tiet_phieu_ban ADD COLUMN gia_von REAL")
        ket_noi.execute("ALTER TABLE chi_tiet_phieu_ban ADD COLUMN gia_von_uoc_tinh INTEGER NOT NULL DEFAULT 0")

    # Bảng đối tác tạo từ trước chưa có cột nhóm khách hàng thì thêm vào (dữ liệu cũ để trống)
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(doi_tac)")]
    if "nhom_khach_hang" not in cac_cot:
        ket_noi.execute(
            """ALTER TABLE doi_tac ADD COLUMN nhom_khach_hang TEXT NOT NULL DEFAULT ''
               CHECK (nhom_khach_hang IN ('', 'khach_si', 'doanh_nghiep', 'dai_ly', 'cua_hang', 'tieu_dung'))"""
        )

    # Bảng đối tác tạo từ trước chưa có đơn vị và chức danh (dành cho nhân viên) thì thêm vào, dữ liệu cũ để trống
    if "don_vi" not in cac_cot:
        ket_noi.execute("ALTER TABLE doi_tac ADD COLUMN don_vi TEXT NOT NULL DEFAULT ''")
    if "chuc_danh" not in cac_cot:
        ket_noi.execute(
            """ALTER TABLE doi_tac ADD COLUMN chuc_danh TEXT NOT NULL DEFAULT ''
               CHECK (chuc_danh IN ('', 'ke_toan', 'admin', 'nhan_vien_ban_hang'))"""
        )

    # Bảng phiếu nhập tạo từ trước chưa có cột ngày giờ hoàn thành thì thêm vào (dữ liệu cũ giữ nguyên).
    # Phiếu đã hoàn thành từ trước thì tạm lấy ngày giờ lập phiếu làm ngày giờ hoàn thành.
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(phieu_nhap)")]
    if "ngay_gio_hoan_thanh" not in cac_cot:
        ket_noi.execute("ALTER TABLE phieu_nhap ADD COLUMN ngay_gio_hoan_thanh TEXT")
        ket_noi.execute(
            "UPDATE phieu_nhap SET ngay_gio_hoan_thanh = ngay_gio WHERE trang_thai = 'hoan_thanh'"
        )


    # Tạo sẵn kho mặc định nếu chưa có (đã có rồi thì bỏ qua)
    if ket_noi.execute("SELECT 1 FROM kho WHERE la_mac_dinh = 1").fetchone() is None:
        while True:
            ket_noi.execute("UPDATE bo_dem SET gia_tri = gia_tri + 1 WHERE ten = 'ma_kho'")
            so = ket_noi.execute("SELECT gia_tri FROM bo_dem WHERE ten = 'ma_kho'").fetchone()["gia_tri"]
            ma = f"KHO{so:04d}"
            if ket_noi.execute("SELECT 1 FROM kho WHERE ma_kho = ?", (ma,)).fetchone() is None:
                break
        ket_noi.execute(
            "INSERT INTO kho (ma_kho, ten_kho, la_mac_dinh) VALUES (?, 'Kho chính', 1)", (ma,)
        )

    # Bảng phiếu nhập tạo từ trước chưa có cột kho thì thêm vào; phiếu cũ (chưa ghi kho) thuộc kho mặc định
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(phieu_nhap)")]
    if "kho_id" not in cac_cot:
        ket_noi.execute("ALTER TABLE phieu_nhap ADD COLUMN kho_id INTEGER REFERENCES kho(id)")
    ket_noi.execute(
        "UPDATE phieu_nhap SET kho_id = (SELECT id FROM kho WHERE la_mac_dinh = 1) WHERE kho_id IS NULL"
    )

    # Bảng giá "tính theo kho": giá vốn trong bảng giá lấy từ giá vốn bình quân của kho này.
    # Bảng giá cũ (chưa chọn kho) và hai bảng mặc định thuộc kho mặc định.
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(bang_gia)")]
    if "kho_id" not in cac_cot:
        ket_noi.execute("ALTER TABLE bang_gia ADD COLUMN kho_id INTEGER REFERENCES kho(id)")
    ket_noi.execute(
        "UPDATE bang_gia SET kho_id = (SELECT id FROM kho WHERE la_mac_dinh = 1) WHERE kho_id IS NULL"
    )

    # Bảng phiếu bán tạo từ trước chưa có cột loại hình thì thêm vào (dữ liệu cũ giữ nguyên).
    # Phiếu cũ tự thành "bán cho người tiêu dùng".
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(phieu_ban)")]
    if "loai_hinh" not in cac_cot:
        ket_noi.execute(
            """ALTER TABLE phieu_ban ADD COLUMN loai_hinh TEXT NOT NULL DEFAULT 'nguoi_tieu_dung'
               CHECK (loai_hinh IN ('nguoi_tieu_dung', 'ban_si'))"""
        )


    # Bảng giá của phiếu bán: giá các dòng hàng lấy từ bảng giá này (phiếu cũ thuộc bảng giá bán lẻ mặc định).
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(phieu_ban)")]
    if "bang_gia_id" not in cac_cot:
        ket_noi.execute("ALTER TABLE phieu_ban ADD COLUMN bang_gia_id INTEGER REFERENCES bang_gia(id)")
    ket_noi.execute(
        """UPDATE phieu_ban SET bang_gia_id = (SELECT id FROM bang_gia WHERE ma_mac_dinh = 'ban_le')
           WHERE bang_gia_id IS NULL"""
    )

    # Kho của phiếu bán. Phiếu bán cho người tiêu dùng chọn MỘT kho chung cho cả phiếu (phieu_ban.kho_id);
    # phiếu bán sỉ chọn kho theo từng dòng hàng (phieu_ban.kho_id để trống). Mỗi dòng hàng luôn lưu kho của nó
    # (chi_tiet_phieu_ban.kho_id), với phiếu lẻ là kho chung của phiếu. Dữ liệu cũ thuộc kho mặc định.
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(phieu_ban)")]
    if "kho_id" not in cac_cot:
        ket_noi.execute("ALTER TABLE phieu_ban ADD COLUMN kho_id INTEGER REFERENCES kho(id)")
    ket_noi.execute(
        """UPDATE phieu_ban SET kho_id = (SELECT id FROM kho WHERE la_mac_dinh = 1)
           WHERE kho_id IS NULL AND loai_hinh = 'nguoi_tieu_dung'"""
    )
    # Phiếu bán có "chọn kho xuất" hay không: chưa chọn thì tồn vẫn trừ ở kho mặc định nhưng không kiểm tra sản
    # phẩm có thuộc kho hay không. Phiếu cũ coi như chưa chọn.
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(phieu_ban)")]
    if "kho_da_chon" not in cac_cot:
        ket_noi.execute("ALTER TABLE phieu_ban ADD COLUMN kho_da_chon INTEGER NOT NULL DEFAULT 0")
    # Thanh toán của phiếu: hình thức (tiền mặt / chuyển khoản) và số tiền khách trả
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(phieu_ban)")]
    if "hinh_thuc_thanh_toan" not in cac_cot:
        ket_noi.execute("ALTER TABLE phieu_ban ADD COLUMN hinh_thuc_thanh_toan TEXT NOT NULL DEFAULT 'tien_mat'")
    if "khach_tra" not in cac_cot:
        ket_noi.execute("ALTER TABLE phieu_ban ADD COLUMN khach_tra REAL NOT NULL DEFAULT 0")
    # Chiết khấu và ghi chú của từng dòng hàng (chiết khấu tính trên mỗi đơn vị: % của đơn giá hoặc số tiền trừ vào đơn giá)
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(chi_tiet_phieu_ban)")]
    if "chiet_khau_kieu" not in cac_cot:
        ket_noi.execute("ALTER TABLE chi_tiet_phieu_ban ADD COLUMN chiet_khau_kieu TEXT NOT NULL DEFAULT 'phan_tram'")
    if "chiet_khau_gia_tri" not in cac_cot:
        ket_noi.execute("ALTER TABLE chi_tiet_phieu_ban ADD COLUMN chiet_khau_gia_tri REAL NOT NULL DEFAULT 0")
    if "ghi_chu" not in cac_cot:
        ket_noi.execute("ALTER TABLE chi_tiet_phieu_ban ADD COLUMN ghi_chu TEXT NOT NULL DEFAULT ''")
    # Chiết khấu cả hóa đơn: theo % của cộng tiền hàng hoặc theo số tiền; phiếu cũ không có chiết khấu
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(phieu_ban)")]
    if "chiet_khau_kieu" not in cac_cot:
        ket_noi.execute("ALTER TABLE phieu_ban ADD COLUMN chiet_khau_kieu TEXT NOT NULL DEFAULT 'phan_tram'")
    if "chiet_khau_gia_tri" not in cac_cot:
        ket_noi.execute("ALTER TABLE phieu_ban ADD COLUMN chiet_khau_gia_tri REAL NOT NULL DEFAULT 0")
    cac_cot = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(chi_tiet_phieu_ban)")]
    if "kho_id" not in cac_cot:
        ket_noi.execute("ALTER TABLE chi_tiet_phieu_ban ADD COLUMN kho_id INTEGER REFERENCES kho(id)")
    ket_noi.execute(
        "UPDATE chi_tiet_phieu_ban SET kho_id = (SELECT id FROM kho WHERE la_mac_dinh = 1) WHERE kho_id IS NULL"
    )

    # Bảng dòng hàng phiếu bán tạo từ trước chưa có hai cột này thì thêm vào (dữ liệu cũ giữ nguyên).
    # gia_sua_tay: 1 là giá do người dùng gõ tay (dòng không bị định mức đụng tới).
    # bang_dinh_muc_id: bảng định mức mà dòng thuộc về lúc lưu (để trống nếu không thuộc bảng nào).
    cac_cot_dong = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(chi_tiet_phieu_ban)")]
    if "gia_sua_tay" not in cac_cot_dong:
        ket_noi.execute(
            "ALTER TABLE chi_tiet_phieu_ban ADD COLUMN gia_sua_tay INTEGER NOT NULL DEFAULT 0 "
            "CHECK (gia_sua_tay IN (0, 1))"
        )
        # Dòng cũ có giá khác giá bảng giá (hoặc lúc đó chưa có giá bảng giá) là giá gõ tay
        ket_noi.execute(
            "UPDATE chi_tiet_phieu_ban SET gia_sua_tay = 1 WHERE don_gia_bang_gia IS NULL OR don_gia <> don_gia_bang_gia"
        )
    if "bang_dinh_muc_id" not in cac_cot_dong:
        ket_noi.execute("ALTER TABLE chi_tiet_phieu_ban ADD COLUMN bang_dinh_muc_id INTEGER")

    # Bảng sản phẩm tạo từ trước chưa có các cột tính chất và khối lượng thì thêm vào (dữ liệu cũ giữ nguyên).
    # Sản phẩm cũ tự thành "hàng hóa", chưa có khối lượng.
    cac_cot_sp = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(san_pham)")]
    if "tinh_chat" not in cac_cot_sp:
        ket_noi.execute(
            """ALTER TABLE san_pham ADD COLUMN tinh_chat TEXT NOT NULL DEFAULT 'hang_hoa'
               CHECK (tinh_chat IN ('hang_hoa', 'dich_vu', 'combo'))"""
        )
    if "khoi_luong_gia_tri" not in cac_cot_sp:
        ket_noi.execute("ALTER TABLE san_pham ADD COLUMN khoi_luong_gia_tri REAL")
        ket_noi.execute("ALTER TABLE san_pham ADD COLUMN khoi_luong_don_vi TEXT NOT NULL DEFAULT ''")
        ket_noi.execute("ALTER TABLE san_pham ADD COLUMN khoi_luong_kg REAL")

    # Thuế suất giờ chọn trong danh sách cố định. Giá trị cũ gõ tay đưa về đúng mức nếu nhận ra được
    # (10, 10% -> 10%; kct -> KCT...), còn lại đổi thành "Khác". Ô trống vẫn để trống.
    for dong in ket_noi.execute("SELECT DISTINCT thue_suat FROM san_pham WHERE thue_suat <> ''").fetchall():
        cu = dong["thue_suat"]
        moi = chuan_hoa_thue_suat(cu) or "Khác"
        if moi != cu:
            ket_noi.execute("UPDATE san_pham SET thue_suat = ? WHERE thue_suat = ?", (moi, cu))

    # Bảng đơn vị chuyển đổi tạo từ trước dùng mã đơn vị làm khóa chính (bắt buộc có mã).
    # Dựng lại với khóa id riêng để mã được để trống; giữ nguyên dữ liệu và thứ tự.
    cac_cot_dv = [dong["name"] for dong in ket_noi.execute("PRAGMA table_info(don_vi_chuyen_doi)")]
    if "id" not in cac_cot_dv:
        ket_noi.executescript("""
            ALTER TABLE don_vi_chuyen_doi RENAME TO don_vi_chuyen_doi_cu;
            CREATE TABLE don_vi_chuyen_doi (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ma_don_vi TEXT UNIQUE,
                san_pham_id INTEGER NOT NULL REFERENCES san_pham(id),
                ten_don_vi TEXT NOT NULL,
                he_so_quy_doi REAL NOT NULL CHECK (he_so_quy_doi > 0)
            );
            INSERT INTO don_vi_chuyen_doi (ma_don_vi, san_pham_id, ten_don_vi, he_so_quy_doi)
                SELECT NULLIF(ma_don_vi, ''), san_pham_id, ten_don_vi, he_so_quy_doi
                FROM don_vi_chuyen_doi_cu ORDER BY rowid;
            DROP TABLE don_vi_chuyen_doi_cu;
        """)

    # Người dùng đăng nhập, phiên đăng nhập và cài đặt hệ thống (cửa hàng, quyền của nhân viên bán hàng)
    ket_noi.executescript("""
        CREATE TABLE IF NOT EXISTS nguoi_dung (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ten_dang_nhap TEXT NOT NULL UNIQUE,
            ten_hien_thi TEXT NOT NULL,
            mat_khau_bam TEXT NOT NULL,
            vai_tro TEXT NOT NULL CHECK (vai_tro IN ('admin', 'ke_toan', 'ban_hang', 'thu_kho')),
            -- Nhân viên (đối tác nội bộ) tương ứng, để trống được
            nhan_vien_id INTEGER REFERENCES doi_tac(id),
            dang_hoat_dong INTEGER NOT NULL DEFAULT 1,
            tao_luc TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );
        -- Chỉ lưu bản băm của mã phiên, không lưu mã thật
        CREATE TABLE IF NOT EXISTS phien_dang_nhap (
            ma_bam TEXT PRIMARY KEY,
            nguoi_dung_id INTEGER NOT NULL REFERENCES nguoi_dung(id) ON DELETE CASCADE,
            het_han TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS cai_dat_he_thong (
            khoa TEXT PRIMARY KEY,
            gia_tri TEXT NOT NULL DEFAULT ''
        );
    """)

    # Lưu thay đổi vào file rồi đóng kết nối
    if can_dien_gia_von:
        from nghiep_vu.gia_von import dien_gia_von_hoa_don_cu
        dien_gia_von_hoa_don_cu(ket_noi)
    # Ảnh hàng hóa để ở bảng riêng cho việc đọc danh sách sản phẩm không bị nặng
    ket_noi.execute("CREATE TABLE IF NOT EXISTS hinh_san_pham (san_pham_id INTEGER PRIMARY KEY, du_lieu BLOB NOT NULL)")
    ket_noi.commit()
    ket_noi.close()
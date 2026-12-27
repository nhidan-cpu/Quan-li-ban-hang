# Phân quyền theo vai trò: mỗi vai trò có mức quyền cho từng nhóm chức năng.
# Mức quyền: 0 = không vào được, 1 = chỉ xem (GET), 2 = xem và thêm/sửa/hủy. Riêng XÓA (DELETE) chỉ Admin.
# Bảng này được kiểm tra ở máy chủ cho mọi yêu cầu (xem main.py), menu chỉ ẩn thêm cho gọn.

VAI_TRO = {
    "admin": "Admin (chủ)",
    "ke_toan": "Kế toán",
    "ban_hang": "Nhân viên bán hàng",
    "thu_kho": "Thủ kho",
}

# Nhóm chức năng -> tên hiển thị
NHOM_CHUC_NANG = {
    "hang_hoa": "Hàng hóa, bảng giá", "doi_tac": "Đối tác", "kho": "Kho, kiểm kê", "nhap": "Phiếu nhập",
    "ban": "Phiếu bán", "tra_hang": "Trả hàng", "phieu_thu": "Phiếu thu", "phieu_chi": "Phiếu chi",
    "cong_no": "Công nợ", "tong_quan": "Tổng quan (dashboard)", "danh_sach": "Danh sách phiếu", "bao_cao": "Báo cáo", "cai_dat": "Cài đặt, người dùng, sao lưu",
}

MUC_QUYEN = {
    "admin":    {k: 2 for k in NHOM_CHUC_NANG},
    "ke_toan":  {"hang_hoa": 1, "doi_tac": 2, "kho": 1, "nhap": 2, "ban": 2, "tra_hang": 2, "phieu_thu": 2, "phieu_chi": 2,
                 "cong_no": 2, "tong_quan": 1, "danh_sach": 2, "bao_cao": 1, "cai_dat": 0},
    "ban_hang": {"hang_hoa": 1, "doi_tac": 2, "kho": 1, "nhap": 0, "ban": 2, "tra_hang": 2, "phieu_thu": 2, "phieu_chi": 0,
                 "cong_no": 0, "tong_quan": 0, "danh_sach": 1, "bao_cao": 0, "cai_dat": 0},
    "thu_kho":  {"hang_hoa": 2, "doi_tac": 1, "kho": 2, "nhap": 2, "ban": 0, "tra_hang": 2, "phieu_thu": 0, "phieu_chi": 0,
                 "cong_no": 0, "tong_quan": 0, "danh_sach": 1, "bao_cao": 1, "cai_dat": 0},
}

# Báo cáo mỗi vai trò được xem (Admin và Kế toán xem được giá vốn, lợi nhuận)
BAO_CAO_DUOC_XEM = {
    "admin": ["ban-hang", "nhap-hang", "loi-nhuan", "don-hang", "ton-kho", "so-quy", "cong-no"],
    "ke_toan": ["ban-hang", "nhap-hang", "loi-nhuan", "don-hang", "ton-kho", "so-quy", "cong-no"],
    "ban_hang": [],
    "thu_kho": ["ton-kho"],
}

# Loại phiếu trả hàng mỗi vai trò được vào: da_ban (khách trả hàng) / da_nhap (trả hàng cho nhà cung cấp)
LOAI_TRA_HANG_DUOC_VAO = {
    "admin": ["da_ban", "da_nhap"], "ke_toan": ["da_ban", "da_nhap"], "ban_hang": ["da_ban"], "thu_kho": ["da_nhap"],
}

# Đường dẫn -> nhóm chức năng. Khớp theo tiền tố đầy đủ ("/kho" khớp "/kho" và "/kho/3", không khớp "/khoa").
CAC_TRANG = [
    ("/trang/bang-gia", "hang_hoa"), ("/trang/dinh-muc-gia", "hang_hoa"), ("/trang/doi-tac", "doi_tac"),
    ("/trang/phieu-nhap", "nhap"), ("/trang/phieu-ban", "ban"), ("/trang/tra-hang", "tra_hang"),
    ("/trang/thu-chi", "phieu_chi"), ("/trang/cong-no", "cong_no"), ("/trang/kho", "kho"), ("/trang/kiem-ke", "kho"),
    ("/trang/danh-sach-phieu", "danh_sach"), ("/trang/tong-quan", "tong_quan"), ("/trang/bao-cao", "bao_cao"), ("/trang/cai-dat", "cai_dat"),
]
CAC_API = [
    ("/hang-hoa", "hang_hoa"), ("/bang-gia", "hang_hoa"), ("/dinh-muc-gia", "hang_hoa"), ("/gia-von", "hang_hoa"),
    ("/doi-tac", "doi_tac"), ("/kho", "kho"), ("/kiem-ke", "kho"), ("/the-kho", "kho"), ("/ton-kho", "kho"),
    ("/phieu-nhap", "nhap"), ("/phieu-ban", "ban"), ("/ban-hang", "ban"), ("/tra-hang", "tra_hang"),
    ("/phieu-thu", "phieu_thu"), ("/phieu-chi", "phieu_chi"), ("/cong-no", "cong_no"), ("/danh-sach-phieu", "danh_sach"),
    ("/tong-quan", "tong_quan"), ("/bao-cao", "bao_cao"), ("/sao-luu", "cai_dat"), ("/cai-dat", "cai_dat"), ("/nguoi-dung", "cai_dat"),
]


def _khop(duong_dan, tien_to):
    return duong_dan == tien_to or duong_dan.startswith(tien_to + "/")


def nhom_cua(duong_dan):
    """Nhóm chức năng của một đường dẫn; None nếu không thuộc nhóm nào (chỉ cần đăng nhập)."""
    if duong_dan == "/":
        return "hang_hoa"
    if _khop(duong_dan, "/nguoi-dung/toi"):    # thông tin và đổi mật khẩu của chính mình: ai đăng nhập cũng dùng được
        return None
    for tien_to, nhom in CAC_TRANG + CAC_API:
        if _khop(duong_dan, tien_to):
            return nhom
    return None


def kiem_tra(vai_tro, phuong_thuc, duong_dan, tham_so=None):
    """Trả về (được phép?, lý do nếu bị chặn). tham_so: các tham số sau dấu ? của đường dẫn (nếu có)."""
    tham_so = tham_so or {}
    nhom = nhom_cua(duong_dan)
    if nhom is None:
        return True, ""
    muc = MUC_QUYEN.get(vai_tro, {}).get(nhom, 0)
    if muc == 0:
        return False, f"Vai trò {VAI_TRO.get(vai_tro, vai_tro)} không có quyền vào mục \"{NHOM_CHUC_NANG[nhom]}\"."
    phuong_thuc = phuong_thuc.upper()
    # Riêng phiếu thu / phiếu chi: DELETE lần đầu là HỦY phiếu (người lập được làm); lần hai mới là xóa (chỉ Admin) - phần này do quyen_phieu kiểm tra
    la_huy_thu_chi = duong_dan.startswith(("/phieu-thu/", "/phieu-chi/"))
    if phuong_thuc == "DELETE" and vai_tro != "admin" and not la_huy_thu_chi:
        return False, "Chỉ Admin được xóa."
    if phuong_thuc not in ("GET", "HEAD", "OPTIONS") and muc < 2:
        return False, f"Vai trò {VAI_TRO.get(vai_tro, vai_tro)} chỉ được xem mục \"{NHOM_CHUC_NANG[nhom]}\"."
    if _khop(duong_dan, "/bao-cao"):
        loai = duong_dan.split("/")[2] if duong_dan.count("/") >= 2 else ""
        if loai and loai not in BAO_CAO_DUOC_XEM.get(vai_tro, []):
            return False, "Bạn không có quyền xem báo cáo này."
    if duong_dan == "/trang/bao-cao" and (tham_so.get("loai") or "ban-hang") not in BAO_CAO_DUOC_XEM.get(vai_tro, []):
        return False, "Bạn không có quyền xem báo cáo này."
    # Trả hàng: mỗi vai trò chỉ vào đúng loại của mình (trang, danh sách, tìm hóa đơn/sản phẩm, xem hóa đơn)
    loai_tra_hang = None
    if duong_dan == "/trang/tra-hang":
        loai_tra_hang = "da_nhap" if tham_so.get("loai") == "da_nhap" else "da_ban"
    elif duong_dan in ("/tra-hang", "/tra-hang/hoa-don", "/tra-hang/san-pham") and tham_so.get("loai"):
        loai_tra_hang = tham_so["loai"]
    elif duong_dan.startswith("/tra-hang/hoa-don/"):
        loai_tra_hang = duong_dan.split("/")[3]
    if loai_tra_hang is not None and loai_tra_hang not in LOAI_TRA_HANG_DUOC_VAO.get(vai_tro, []):
        return False, "Bạn không có quyền với loại phiếu trả hàng này."
    return True, ""


def cac_trang_duoc_phep(vai_tro):
    """Danh sách đường dẫn trang mà vai trò vào được (để menu ẩn bớt mục không dùng được)."""
    ket_qua = ["/"] if MUC_QUYEN.get(vai_tro, {}).get("hang_hoa", 0) > 0 else []
    for tien_to, nhom in CAC_TRANG:
        if MUC_QUYEN.get(vai_tro, {}).get(nhom, 0) > 0:
            ket_qua.append(tien_to)
    return ket_qua

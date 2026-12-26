# Cài đặt hệ thống: thông tin cửa hàng và các nút bật/tắt. Lưu trong bảng cai_dat_he_thong (khóa -> giá trị chữ).
from nghiep_vu.co_so_du_lieu import mo_ket_noi

MAU_IN_HOP_LE = ("a4", "a5-dung", "a5-ngang", "nhiet80", "nhiet58")

# Khóa -> (kiểu, giá trị mặc định)
CAC_MUC = {
    "ten_cua_hang": ("chu", ""),
    "dia_chi": ("chu", ""),
    "so_dien_thoai": ("chu", ""),
    "ma_so_thue": ("chu", ""),
    "email": ("chu", ""),
    # Mẫu in phiếu bán dùng cho mọi lần in: a4 | a5-dung | a5-ngang (mẫu lớn) hoặc nhiet80 | nhiet58 (mẫu nhỏ máy in nhiệt)
    "mau_in": ("chon", "a4"),
    "nvbh_sua_gia": ("bat_tat", False),        # Cho phép nhân viên bán hàng sửa giá khi bán
    "nvbh_chiet_khau": ("bat_tat", False),     # Cho phép nhân viên bán hàng nhập chiết khấu / giảm giá khi bán
}


def doc_tat_ca():
    ket_noi = mo_ket_noi()
    luu = {d["khoa"]: d["gia_tri"] for d in ket_noi.execute("SELECT khoa, gia_tri FROM cai_dat_he_thong")}
    ket_noi.close()
    ket_qua = {}
    for khoa, (kieu, mac_dinh) in CAC_MUC.items():
        if khoa not in luu:
            ket_qua[khoa] = mac_dinh
        else:
            ket_qua[khoa] = (luu[khoa] == "1") if kieu == "bat_tat" else luu[khoa]
    return ket_qua


def luu(du_lieu):
    """Lưu các mục có trong du_lieu (mục lạ bị bỏ qua)."""
    ket_noi = mo_ket_noi()
    try:
        for khoa, gia_tri in du_lieu.items():
            if khoa not in CAC_MUC:
                continue
            kieu = CAC_MUC[khoa][0]
            if kieu == "bat_tat":
                chu = "1" if gia_tri in (True, 1, "1", "true") else "0"
            elif khoa == "mau_in":
                if gia_tri not in MAU_IN_HOP_LE:
                    raise ValueError("Mẫu in không hợp lệ.")
                chu = gia_tri
            else:
                chu = str(gia_tri or "").strip()
                if len(chu) > 300:
                    raise ValueError("Nội dung quá dài (tối đa 300 ký tự).")
            ket_noi.execute(
                "INSERT INTO cai_dat_he_thong (khoa, gia_tri) VALUES (?, ?) ON CONFLICT(khoa) DO UPDATE SET gia_tri = excluded.gia_tri",
                (khoa, chu))
        ket_noi.commit()
    finally:
        ket_noi.close()

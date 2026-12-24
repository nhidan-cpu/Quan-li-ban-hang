"""Tồn kho. Tồn không lưu thành một số riêng mà được tính từ các phiếu, nên không bao giờ lệch.
Tồn = tổng nhập (phiếu nhập Hoàn thành) trừ tổng bán (phiếu bán Hoàn thành), theo đơn vị chính.
Phiếu trả hàng (khách trả: cộng, trả nhà cung cấp: trừ) cũng tính. Phiếu Đặt hàng hoặc Đã hủy không ảnh hưởng tồn; mở lại phiếu Hoàn thành thì tồn tự trả về. Bán nhiều hơn tồn thì tồn âm
(đang cho phép; sau này sẽ có tùy chọn chặn trong phần Cài đặt).
Mỗi phiếu thuộc một kho; truyền kho_id để chỉ tính tồn của kho đó, không truyền thì tính tất cả các kho."""


def tinh_ton_kho(ket_noi, kho_id=None):
    """Trả về dict {id sản phẩm: số lượng tồn tính theo đơn vị chính}.
    Chỉ tính các phiếu đang ở trạng thái hoàn thành (nhập cộng, bán trừ). kho_id: chỉ tính phiếu của kho này
    (None là mọi kho). Sản phẩm chưa có phiếu hoàn thành nào thì không có trong dict."""
    ton = {}
    cac_dong = ket_noi.execute(
        """SELECT chi_tiet_phieu_nhap.san_pham_id,
                  SUM(chi_tiet_phieu_nhap.so_luong * chi_tiet_phieu_nhap.he_so_quy_doi) AS ton
           FROM chi_tiet_phieu_nhap
           JOIN phieu_nhap ON phieu_nhap.id = chi_tiet_phieu_nhap.phieu_nhap_id
           WHERE phieu_nhap.trang_thai = 'hoan_thanh'
             AND (? IS NULL OR phieu_nhap.kho_id = ?)
           GROUP BY chi_tiet_phieu_nhap.san_pham_id""",
        (kho_id, kho_id),
    ).fetchall()
    for dong in cac_dong:
        ton[dong["san_pham_id"]] = dong["ton"]

    # Phần bán: số lượng x hệ số quy đổi của dòng đã chụp lúc bán; kho lấy theo dòng, không có thì theo phiếu
    cac_dong_ban = ket_noi.execute(
        """SELECT c.san_pham_id, SUM(c.so_luong * c.he_so_quy_doi) AS ban
           FROM chi_tiet_phieu_ban c
           JOIN phieu_ban p ON p.id = c.phieu_ban_id
           WHERE p.trang_thai = 'hoan_thanh'
             AND (? IS NULL OR COALESCE(c.kho_id, p.kho_id) = ?)
           GROUP BY c.san_pham_id""",
        (kho_id, kho_id),
    ).fetchall()
    for dong in cac_dong_ban:
        ton[dong["san_pham_id"]] = ton.get(dong["san_pham_id"], 0) - dong["ban"]

    # Phiếu trả hàng còn hiệu lực: trả hàng đã bán (khách trả) làm tồn tăng, trả hàng đã nhập (trả nhà cung cấp) làm tồn giảm.
    # Kho lấy theo dòng, không có thì theo phiếu.
    for dong in ket_noi.execute(
        """SELECT c.san_pham_id, t.loai, SUM(c.so_luong * c.he_so_quy_doi) AS so
           FROM chi_tiet_phieu_tra_hang c JOIN phieu_tra_hang t ON t.id = c.phieu_tra_hang_id
           WHERE t.trang_thai = 'hoan_thanh' AND (? IS NULL OR COALESCE(c.kho_id, t.kho_id) = ?)
           GROUP BY c.san_pham_id, t.loai""",
        (kho_id, kho_id),
    ):
        dau = 1 if dong["loai"] == "da_ban" else -1
        ton[dong["san_pham_id"]] = ton.get(dong["san_pham_id"], 0) + dau * dong["so"]

    # Phiếu kiểm kê đã cân bằng kho: cộng chênh lệch (thực tế - sổ sách) để tồn bằng đúng số đếm được
    for dong in ket_noi.execute(
        """SELECT c.san_pham_id, SUM(c.chenh_lech) AS lech
           FROM chi_tiet_phieu_kiem_ke c JOIN phieu_kiem_ke k ON k.id = c.phieu_kiem_ke_id
           WHERE k.trang_thai = 'da_can_bang' AND (? IS NULL OR k.kho_id = ?)
           GROUP BY c.san_pham_id""",
        (kho_id, kho_id),
    ):
        ton[dong["san_pham_id"]] = ton.get(dong["san_pham_id"], 0) + dong["lech"]

    # round(..., 6) bỏ sai số rất nhỏ của số thập phân
    return {san_pham_id: round(so, 6) for san_pham_id, so in ton.items()}


def ton_cua_san_pham(ket_noi, san_pham_id, kho_id=None):
    """Số lượng tồn (theo đơn vị chính) của một sản phẩm; chưa có phiếu hoàn thành thì là 0."""
    return tinh_ton_kho(ket_noi, kho_id).get(san_pham_id, 0)

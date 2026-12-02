"""Tồn kho. Tồn không lưu thành một số riêng mà được tính từ các phiếu, nên không bao giờ lệch.
Hiện tại chỉ có phiếu nhập; khi làm bán hàng sẽ trừ thêm phần xuất ở file này."""


def tinh_ton_kho(ket_noi):
    """Trả về dict {id sản phẩm: số lượng tồn tính theo đơn vị chính}.
    Chỉ tính các phiếu nhập đang ở trạng thái hoàn thành.
    Sản phẩm chưa có phiếu hoàn thành nào thì không có trong dict."""
    cac_dong = ket_noi.execute(
        """SELECT chi_tiet_phieu_nhap.san_pham_id,
                  SUM(chi_tiet_phieu_nhap.so_luong * chi_tiet_phieu_nhap.he_so_quy_doi) AS ton
           FROM chi_tiet_phieu_nhap
           JOIN phieu_nhap ON phieu_nhap.id = chi_tiet_phieu_nhap.phieu_nhap_id
           WHERE phieu_nhap.trang_thai = 'hoan_thanh'
           GROUP BY chi_tiet_phieu_nhap.san_pham_id"""
    ).fetchall()
    # round(..., 6) bỏ sai số rất nhỏ của số thập phân
    return {dong["san_pham_id"]: round(dong["ton"], 6) for dong in cac_dong}


def ton_cua_san_pham(ket_noi, san_pham_id):
    """Số lượng tồn (theo đơn vị chính) của một sản phẩm; chưa có phiếu hoàn thành thì là 0."""
    return tinh_ton_kho(ket_noi).get(san_pham_id, 0)
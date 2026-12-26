"""Chứng từ phát sinh từ một phiếu gốc (phiếu nhập hoặc phiếu bán): phiếu chi / phiếu thu và phiếu trả hàng.
Dùng để (1) hỏi lại khi xóa phiếu gốc mà còn chứng từ thu/chi, (2) hiện danh sách chứng từ ở chân form phiếu."""


class CanXacNhan(ValueError):
    """Phiếu gốc còn chứng từ thu/chi nên phải được người dùng đồng ý xóa kèm (API trả 409)."""


# phiếu gốc -> (bảng chứng từ thu/chi, cột liên kết, loại hiển thị, chữ "thu"/"chi", bảng cột liên kết trong phiếu trả hàng)
_CAU_HINH = {
    "phieu_nhap": ("phieu_chi", "phieu_nhap_id", "phieu_chi", "chi"),
    "phieu_ban": ("phieu_thu", "phieu_ban_id", "phieu_thu", "thu"),
}


def liet_ke(ket_noi, bang_goc, goc_id):
    """Các chứng từ chưa bị xóa của phiếu gốc, cũ trước mới sau. Mỗi chứng từ: loai (phieu_chi | phieu_thu | tra_hang), id, ma_phieu,
    ngay_gio, trang_thai, gia_tri (None với trả hàng)."""
    bang, cot, loai, _ = _CAU_HINH[bang_goc]
    ket_qua = [
        {"loai": loai, "id": d["id"], "ma_phieu": d["ma_phieu"], "ngay_gio": d["ngay_gio"], "trang_thai": d["trang_thai"], "gia_tri": d["gia_tri"]}
        for d in ket_noi.execute(f"SELECT id, ma_phieu, ngay_gio, trang_thai, gia_tri FROM {bang} WHERE {cot} = ? AND da_xoa = 0", (goc_id,))
    ]
    ket_qua += [
        {"loai": "tra_hang", "id": d["id"], "ma_phieu": d["ma_phieu"], "ngay_gio": d["ngay_gio"], "trang_thai": d["trang_thai"], "gia_tri": None}
        for d in ket_noi.execute(f"SELECT id, ma_phieu, ngay_gio, trang_thai FROM phieu_tra_hang WHERE {cot} = ?", (goc_id,))
    ]
    return sorted(ket_qua, key=lambda x: (x["ngay_gio"], x["id"]))


def chu_thu_chi(bang_goc):
    return _CAU_HINH[bang_goc][3]


def xoa_kem_chung_tu(ket_noi, bang_goc, goc_id, ma_goc, dong_y):
    """Gọi khi xóa phiếu gốc (trong cùng giao dịch). Còn chứng từ thu/chi mà chưa được đồng ý thì báo CanXacNhan;
    được đồng ý thì xóa mềm luôn các chứng từ đó. Phiếu bán: phiếu thu còn hiệu lực cũng xóa kèm.
    Phiếu nhập: phiếu chi còn hiệu lực thì không xóa kèm."""
    bang, cot, _, chu = _CAU_HINH[bang_goc]
    con = ket_noi.execute(f"SELECT ma_phieu, trang_thai FROM {bang} WHERE {cot} = ? AND da_xoa = 0", (goc_id,)).fetchall()
    if not con:
        return 0
    if bang_goc != "phieu_ban" and any(d["trang_thai"] == "hoan_thanh" for d in con):
        raise ValueError(f"Phiếu {ma_goc} còn phiếu {chu} đang hiệu lực ({', '.join(d['ma_phieu'] for d in con if d['trang_thai'] == 'hoan_thanh')}). Hãy hủy chứng từ đó trước.")
    if not dong_y:
        raise CanXacNhan(f"{ma_goc} đã phát sinh chứng từ liên quan {chu}, bạn có muốn xóa không?")
    ket_noi.execute(f"UPDATE {bang} SET trang_thai = 'da_huy', da_xoa = 1 WHERE {cot} = ?", (goc_id,))
    return len(con)

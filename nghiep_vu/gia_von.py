"""Giá vốn bình quân và gợi ý nhập gần nhất.
Cả hai đều được TÍNH LẠI từ các phiếu nhập đã hoàn thành mỗi khi cần (không lưu thành số riêng),
nên mở lại hay sửa phiếu thì kết quả tự đúng, giống tồn kho."""

# Hàm đọc đầy đủ một phiếu nhập (viết ở file phieu_nhap.py)
from nghiep_vu.phieu_nhap import doc_phieu


def doc_cac_phieu_hoan_thanh(ket_noi, kho_id=None):
    """Đọc đầy đủ các phiếu nhập đã hoàn thành, xếp theo thứ tự hoàn thành (cũ trước, mới sau).
    kho_id: chỉ lấy phiếu của kho này (None là mọi kho).
    Trả về list các cặp (phiếu, ngày giờ hoàn thành)."""
    cac_dong = ket_noi.execute(
        """SELECT id, ngay_gio_hoan_thanh FROM phieu_nhap
           WHERE trang_thai = 'hoan_thanh' AND (? IS NULL OR kho_id = ?)
           ORDER BY ngay_gio_hoan_thanh, id""",
        (kho_id, kho_id),
    ).fetchall()
    return [(doc_phieu(ket_noi, dong["id"]), dong["ngay_gio_hoan_thanh"]) for dong in cac_dong]


def tinh_gia_tri_nhap(ket_noi, kho_id=None):
    """Trả về cặp dict (tổng giá trị nhập, tổng số lượng nhập theo đơn vị chính), mỗi dict theo id sản phẩm,
    cộng từ các phiếu nhập hoàn thành (của kho kho_id, hoặc mọi kho nếu None).
    Giá trị là giá sau chiết khấu dòng và sau khi chia chiết khấu tổng của phiếu vào từng dòng.
    Dùng chung cho giá vốn bình quân và giá trị tồn kho."""
    tong_gia_tri = {}
    tong_so_luong = {}

    for phieu, _ in doc_cac_phieu_hoan_thanh(ket_noi, kho_id):
        # Chiết khấu tổng của phiếu chia theo tỷ lệ vào từng dòng: dòng nào chiếm bao nhiêu phần
        # tiền hàng thì chịu bấy nhiêu phần chiết khấu. ti_le_con_lai là phần giá trị còn lại (0.9 = giảm 10%).
        cong_tien_hang = phieu.cong_tien_hang()
        if cong_tien_hang > 0:
            ti_le_con_lai = 1 - phieu.chiet_khau_tong() / cong_tien_hang
        else:
            ti_le_con_lai = 1

        for dong in phieu.cac_dong:
            gia_tri = dong.thanh_tien() * ti_le_con_lai
            so_luong = dong.so_luong_chinh()
            san_pham_id = dong.san_pham_id
            tong_gia_tri[san_pham_id] = tong_gia_tri.get(san_pham_id, 0) + gia_tri
            tong_so_luong[san_pham_id] = tong_so_luong.get(san_pham_id, 0) + so_luong

    # Hàng đã trả lại nhà cung cấp (phiếu trả hàng đã nhập còn hiệu lực): trừ cả số lượng và giá trị theo giá trả,
    # nên giá vốn bình quân chỉ còn tính trên phần hàng giữ lại.
    for dong in ket_noi.execute(
        """SELECT c.san_pham_id, SUM(c.so_luong * c.he_so_quy_doi) AS so, SUM(c.thanh_tien) AS tien
           FROM chi_tiet_phieu_tra_hang c JOIN phieu_tra_hang t ON t.id = c.phieu_tra_hang_id
           WHERE t.loai = 'da_nhap' AND t.trang_thai = 'hoan_thanh'
             AND (? IS NULL OR COALESCE(c.kho_id, t.kho_id) = ?)
           GROUP BY c.san_pham_id""",
        (kho_id, kho_id),
    ):
        san_pham_id = dong["san_pham_id"]
        tong_gia_tri[san_pham_id] = tong_gia_tri.get(san_pham_id, 0) - dong["tien"]
        tong_so_luong[san_pham_id] = tong_so_luong.get(san_pham_id, 0) - dong["so"]

    return tong_gia_tri, tong_so_luong


def tinh_gia_von(ket_noi, kho_id=None):
    """Trả về dict {id sản phẩm: giá vốn bình quân tính cho 1 đơn vị chính}.
    Giá vốn = tổng giá trị nhập / tổng số lượng nhập (theo đơn vị chính) của các phiếu hoàn thành.
    kho_id: chỉ tính trong kho này (None là mọi kho).
    Hiện chưa có bán hàng nên tồn chỉ tăng; khi làm bán hàng sẽ tính theo thứ tự thời gian.
    Sản phẩm chưa có phiếu hoàn thành nào thì không có trong kết quả."""
    tong_gia_tri, tong_so_luong = tinh_gia_tri_nhap(ket_noi, kho_id)
    return {
        san_pham_id: tong_gia_tri[san_pham_id] / so_luong
        for san_pham_id, so_luong in tong_so_luong.items()
        if so_luong > 0
    }


def tinh_gia_von_kho(ket_noi, kho_id):
    """Giá vốn của các sản phẩm TRONG MỘT KHO (tính cho 1 đơn vị chính): {id sản phẩm: giá vốn}.
    Còn tồn thì là giá vốn bình quân = tổng giá trị nhập / tổng số lượng nhập của kho đó (bình quân gia quyền
    các lô nhập; bán hàng chỉ trừ số lượng, không làm đổi giá vốn bình quân - đúng số ở form chi tiết kho).
    Hết tồn (số lượng tồn <= 0) thì giữ giá vốn của lần nhập gần nhất vào kho đó.
    Sản phẩm chưa từng nhập vào kho này thì không có trong kết quả."""
    # Import ở đây để tránh vòng lặp import giữa các file
    from nghiep_vu.ton_kho import tinh_ton_kho
    ton = tinh_ton_kho(ket_noi, kho_id)
    gia_tri, so_luong_nhap = tinh_gia_tri_nhap(ket_noi, kho_id)
    gan_nhat = goi_y_nhap_gan_nhat(ket_noi, kho_id)

    ket_qua = {}
    for san_pham_id in so_luong_nhap:
        so_luong_ton = ton.get(san_pham_id, 0)
        if so_luong_ton > 0 and so_luong_nhap[san_pham_id] > 0:
            ket_qua[san_pham_id] = gia_tri[san_pham_id] / so_luong_nhap[san_pham_id]
        elif san_pham_id in gan_nhat:
            ket_qua[san_pham_id] = gan_nhat[san_pham_id]["gia_sau_chiet_khau"]
    return ket_qua


def dinh_dang_so(so):
    """Số kiểu Việt Nam: dấu chấm ngăn cách hàng nghìn, dấu phẩy ngăn phần thập phân, tối đa 2 số lẻ."""
    if abs(so - round(so)) < 0.005:
        chuoi = f"{round(so):,}"
    else:
        chuoi = f"{so:,.2f}"
    # Python dùng dấu phẩy cho hàng nghìn và dấu chấm cho phần lẻ, đổi ngược lại cho đúng kiểu Việt Nam
    return chuoi.replace(",", "#").replace(".", ",").replace("#", ".")


def goi_y_nhap_gan_nhat(ket_noi, kho_id=None):
    """Trả về dict {id sản phẩm: thông tin lần nhập gần nhất}, lấy từ phiếu hoàn thành mới nhất có sản phẩm đó.
    Mỗi thông tin gồm: nhà cung cấp, ngày hoàn thành, kiểu (chiết khấu hoặc chia thẳng),
    giá trước và sau chiết khấu tính cho 1 đơn vị chính, và một câu mô tả sẵn (mo_ta) để hiện lên màn hình.
    kho_id: chỉ xét các phiếu nhập vào kho này (None là mọi kho)."""
    don_vi_chinh = {
        dong["id"]: dong["don_vi_tinh_chinh"]
        for dong in ket_noi.execute("SELECT id, don_vi_tinh_chinh FROM san_pham")
    }

    goi_y = {}
    # Duyệt từ phiếu cũ đến phiếu mới: phiếu mới ghi đè phiếu cũ, nên cuối cùng còn lại lần gần nhất
    for phieu, ngay_gio in doc_cac_phieu_hoan_thanh(ket_noi, kho_id):
        # Đổi "2026-12-02 09:00:00" thành "02/12/2026"
        nam, thang, ngay = ngay_gio.split(" ")[0].split("-")
        ngay_hien_thi = f"{ngay}/{thang}/{nam}"

        for dong in phieu.cac_dong:
            gia_truoc = dong.don_gia / dong.he_so_quy_doi    # giá trước chiết khấu, 1 đơn vị chính
            gia_sau = dong.don_gia_chinh()                   # giá sau chiết khấu, 1 đơn vị chính
            dvt = don_vi_chinh[dong.san_pham_id]
            if dong.chiet_khau_phan_tram > 0:
                kieu = "chiet_khau"
                mo_ta_gia = (f"chiết khấu {dinh_dang_so(dong.chiet_khau_phan_tram)}%: "
                             f"{dinh_dang_so(gia_truoc)} → {dinh_dang_so(gia_sau)}/{dvt}")
            else:
                kieu = "chia_thang"
                mo_ta_gia = f"chia thẳng {dinh_dang_so(gia_sau)}/{dvt}"

            goi_y[dong.san_pham_id] = {
                "ma_phieu": phieu.ma_phieu,
                "ten_nha_cung_cap": phieu.ten_nha_cung_cap,
                "ngay_hoan_thanh": ngay_hien_thi,
                "kieu": kieu,
                "gia_truoc_chiet_khau": gia_truoc,
                "chiet_khau_phan_tram": dong.chiet_khau_phan_tram,
                "gia_sau_chiet_khau": gia_sau,
                "mo_ta": f"{phieu.ten_nha_cung_cap} · {ngay_hien_thi} · {mo_ta_gia}",
            }
    return goi_y
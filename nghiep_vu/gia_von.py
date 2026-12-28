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


def binh_quan_di_dong(ket_noi, kho_id=None, gia_luc_ban=None):
    """Giá vốn bình quân di động của 1 đơn vị chính: {id sản phẩm: giá}. Chạy lại lịch sử theo thời gian:
    chỉ lần nhập (và trả nhà cung cấp) mới đổi giá; bán, khách trả, kiểm kê chỉ đổi số lượng.
    Nhập khi tồn <= 0 thì giá vốn là giá của lần nhập đó.
    gia_luc_ban: nếu truyền dict thì ghi thêm giá tại từng lần bán {(id phiếu bán, id sản phẩm): giá}."""
    su_kien = []    # (thời điểm, thứ tự khi trùng giờ, loại, sản phẩm, số lượng, tiền, id phiếu bán)
    for phieu, ngay_gio in doc_cac_phieu_hoan_thanh(ket_noi, kho_id):
        cong = phieu.cong_tien_hang()
        ti_le = 1 - phieu.chiet_khau_tong() / cong if cong > 0 else 1
        for d in phieu.cac_dong:
            su_kien.append((ngay_gio, 0, "nhap", d.san_pham_id, d.so_luong_chinh(), d.thanh_tien() * ti_le, d.don_gia_chinh()))
    for r in ket_noi.execute(
            """SELECT t.ngay_gio, t.loai, c.san_pham_id, c.so_luong * c.he_so_quy_doi AS so, c.thanh_tien
               FROM chi_tiet_phieu_tra_hang c JOIN phieu_tra_hang t ON t.id = c.phieu_tra_hang_id
               WHERE t.trang_thai = 'hoan_thanh' AND (? IS NULL OR COALESCE(c.kho_id, t.kho_id) = ?)""", (kho_id, kho_id)):
        loai = "khach_tra" if r["loai"] == "da_ban" else "tra_ncc"
        su_kien.append((r["ngay_gio"], 2, loai, r["san_pham_id"], r["so"], r["thanh_tien"], None))
    for r in ket_noi.execute(
            """SELECT COALESCE(p.ngay_gio_hoan_thanh, p.ngay_gio) AS ngay_gio, p.id, c.san_pham_id, c.so_luong * c.he_so_quy_doi AS so
               FROM chi_tiet_phieu_ban c JOIN phieu_ban p ON p.id = c.phieu_ban_id
               WHERE p.trang_thai = 'hoan_thanh' AND (? IS NULL OR COALESCE(c.kho_id, p.kho_id) = ?)""", (kho_id, kho_id)):
        su_kien.append((r["ngay_gio"], 1, "ban", r["san_pham_id"], r["so"], 0, r["id"]))
    for r in ket_noi.execute(
            """SELECT k.ngay_gio_can_bang AS ngay_gio, c.san_pham_id, c.chenh_lech FROM chi_tiet_phieu_kiem_ke c
               JOIN phieu_kiem_ke k ON k.id = c.phieu_kiem_ke_id
               WHERE k.trang_thai = 'da_can_bang' AND (? IS NULL OR k.kho_id = ?)""", (kho_id, kho_id)):
        su_kien.append((r["ngay_gio"], 3, "kiem_ke", r["san_pham_id"], r["chenh_lech"], 0, None))

    ton, gia, cuoi = {}, {}, {}    # cuoi: giá nhập gần nhất, dùng khi hết tồn
    for _, _, loai, sp, so, tien, kem in sorted(su_kien, key=lambda e: (e[0], e[1])):
        cu = ton.get(sp, 0)
        if loai == "nhap":
            gia[sp] = (cu * gia[sp] + tien) / (cu + so) if cu > 0 and sp in gia else tien / so
            ton[sp] = cu + so
            cuoi[sp] = kem
        elif loai == "tra_ncc":
            if sp in gia and cu - so > 1e-9:
                gia[sp] = max(0, cu * gia[sp] - tien) / (cu - so)
            ton[sp] = cu - so
        elif loai == "ban":
            if gia_luc_ban is not None and sp in gia:
                gia_luc_ban[(kem, sp)] = gia[sp] if cu > 1e-9 else cuoi.get(sp, gia[sp])
            ton[sp] = cu - so
        else:       # khách trả, kiểm kê
            ton[sp] = cu + so
    from nghiep_vu.ton_kho import tinh_ton_kho      # import ở đây để tránh vòng lặp
    con = tinh_ton_kho(ket_noi, kho_id)
    for sp in gia:      # hết tồn: lấy giá nhập gần nhất
        if con.get(sp, 0) <= 1e-9 and sp in cuoi:
            gia[sp] = cuoi[sp]
    return gia


def tinh_gia_von(ket_noi, kho_id=None):
    """Giá vốn bình quân di động hiện tại (kho_id None: gộp mọi kho)."""
    return binh_quan_di_dong(ket_noi, kho_id)


def tinh_gia_von_kho(ket_noi, kho_id):
    """Giá vốn bình quân di động hiện tại trong một kho. Sản phẩm chưa từng nhập vào kho thì không có."""
    return binh_quan_di_dong(ket_noi, kho_id)


def khoa_gia_von(ket_noi, phieu_ban_id):
    """Khóa giá vốn cho các dòng chưa khóa của một phiếu bán Hoàn thành (dòng đã khóa giữ nguyên). Không commit."""
    dong = ket_noi.execute(
        """SELECT c.id, c.san_pham_id, COALESCE(c.kho_id, p.kho_id) AS kho FROM chi_tiet_phieu_ban c
           JOIN phieu_ban p ON p.id = c.phieu_ban_id
           WHERE p.id = ? AND p.trang_thai = 'hoan_thanh' AND c.gia_von IS NULL""", (phieu_ban_id,)).fetchall()
    cache = {}
    for d in dong:
        if d["kho"] not in cache:
            cache[d["kho"]] = binh_quan_di_dong(ket_noi, d["kho"])
        ket_noi.execute("UPDATE chi_tiet_phieu_ban SET gia_von = ? WHERE id = ?", (cache[d["kho"]].get(d["san_pham_id"]), d["id"]))


def dien_gia_von_hoa_don_cu(ket_noi):
    """Chạy một lần khi nâng cấp: điền giá vốn tại ngày bán cho hóa đơn cũ, đánh dấu là ước tính. Không commit."""
    for kho in ket_noi.execute("SELECT id FROM kho").fetchall():
        gia = {}
        binh_quan_di_dong(ket_noi, kho["id"], gia)
        for (phieu_id, sp), g in gia.items():
            ket_noi.execute(
                """UPDATE chi_tiet_phieu_ban SET gia_von = ?, gia_von_uoc_tinh = 1
                   WHERE phieu_ban_id = ? AND san_pham_id = ?
                     AND COALESCE(kho_id, (SELECT kho_id FROM phieu_ban WHERE id = phieu_ban_id)) = ?""",
                (g, phieu_id, sp, kho["id"]))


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
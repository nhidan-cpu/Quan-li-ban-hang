"""Bảng định mức giá: mỗi bảng dành riêng cho MỘT phân loại trong MỘT nhãn hàng.
Mỗi bảng có một danh sách công thức (các mức số lượng) và một danh sách sản phẩm.
Mỗi sản phẩm chỉ nằm trong một bảng định mức (khóa theo sản phẩm, cơ sở dữ liệu cũng tự chặn).
Bảng chỉ lưu công thức; giá cuối cùng sẽ được tính lúc bán, từ giá của bảng giá đang áp dụng."""
import math
from dataclasses import dataclass, field

# Dùng lại các hàm kiểm tra của bảng giá: danh sách phép tính hợp lệ, đọc số không âm, phiên làm việc
from nghiep_vu.bang_gia import PHEP_TINH_HOP_LE, doc_so_khong_am, phien_lam_viec


def chuan_hoa(chuoi):
    """Chữ thường và bỏ khoảng trắng thừa, để 'Nước xả COMFORT ' và 'nước xả comfort' được coi là một."""
    return " ".join((chuoi or "").split()).lower()


@dataclass
class CongThucDinhMuc:
    """Một mức của bảng định mức: khi mua từ so_luong (đơn vị chính) trở lên thì giá tính theo công thức
    (phep_tinh, kieu_so, gia_tri) trên giá hiện tại, ví dụ từ 6: trừ 500 (giá trị)."""
    so_luong: float
    phep_tinh: str      # 'cong', 'tru' hoặc 'nhan'
    kieu_so: str        # 'phan_tram' hoặc 'gia_tri' (phép nhân thì 'he_so')
    gia_tri: float

    def kiem_tra(self):
        """Làm sạch và kiểm tra một công thức. Sai thì báo lỗi."""
        # Quy tắc: số lượng áp dụng phải là số lớn hơn 0
        try:
            self.so_luong = float(self.so_luong)
        except (TypeError, ValueError):
            raise ValueError("Số lượng áp dụng phải là số.")
        if not math.isfinite(self.so_luong) or self.so_luong <= 0:
            raise ValueError("Số lượng áp dụng phải lớn hơn 0.")

        # Quy tắc về phép tính: giống form Tính giá của bảng giá
        if self.phep_tinh not in PHEP_TINH_HOP_LE:
            raise ValueError("Phép tính phải là cộng, trừ hoặc nhân.")
        if self.phep_tinh == "nhan":
            if self.kieu_so != "he_so":
                raise ValueError("Phép nhân chỉ nhập hệ số (ví dụ 0,95).")
        elif self.kieu_so not in ("phan_tram", "gia_tri"):
            raise ValueError("Phép cộng và trừ tính theo % hoặc giá trị.")
        self.gia_tri = doc_so_khong_am(self.gia_tri)
        if self.phep_tinh == "tru" and self.kieu_so == "phan_tram" and self.gia_tri > 100:
            raise ValueError("Giảm theo % tối đa là 100%.")


@dataclass
class DinhMucGia:
    """Một bảng định mức giá: dành riêng cho một phân loại trong một nhãn hàng, có nhiều công thức
    (nhiều mức số lượng) áp dụng cho các sản phẩm của bảng."""
    nhan_hang: str
    phan_loai: str
    # Danh sách các object CongThucDinhMuc
    cac_cong_thuc: list = field(default_factory=list)
    # id nội bộ của các sản phẩm được áp dụng định mức này
    san_pham_ids: list = field(default_factory=list)
    # id nội bộ trong cơ sở dữ liệu; là None khi chưa được lưu
    id: int = None

    def kiem_tra(self):
        """Làm sạch và kiểm tra dữ liệu nhập. Sai thì báo lỗi."""
        # Quy tắc: phải chọn nhãn hàng và phân loại
        self.nhan_hang = (self.nhan_hang or "").strip()
        self.phan_loai = (self.phan_loai or "").strip()
        if not self.nhan_hang:
            raise ValueError("Chưa chọn nhãn hàng.")
        if not self.phan_loai:
            raise ValueError("Chưa chọn phân loại trong nhãn hàng.")

        # Quy tắc: có ít nhất một công thức; mỗi công thức hợp lệ; mỗi mức số lượng chỉ có một công thức
        if not self.cac_cong_thuc:
            raise ValueError("Chưa có công thức định mức nào.")
        cac_so_luong = []
        for vi_tri, ct in enumerate(self.cac_cong_thuc, start=1):
            # Nhận cả dict (từ giao diện) lẫn object
            if not isinstance(ct, CongThucDinhMuc):
                ct = CongThucDinhMuc(**ct)
                self.cac_cong_thuc[vi_tri - 1] = ct
            try:
                ct.kiem_tra()
            except ValueError as loi:
                raise ValueError(f"Công thức {vi_tri}: {loi}")
            if ct.so_luong in cac_so_luong:
                raise ValueError(
                    f"Hai công thức cùng số lượng {ct.so_luong:g}: mỗi mức số lượng chỉ có một công thức."
                )
            cac_so_luong.append(ct.so_luong)

        # Quy tắc: phải chọn ít nhất một sản phẩm (bỏ id lặp)
        ids = []
        for san_pham_id in self.san_pham_ids:
            if san_pham_id not in ids:
                ids.append(san_pham_id)
        if not ids:
            raise ValueError("Chưa chọn sản phẩm nào.")
        self.san_pham_ids = ids


def chon_cong_thuc(cac_cong_thuc, so_luong):
    """Chọn công thức áp dụng khi mua so_luong (đơn vị chính): mức có số lượng lớn nhất mà không vượt quá
    số lượng mua (không cộng dồn các mức). Chưa đạt mức nào thì trả về None.
    cac_cong_thuc: danh sách dict giống doc_cac_dinh_muc trả về."""
    phu_hop = [ct for ct in cac_cong_thuc if ct["so_luong"] <= so_luong]
    return max(phu_hop, key=lambda ct: ct["so_luong"]) if phu_hop else None


def doc_ma_dau_tien(ket_noi):
    """Mã đầu tiên (mã dùng để hiển thị) của mọi sản phẩm: {id sản phẩm: mã}."""
    cac_ma = {}
    for dong in ket_noi.execute("SELECT san_pham_id, ma FROM ma_san_pham ORDER BY rowid"):
        cac_ma.setdefault(dong["san_pham_id"], dong["ma"])
    return cac_ma


def doc_cac_nhan_hang_phan_loai(ket_noi):
    """Danh sách các cặp (nhãn hàng, phân loại) đang có ở sản phẩm, để đổ vào hai ô chọn của form.
    Gộp các cách viết chỉ khác hoa thường hoặc khoảng trắng; sản phẩm thiếu nhãn hàng hoặc phân loại bị bỏ.
    Mỗi cặp ghi số sản phẩm; xếp theo nhãn hàng rồi phân loại."""
    cac_nhom = {}
    for dong in ket_noi.execute("SELECT nhan_hang, phan_loai FROM san_pham ORDER BY id"):
        nhan_hang = " ".join(dong["nhan_hang"].split())
        phan_loai = " ".join(dong["phan_loai"].split())
        if not nhan_hang or not phan_loai:
            continue
        khoa = (chuan_hoa(nhan_hang), chuan_hoa(phan_loai))
        # Cách viết hiện ra là cách viết của sản phẩm xuất hiện đầu tiên
        if khoa not in cac_nhom:
            cac_nhom[khoa] = {"nhan_hang": nhan_hang, "phan_loai": phan_loai, "so_san_pham": 0}
        cac_nhom[khoa]["so_san_pham"] += 1
    return sorted(cac_nhom.values(), key=lambda m: (m["nhan_hang"].lower(), m["phan_loai"].lower()))


def doc_san_pham_cua_phan_loai(ket_noi, nhan_hang, phan_loai):
    """Các sản phẩm thuộc một phân loại trong một nhãn hàng (không phân biệt hoa thường), xếp theo tên.
    Mỗi sản phẩm ghi bang_dinh_muc_id: bảng định mức đang chứa nó (None nếu chưa thuộc bảng nào)."""
    khoa = (chuan_hoa(nhan_hang), chuan_hoa(phan_loai))
    if not khoa[0] or not khoa[1]:
        return []
    cac_ma = doc_ma_dau_tien(ket_noi)
    trong_bang = {
        dong["san_pham_id"]: dong["bang_dinh_muc_id"]
        for dong in ket_noi.execute("SELECT san_pham_id, bang_dinh_muc_id FROM bang_dinh_muc_san_pham")
    }
    ket_qua = []
    for sp in ket_noi.execute(
        "SELECT id, ten_san_pham, don_vi_tinh_chinh, dang_ban, nhan_hang, phan_loai FROM san_pham"
    ):
        if (chuan_hoa(sp["nhan_hang"]), chuan_hoa(sp["phan_loai"])) != khoa:
            continue
        ket_qua.append({
            "san_pham_id": sp["id"],
            "ten_san_pham": sp["ten_san_pham"],
            "ma": cac_ma.get(sp["id"], ""),
            "don_vi_chinh": sp["don_vi_tinh_chinh"],
            "dang_ban": bool(sp["dang_ban"]),
            "bang_dinh_muc_id": trong_bang.get(sp["id"]),
        })
    ket_qua.sort(key=lambda s: s["ten_san_pham"].lower())
    return ket_qua


def doc_cac_dinh_muc(ket_noi):
    """Tất cả các bảng định mức (theo thứ tự tạo), mỗi bảng kèm danh sách công thức (xếp theo số lượng
    tăng dần) và danh sách sản phẩm của nó."""
    cac_ma = doc_ma_dau_tien(ket_noi)
    cac_ten = {dong["id"]: dong["ten_san_pham"] for dong in ket_noi.execute("SELECT id, ten_san_pham FROM san_pham")}

    thanh_vien = {}
    for dong in ket_noi.execute("SELECT bang_dinh_muc_id, san_pham_id FROM bang_dinh_muc_san_pham ORDER BY rowid"):
        thanh_vien.setdefault(dong["bang_dinh_muc_id"], []).append(dong["san_pham_id"])

    cac_cong_thuc = {}
    for dong in ket_noi.execute(
        """SELECT bang_dinh_muc_id, so_luong, phep_tinh, kieu_so, gia_tri
           FROM bang_dinh_muc_cong_thuc ORDER BY so_luong"""
    ):
        cac_cong_thuc.setdefault(dong["bang_dinh_muc_id"], []).append({
            "so_luong": dong["so_luong"],
            "phep_tinh": dong["phep_tinh"],
            "kieu_so": dong["kieu_so"],
            "gia_tri": dong["gia_tri"],
        })

    ket_qua = []
    for dong in ket_noi.execute("SELECT * FROM bang_dinh_muc ORDER BY id"):
        san_pham = [
            {"san_pham_id": san_pham_id, "ten_san_pham": cac_ten[san_pham_id], "ma": cac_ma.get(san_pham_id, "")}
            for san_pham_id in thanh_vien.get(dong["id"], [])
        ]
        ket_qua.append({
            "id": dong["id"],
            "nhan_hang": dong["nhan_hang"],
            "phan_loai": dong["phan_loai"],
            "cong_thuc": cac_cong_thuc.get(dong["id"], []),
            "san_pham": san_pham,
            "so_san_pham": len(san_pham),
        })
    return ket_qua


def doc_mot_dinh_muc(ket_noi, dinh_muc_id):
    """Một bảng định mức theo id nội bộ; không có thì trả về None."""
    return next((b for b in doc_cac_dinh_muc(ket_noi) if b["id"] == dinh_muc_id), None)


def ghi_dinh_muc(ket_noi, dm, dang_sua):
    """Kiểm tra sản phẩm rồi ghi bảng định mức, các công thức và các sản phẩm của nó (dùng chung cho thêm mới và sửa).
    Mọi kiểm tra làm trước khi ghi, nên báo lỗi thì chưa ghi gì."""
    # Sản phẩm phải tồn tại và thuộc đúng phân loại đã chọn
    khoa = (chuan_hoa(dm.nhan_hang), chuan_hoa(dm.phan_loai))
    for san_pham_id in dm.san_pham_ids:
        sp = ket_noi.execute(
            "SELECT ten_san_pham, nhan_hang, phan_loai FROM san_pham WHERE id = ?", (san_pham_id,)
        ).fetchone()
        if sp is None:
            raise ValueError("Không tìm thấy sản phẩm.")
        if (chuan_hoa(sp["nhan_hang"]), chuan_hoa(sp["phan_loai"])) != khoa:
            raise ValueError(f'Sản phẩm "{sp["ten_san_pham"]}" không thuộc phân loại này.')

    # Mã sản phẩm là khóa: sản phẩm đã nằm trong một bảng định mức KHÁC thì không lưu
    cac_ma = doc_ma_dau_tien(ket_noi)
    cac_ma_trung = []
    for san_pham_id in dm.san_pham_ids:
        dong = ket_noi.execute(
            "SELECT 1 FROM bang_dinh_muc_san_pham WHERE san_pham_id = ? AND bang_dinh_muc_id IS NOT ?",
            (san_pham_id, dm.id),
        ).fetchone()
        if dong is not None:
            cac_ma_trung.append(cac_ma.get(san_pham_id, str(san_pham_id)))
    if cac_ma_trung:
        raise ValueError(f"Mã sản phẩm {', '.join(cac_ma_trung)} đã tồn tại trong 1 bảng định mức khác.")

    if dang_sua:
        # Xóa công thức và sản phẩm cũ rồi ghi lại đúng theo danh sách đang chọn
        ket_noi.execute("DELETE FROM bang_dinh_muc_cong_thuc WHERE bang_dinh_muc_id = ?", (dm.id,))
        ket_noi.execute("DELETE FROM bang_dinh_muc_san_pham WHERE bang_dinh_muc_id = ?", (dm.id,))
    else:
        con_tro = ket_noi.execute(
            "INSERT INTO bang_dinh_muc (nhan_hang, phan_loai) VALUES (?, ?)", (dm.nhan_hang, dm.phan_loai)
        )
        dm.id = con_tro.lastrowid
    for ct in sorted(dm.cac_cong_thuc, key=lambda c: c.so_luong):
        ket_noi.execute(
            """INSERT INTO bang_dinh_muc_cong_thuc (bang_dinh_muc_id, so_luong, phep_tinh, kieu_so, gia_tri)
               VALUES (?, ?, ?, ?, ?)""",
            (dm.id, ct.so_luong, ct.phep_tinh, ct.kieu_so, ct.gia_tri),
        )
    for san_pham_id in dm.san_pham_ids:
        ket_noi.execute(
            "INSERT INTO bang_dinh_muc_san_pham (san_pham_id, bang_dinh_muc_id) VALUES (?, ?)",
            (san_pham_id, dm.id),
        )


def luu_dinh_muc_moi(dm):
    """Lưu một bảng định mức mới. Trả về id nội bộ. Có lỗi thì không ghi gì cả."""
    dm.kiem_tra()
    try:
        with phien_lam_viec() as ket_noi:
            ghi_dinh_muc(ket_noi, dm, dang_sua=False)
    except Exception:
        # Bảng chưa được lưu thật nên trả id về như cũ
        dm.id = None
        raise
    return dm.id


def luu_sua_dinh_muc(dm):
    """Lưu thay đổi của một bảng định mức đã có (object phải có id).
    Nhãn hàng và phân loại bị khóa; sửa được các công thức và danh sách sản phẩm."""
    if dm.id is None:
        raise ValueError("Bảng định mức giá chưa được lưu nên không thể sửa.")
    dm.kiem_tra()
    with phien_lam_viec() as ket_noi:
        cu = ket_noi.execute(
            "SELECT nhan_hang, phan_loai FROM bang_dinh_muc WHERE id = ?", (dm.id,)
        ).fetchone()
        if cu is None:
            raise ValueError("Không tìm thấy bảng định mức giá.")
        # Quy tắc: mỗi bảng dành riêng cho một phân loại, không đổi sang phân loại khác
        if (chuan_hoa(cu["nhan_hang"]), chuan_hoa(cu["phan_loai"])) != (chuan_hoa(dm.nhan_hang), chuan_hoa(dm.phan_loai)):
            raise ValueError("Không đổi được nhãn hàng và phân loại của một bảng định mức đã tạo.")
        ghi_dinh_muc(ket_noi, dm, dang_sua=True)


def xoa_dinh_muc(dinh_muc_id):
    """Xóa một bảng định mức cùng các công thức của nó; các sản phẩm của nó được tự do để vào bảng khác."""
    with phien_lam_viec() as ket_noi:
        co_bang = ket_noi.execute("SELECT 1 FROM bang_dinh_muc WHERE id = ?", (dinh_muc_id,)).fetchone()
        if co_bang is None:
            raise ValueError("Không tìm thấy bảng định mức giá.")
        ket_noi.execute("DELETE FROM bang_dinh_muc_cong_thuc WHERE bang_dinh_muc_id = ?", (dinh_muc_id,))
        ket_noi.execute("DELETE FROM bang_dinh_muc_san_pham WHERE bang_dinh_muc_id = ?", (dinh_muc_id,))
        ket_noi.execute("DELETE FROM bang_dinh_muc WHERE id = ?", (dinh_muc_id,))
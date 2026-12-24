# Sao lưu và khôi phục dữ liệu (file SQLite).
# - Tự động: mỗi ngày 1 bản (giữ 14 bản gần nhất) và mỗi tháng 1 bản (giữ 24 tháng, đáp ứng yêu cầu lưu tối thiểu 12 tháng).
#   Bản của tháng được ghi đè mỗi ngày trong tháng đó, nên cuối tháng nó chính là dữ liệu của ngày cuối cùng có mở phần mềm.
# - Thủ công ("Sao lưu ngay"): không bao giờ tự xóa.
# - Trước mỗi lần khôi phục luôn tự sao lưu dữ liệu hiện tại sang nhóm "truoc_khoi_phuc" (cũng không tự xóa).
import json
import os
import re
import sqlite3
import threading
import time
from datetime import date, datetime
from pathlib import Path

from nghiep_vu import co_so_du_lieu

SO_BAN_NGAY_GIU = 14
SO_BAN_THANG_GIU = 24

# nhóm -> (tên thư mục con, tên hiển thị)
CAC_NHOM = {
    "thang": ("thang", "Hằng tháng"),
    "ngay": ("ngay", "Hằng ngày"),
    "thu_cong": ("thu_cong", "Thủ công"),
    "truoc_khoi_phuc": ("truoc_khoi_phuc", "Trước khi khôi phục"),
}
_MAU_TEN_FILE = re.compile(r"^[A-Za-z0-9_.-]+\.db$")

_khoa = threading.Lock()
_trang_thai = {"loi": "", "loi_luc": ""}


# ---------------------------------------------------------------------------
# Cài đặt: lưu trong file du_lieu/cai_dat.json (nằm cạnh file dữ liệu)
# ---------------------------------------------------------------------------

def _file_cai_dat():
    return Path(co_so_du_lieu.DUONG_DAN_CSDL).parent / "cai_dat.json"


def thu_muc_mac_dinh():
    """Windows có ổ D thì lưu ở D:\\SaoLuu\\QuanLiBanHang; không thì thư mục sao_luu cạnh dự án."""
    if os.name == "nt" and Path("D:/").exists():
        return Path("D:/SaoLuu/QuanLiBanHang")
    return Path(co_so_du_lieu.DUONG_DAN_CSDL).parent.parent / "sao_luu"


def doc_thu_muc():
    try:
        du_lieu = json.loads(_file_cai_dat().read_text(encoding="utf-8"))
        if du_lieu.get("thu_muc_sao_luu"):
            return Path(du_lieu["thu_muc_sao_luu"])
    except (OSError, ValueError):
        pass
    return thu_muc_mac_dinh()


def dat_thu_muc(duong_dan):
    """Đổi thư mục sao lưu. Phải là đường dẫn đầy đủ và ghi được; chưa có thì tự tạo."""
    chu = str(duong_dan or "").strip().strip('"')
    if not chu:
        raise ValueError("Chưa nhập thư mục sao lưu.")
    thu_muc = Path(chu)
    if not thu_muc.is_absolute():
        raise ValueError("Hãy nhập đường dẫn đầy đủ, ví dụ D:\\SaoLuu\\QuanLiBanHang.")
    try:
        thu_muc.mkdir(parents=True, exist_ok=True)
        thu_thu = thu_muc / ".thu_ghi"
        thu_thu.write_text("ok")
        thu_thu.unlink()
    except OSError as loi:
        raise ValueError(f"Không ghi được vào thư mục này ({loi.strerror or loi}).")
    file_cai_dat = _file_cai_dat()
    file_cai_dat.parent.mkdir(parents=True, exist_ok=True)
    try:
        du_lieu = json.loads(file_cai_dat.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        du_lieu = {}
    du_lieu["thu_muc_sao_luu"] = str(thu_muc)
    file_cai_dat.write_text(json.dumps(du_lieu, ensure_ascii=False, indent=2), encoding="utf-8")
    return thu_muc


# ---------------------------------------------------------------------------
# Tạo bản sao lưu
# ---------------------------------------------------------------------------

def _sao_chep_an_toan(nguon, dich):
    """Sao chép bằng cơ chế backup của SQLite (an toàn khi phần mềm đang chạy), ghi file tạm rồi đổi tên."""
    dich = Path(dich)
    dich.parent.mkdir(parents=True, exist_ok=True)
    tam = dich.with_name(dich.name + ".tam")
    if tam.exists():
        tam.unlink()
    ket_noi_nguon = sqlite3.connect(nguon)
    ket_noi_dich = sqlite3.connect(tam)
    try:
        ket_noi_nguon.backup(ket_noi_dich)
    finally:
        ket_noi_dich.close()
        ket_noi_nguon.close()
    os.replace(tam, dich)


def _duong_dan_nhom(nhom):
    if nhom not in CAC_NHOM:
        raise ValueError("Nhóm sao lưu không hợp lệ.")
    return doc_thu_muc() / CAC_NHOM[nhom][0]


def sao_luu_ngay(bay_gio=None):
    """Sao lưu thủ công, tên có ngày giờ. Trả về tên file."""
    bay_gio = bay_gio or datetime.now()
    ten = f"ban_hang_{bay_gio:%Y-%m-%d_%H-%M-%S}.db"
    with _khoa:
        _sao_chep_an_toan(co_so_du_lieu.DUONG_DAN_CSDL, _duong_dan_nhom("thu_cong") / ten)
    return ten


def _don_dep(nhom, so_giu):
    cac_file = sorted(_duong_dan_nhom(nhom).glob("ban_hang_*.db"))
    for file_cu in cac_file[:-so_giu] if len(cac_file) > so_giu else []:
        file_cu.unlink()


def tu_dong_sao_luu(hom_nay=None):
    """Gọi định kỳ. Hôm nay chưa có bản ngày thì tạo bản ngày và cập nhật bản của tháng, rồi dọn bản cũ.
    Trả về danh sách tên file vừa tạo (rỗng nếu hôm nay đã sao lưu rồi)."""
    hom_nay = hom_nay or date.today()
    ten_ngay = f"ban_hang_{hom_nay:%Y-%m-%d}.db"
    with _khoa:
        if (_duong_dan_nhom("ngay") / ten_ngay).exists():
            return []
        _sao_chep_an_toan(co_so_du_lieu.DUONG_DAN_CSDL, _duong_dan_nhom("ngay") / ten_ngay)
        ten_thang = f"ban_hang_{hom_nay:%Y-%m}.db"
        _sao_chep_an_toan(_duong_dan_nhom("ngay") / ten_ngay, _duong_dan_nhom("thang") / ten_thang)
        _don_dep("ngay", SO_BAN_NGAY_GIU)
        _don_dep("thang", SO_BAN_THANG_GIU)
    return [ten_ngay, ten_thang]


def _chay_mot_luot():
    try:
        tu_dong_sao_luu()
        _trang_thai["loi"] = ""
        _trang_thai["loi_luc"] = ""
    except Exception as loi:    # không để luồng nền chết; báo lỗi lên trang Cài đặt
        _trang_thai["loi"] = str(loi)
        _trang_thai["loi_luc"] = datetime.now().strftime("%Y-%m-%d %H:%M")


def bat_dau_tu_dong(chu_ky_giay=3600):
    """Chạy một lượt ngay khi khởi động, sau đó mỗi giờ kiểm tra một lần (qua ngày mới thì tự sao lưu)."""
    def vong_lap():
        while True:
            _chay_mot_luot()
            time.sleep(chu_ky_giay)
    luong = threading.Thread(target=vong_lap, daemon=True, name="tu-dong-sao-luu")
    luong.start()
    return luong


# ---------------------------------------------------------------------------
# Danh sách, tải về, khôi phục
# ---------------------------------------------------------------------------

def danh_sach():
    ket_qua = []
    for nhom, (_, ten_nhom) in CAC_NHOM.items():
        cac_file = sorted(_duong_dan_nhom(nhom).glob("ban_hang_*.db"), reverse=True)
        ket_qua.append({
            "nhom": nhom, "ten_nhom": ten_nhom,
            "cac_ban": [{
                "ten": f.name, "kich_thuoc": f.stat().st_size,
                "thoi_gian": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
            } for f in cac_file],
        })
    return ket_qua


def trang_thai():
    cac_nhom = danh_sach()
    moi_nhat = max((b["thoi_gian"] for n in cac_nhom for b in n["cac_ban"]), default="")
    return {
        "thu_muc": str(doc_thu_muc()), "mac_dinh": str(thu_muc_mac_dinh()),
        "lan_cuoi": moi_nhat, "loi": _trang_thai["loi"], "loi_luc": _trang_thai["loi_luc"],
        "so_ban_ngay": SO_BAN_NGAY_GIU, "so_ban_thang": SO_BAN_THANG_GIU,
        "cac_nhom": cac_nhom,
    }


def duong_dan_file(nhom, ten):
    """Đường dẫn của một bản sao lưu đã có (kiểm tra tên để không đọc được file ngoài thư mục sao lưu)."""
    if not _MAU_TEN_FILE.match(str(ten or "")):
        raise ValueError("Tên file không hợp lệ.")
    duong_dan = _duong_dan_nhom(nhom) / ten
    if not duong_dan.is_file():
        raise ValueError("Không tìm thấy bản sao lưu này.")
    return duong_dan


def khoi_phuc(nhom, ten, bay_gio=None):
    """Đưa dữ liệu về đúng bản sao lưu đã chọn. Trước đó tự sao lưu dữ liệu hiện tại sang nhóm 'truoc_khoi_phuc'."""
    nguon = duong_dan_file(nhom, ten)
    ket_noi = sqlite3.connect(nguon)
    try:
        hop_le = ket_noi.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        co_du_lieu = ket_noi.execute("SELECT 1 FROM sqlite_master WHERE name = 'san_pham'").fetchone() is not None
    except sqlite3.DatabaseError:
        hop_le = co_du_lieu = False
    finally:
        ket_noi.close()
    if not hop_le or not co_du_lieu:
        raise ValueError("File sao lưu này bị hỏng hoặc không phải dữ liệu của phần mềm, không khôi phục.")
    bay_gio = bay_gio or datetime.now()
    ten_an_toan = f"ban_hang_{bay_gio:%Y-%m-%d_%H-%M-%S}.db"
    with _khoa:
        _sao_chep_an_toan(co_so_du_lieu.DUONG_DAN_CSDL, _duong_dan_nhom("truoc_khoi_phuc") / ten_an_toan)
        ket_noi_nguon = sqlite3.connect(nguon)
        ket_noi_dich = sqlite3.connect(co_so_du_lieu.DUONG_DAN_CSDL)
        try:
            ket_noi_nguon.backup(ket_noi_dich)
        finally:
            ket_noi_dich.close()
            ket_noi_nguon.close()
    co_so_du_lieu.tao_bang()    # bản cũ có thể thiếu cột/bảng mới -> cập nhật cấu trúc
    return ten_an_toan

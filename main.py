# Nhập FastAPI, thư viện dùng để tạo phần mềm chạy trên máy chủ web
import json
from fastapi import FastAPI, HTTPException, Request, Response

# BaseModel: khai báo hình dạng dữ liệu mà trình duyệt gửi lên (FastAPI tự kiểm tra kiểu)
from pydantic import BaseModel

# FileResponse: trả về một file (ở đây là trang HTML); Path: ghép đường dẫn file
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from pathlib import Path

# mo_ket_noi: mở kết nối dữ liệu; tao_bang: tạo bảng nếu chưa có
from nghiep_vu import hinh_anh
from nghiep_vu.co_so_du_lieu import mo_ket_noi, tao_bang

# Phần xử lý nghiệp vụ: hàng hóa, đối tác (nhà cung cấp và khách hàng), phiếu nhập, tồn kho
from nghiep_vu import hang_hoa, doi_tac, phieu_nhap, ton_kho, gia_von, bang_gia, dinh_muc_gia, phieu_ban, kho, danh_sach_phieu, phieu_chi, phieu_thu, cong_no, tra_hang, kiem_ke, bao_cao, sao_luu, nguoi_dung, phan_quyen, cai_dat, pham_vi, quyen_phieu, chung_tu, tong_quan

# Tạo đối tượng phần mềm. Lệnh "uvicorn main:app" sẽ tìm đúng tên "app" này
app = FastAPI()


# Khi phần mềm khởi động: bật luồng tự sao lưu dữ liệu (mỗi ngày 1 bản, mỗi tháng 1 bản)
@app.on_event("startup")
def khoi_dong_tu_sao_luu():
    sao_luu.bat_dau_tu_dong()

# ---------------------------------------------------------------------------
# Đăng nhập và phân quyền: MỌI yêu cầu đều đi qua đây trước khi tới các hàm xử lý bên dưới
# ---------------------------------------------------------------------------

TEN_COOKIE_PHIEN = "phien"
# Các đường dẫn được vào khi chưa đăng nhập
DUONG_DAN_MO = {"/trang/dang-nhap", "/dang-nhap", "/dang-nhap/trang-thai", "/thiet-lap-ban-dau"}


def _la_trang(duong_dan):
    return duong_dan == "/" or duong_dan.startswith("/trang/")


@app.middleware("http")
async def kiem_tra_dang_nhap_va_quyen(request: Request, call_next):
    duong_dan = request.url.path
    if duong_dan in DUONG_DAN_MO or duong_dan.startswith("/tai-nguyen/"):
        return await call_next(request)
    nguoi = nguoi_dung.tim_theo_phien(request.cookies.get(TEN_COOKIE_PHIEN))
    if nguoi is None:
        if _la_trang(duong_dan):
            return RedirectResponse("/trang/dang-nhap")
        return JSONResponse({"detail": "Bạn chưa đăng nhập hoặc phiên đã hết hạn. Vui lòng đăng nhập lại."}, status_code=401)
    duoc_phep, ly_do = phan_quyen.kiem_tra(nguoi["vai_tro"], request.method, duong_dan, dict(request.query_params))
    if not duoc_phep:
        if _la_trang(duong_dan):
            return HTMLResponse(
                f"<!DOCTYPE html><meta charset='utf-8'><body style='font-family:system-ui;padding:40px'>"
                f"<h2>Không có quyền truy cập</h2><p>{ly_do}</p><p><a href='/'>Về trang chủ</a></p>", status_code=403)
        return JSONResponse({"detail": ly_do}, status_code=403)
    request.state.nguoi_dung = nguoi
    vai_tro = nguoi["vai_tro"]

    # Nhân viên bán hàng và Thủ kho chỉ xem/sửa được phiếu do chính mình lập
    if vai_tro in pham_vi.VAI_TRO_CHI_THAY_PHIEU_CUA_MINH:
        phieu = pham_vi.phieu_trong_duong_dan(duong_dan)
        if phieu and pham_vi.la_phieu_cua_toi(phieu[0], phieu[1], nguoi["id"]) is False:
            return JSONResponse({"detail": "Phiếu này không phải do bạn lập."}, status_code=403)

    # Sửa / hủy / mở lại / xóa phiếu nhập, bán, thu, chi: chỉ người lập phiếu hoặc Admin; mỗi lần ghi vào lịch sử sửa
    phieu_ghi = None
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        phieu = pham_vi.phieu_trong_duong_dan(duong_dan)
        if phieu and phieu[0] in quyen_phieu.BANG_PHIEU:
            loi = quyen_phieu.kiem_tra_ghi(nguoi, phieu[0], phieu[1], request.method)
            if loi:
                return JSONResponse({"detail": loi[1]}, status_code=loi[0])
            phieu_ghi = (phieu[0], phieu[1], quyen_phieu.chup(phieu[0], phieu[1]))

    phan_hoi = await call_next(request)

    if phieu_ghi and phan_hoi.status_code < 300:
        quyen_phieu.ghi_lich_su(nguoi, phieu_ghi[0], phieu_ghi[1], request.method, duong_dan,
                                phieu_ghi[2], quyen_phieu.chup(phieu_ghi[0], phieu_ghi[1]))

    # Cần đọc kết quả để: ghi người lập khi tạo phiếu, lọc danh sách phiếu của mình, che giá vốn
    can_loc_danh_sach = vai_tro in pham_vi.VAI_TRO_CHI_THAY_PHIEU_CUA_MINH and request.method == "GET" and (
        duong_dan in pham_vi.CAC_API_DANH_SACH or duong_dan in ("/danh-sach-phieu", "/tra-hang/hoa-don"))
    can_ghi_nguoi_lap = request.method == "POST" and duong_dan in pham_vi.CAC_API_TAO_PHIEU and phan_hoi.status_code == 201
    can_che = vai_tro in pham_vi.VAI_TRO_KHONG_XEM_GIA_VON and phan_hoi.status_code < 300 \
        and phan_hoi.headers.get("content-type", "").startswith("application/json")
    if not (can_loc_danh_sach or can_ghi_nguoi_lap or can_che):
        return phan_hoi

    than = b"".join([khoi async for khoi in phan_hoi.body_iterator])
    try:
        du_lieu = json.loads(than)
    except ValueError:
        du_lieu = None
    if du_lieu is not None:
        if can_ghi_nguoi_lap and isinstance(du_lieu, dict) and isinstance(du_lieu.get("id"), int):
            pham_vi.ghi_nguoi_lap(pham_vi.BANG_THEO_TIEN_TO[duong_dan.strip("/")], du_lieu["id"], nguoi["id"])
        if can_loc_danh_sach:
            du_lieu = pham_vi.loc_danh_sach_phieu(duong_dan, du_lieu, nguoi["id"], dict(request.query_params))
        if can_che:
            du_lieu = pham_vi.che_gia_von(du_lieu)
        than = json.dumps(du_lieu, ensure_ascii=False).encode("utf-8")
    dau_trang = {k: v for k, v in phan_hoi.headers.items() if k.lower() not in ("content-length", "content-type")}
    return Response(content=than, status_code=phan_hoi.status_code, headers=dau_trang, media_type="application/json")


# Mỗi lần phần mềm khởi động, tạo các bảng nếu chưa có (đã có rồi thì bỏ qua)
tao_bang()

# Thư mục chứa các trang giao diện (HTML)
THU_MUC_GIAO_DIEN = Path(__file__).parent / "giao_dien"


# ---------------------------------------------------------------------------
# Các trang giao diện
# ---------------------------------------------------------------------------

# Trang chủ ("/"): hiển thị trang danh sách hàng hóa
@app.get("/")
def trang_chu():
    return FileResponse(THU_MUC_GIAO_DIEN / "hang_hoa.html")


# Trang bảng giá ("/trang/bang-gia"): các bảng giá và giá bán của từng sản phẩm
@app.get("/trang/bang-gia")
def trang_bang_gia():
    return FileResponse(THU_MUC_GIAO_DIEN / "bang_gia.html")


# Trang bảng định mức giá ("/trang/dinh-muc-gia"): cùng nhóm "Thiết lập giá" với trang bảng giá
@app.get("/trang/dinh-muc-gia")
def trang_dinh_muc_gia():
    return FileResponse(THU_MUC_GIAO_DIEN / "dinh_muc_gia.html")


# Trang bán hàng ("/trang/phieu-ban"): danh sách và form phiếu bán
@app.get("/trang/phieu-ban")
def trang_phieu_ban():
    return FileResponse(THU_MUC_GIAO_DIEN / "phieu_ban.html")


# Tệp JavaScript dùng chung cho cột "Thao tác" (xem / sửa / xóa) của các trang danh sách
@app.get("/tai-nguyen/phieu_chi.js")
def tai_nguyen_phieu_chi():
    return FileResponse(THU_MUC_GIAO_DIEN / "phieu_chi.js", media_type="text/javascript")


# Trang thu & chi ("/trang/thu-chi"): tab Chi (phiếu chi) và tab Thu (sẽ làm sau). Mở bằng ?tab=chi hoặc ?tab=thu
@app.get("/trang/thu-chi")
def trang_thu_chi():
    return FileResponse(THU_MUC_GIAO_DIEN / "thu_chi.html")


@app.get("/tai-nguyen/phieu_thu.js")
def tai_nguyen_phieu_thu():
    return FileResponse(THU_MUC_GIAO_DIEN / "phieu_thu.js", media_type="text/javascript")


# Trang công nợ ("/trang/cong-no"): tab phải thu / phải chi. Mở bằng ?tab=thu hoặc ?tab=chi
@app.get("/trang/cong-no")
def trang_cong_no():
    return FileResponse(THU_MUC_GIAO_DIEN / "cong_no.html")


# Trang trả hàng ("/trang/tra-hang"): ?loai=da_ban (Trả hàng đã bán, nằm trong menu Nhập hàng)
# hoặc ?loai=da_nhap (Trả hàng đã nhập, nằm trong menu Bán hàng)
@app.get("/trang/tra-hang")
def trang_tra_hang():
    return FileResponse(THU_MUC_GIAO_DIEN / "tra_hang.html")


# Trang kiểm kê kho ("/trang/kiem-ke")
@app.get("/trang/kiem-ke")
def trang_kiem_ke():
    return FileResponse(THU_MUC_GIAO_DIEN / "kiem_ke.html")


# Trang cài đặt ("/trang/cai-dat"): hiện có phần sao lưu và khôi phục dữ liệu
@app.get("/trang/cai-dat")
def trang_cai_dat():
    return FileResponse(THU_MUC_GIAO_DIEN / "cai_dat.html")


# Trang báo cáo ("/trang/bao-cao"): ?loai=ban-hang|nhap-hang|loi-nhuan|ton-kho|so-quy|cong-no
@app.get("/trang/bao-cao")
def trang_bao_cao(loai: str = ""):
    ten = "bao_cao_don_hang.html" if loai == "don-hang" else "bao_cao.html"
    return FileResponse(THU_MUC_GIAO_DIEN / ten)


@app.get("/tai-nguyen/chung_tu.js")
def tai_nguyen_chung_tu():
    return FileResponse(THU_MUC_GIAO_DIEN / "chung_tu.js", media_type="text/javascript")


@app.get("/tai-nguyen/thao_tac.js")
def tai_nguyen_thao_tac():
    return FileResponse(THU_MUC_GIAO_DIEN / "thao_tac.js", media_type="text/javascript")


# Trang đối tác ("/trang/doi-tac"): danh sách đối tác có ba tab Nhà cung cấp, Khách hàng và Nhân viên.
# Mở bằng /trang/doi-tac?tab=nha-cung-cap, ?tab=khach-hang hoặc ?tab=nhan-vien để chọn sẵn tab
@app.get("/trang/doi-tac")
def trang_doi_tac():
    return FileResponse(THU_MUC_GIAO_DIEN / "doi_tac.html")


# Trang kho ("/trang/kho"): danh sách kho (chi nhánh), thêm / sửa / xóa kho và xem chi tiết tồn của từng kho
@app.get("/trang/kho")
def trang_kho():
    return FileResponse(THU_MUC_GIAO_DIEN / "kho.html")


# Trang danh sách phiếu ("/trang/danh-sach-phieu"): mọi phiếu phát sinh của hệ thống
@app.get("/trang/danh-sach-phieu")
def trang_danh_sach_phieu():
    return FileResponse(THU_MUC_GIAO_DIEN / "danh_sach_phieu.html")


# Trang nhập hàng ("/trang/phieu-nhap"): hiển thị trang danh sách phiếu nhập
@app.get("/trang/phieu-nhap")
def trang_phieu_nhap():
    return FileResponse(THU_MUC_GIAO_DIEN / "phieu_nhap.html")


# ---------------------------------------------------------------------------
# Hàng hóa
# ---------------------------------------------------------------------------

# Tìm kiếm sản phẩm: /hang-hoa?tu_khoa=comfort&chi_dang_ban=true
# Không có tu_khoa thì lấy tất cả; chi_dang_ban=true thì bỏ qua hàng ngừng bán
@app.get("/hang-hoa")
def tim_kiem_hang_hoa(tu_khoa: str = "", chi_dang_ban: bool = False):
    ket_noi = mo_ket_noi()
    try:
        # FastAPI tự đổi danh sách object SanPham thành JSON để trả về
        return hang_hoa.tim_kiem_san_pham(ket_noi, tu_khoa, chi_dang_ban)
    finally:
        # Dù thành công hay lỗi đều đóng kết nối
        ket_noi.close()


# Quét mã: /hang-hoa/quet/893099
# Trả về sản phẩm, tên đơn vị của mã đó và hệ số quy đổi; không thấy mã thì báo lỗi 404
@app.get("/hang-hoa/quet/{ma}")
def quet_ma(ma: str):
    ket_noi = mo_ket_noi()
    try:
        ket_qua = hang_hoa.tim_theo_ma(ket_noi, ma)
    finally:
        ket_noi.close()
    if ket_qua is None:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy mã {ma}.")
    return ket_qua


# Xem chi tiết một sản phẩm theo id nội bộ: /hang-hoa/1
# Không thấy sản phẩm thì báo lỗi 404
@app.get("/hang-hoa/{san_pham_id}")
def xem_hang_hoa(san_pham_id: int):
    ket_noi = mo_ket_noi()
    try:
        san_pham = hang_hoa.doc_san_pham(ket_noi, san_pham_id)
    finally:
        ket_noi.close()
    if san_pham is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm.")
    return san_pham


# Ảnh sản phẩm: trình duyệt gửi thẳng nội dung file JPEG trong thân yêu cầu
@app.get("/hang-hoa/{san_pham_id}/hinh-anh")
def xem_hinh_anh(san_pham_id: int):
    du_lieu = hinh_anh.doc_hinh(san_pham_id)
    if du_lieu is None:
        raise HTTPException(status_code=404, detail="Sản phẩm chưa có ảnh.")
    return Response(content=du_lieu, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.put("/hang-hoa/{san_pham_id}/hinh-anh")
async def luu_hinh_anh(san_pham_id: int, request: Request):
    try:
        hinh_anh.luu_hinh(san_pham_id, await request.body())
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return {"thong_bao": "Đã lưu ảnh."}


@app.delete("/hang-hoa/{san_pham_id}/hinh-anh")
def xoa_hinh_anh(san_pham_id: int):
    hinh_anh.xoa_hinh(san_pham_id)
    return {"thong_bao": "Đã xóa ảnh."}


# Hình dạng của một dòng đơn vị chuyển đổi khi gửi lên
class DonViChuyenDoiNhap(BaseModel):
    ma_don_vi: str = ""    # mã đơn vị có thể để trống
    ten_don_vi: str
    he_so_quy_doi: float


# Hình dạng của một sản phẩm khi gửi lên (các trường có "=" là không bắt buộc)
class SanPhamNhap(BaseModel):
    ten_san_pham: str
    don_vi_tinh_chinh: str
    ma_san_pham: list[str] = []
    don_vi_chuyen_doi: list[DonViChuyenDoiNhap] = []
    dang_ban: bool = True
    nhan_hang: str = ""
    phan_loai: str = ""
    dinh_muc_ton: float = 0
    thue_suat: str = ""    # 5%, 8%, 10%, KCT, KKKNT, Khác hoặc trống
    tinh_chat: str = "hang_hoa"    # hang_hoa, dich_vu hoặc combo
    # Khối lượng của một đơn vị chính: giá trị + đơn vị (mg, g, lạng, kg, yến, tạ, tấn); máy chủ tự quy đổi ra kg
    khoi_luong_gia_tri: float | None = None
    khoi_luong_don_vi: str = ""


# Đổi dữ liệu gửi lên thành object SanPham của phần nghiệp vụ.
# san_pham_id có giá trị khi sửa, là None khi thêm mới.
def tao_san_pham_tu_du_lieu(du_lieu, san_pham_id=None):
    return hang_hoa.SanPham(
        ten_san_pham=du_lieu.ten_san_pham,
        don_vi_tinh_chinh=du_lieu.don_vi_tinh_chinh,
        ma_san_pham=list(du_lieu.ma_san_pham),
        don_vi_chuyen_doi=[
            hang_hoa.DonViChuyenDoi(dv.ma_don_vi or "", dv.ten_don_vi, dv.he_so_quy_doi)
            for dv in du_lieu.don_vi_chuyen_doi
        ],
        dang_ban=du_lieu.dang_ban,
        nhan_hang=du_lieu.nhan_hang,
        phan_loai=du_lieu.phan_loai,
        dinh_muc_ton=du_lieu.dinh_muc_ton,
        thue_suat=du_lieu.thue_suat,
        tinh_chat=du_lieu.tinh_chat,
        khoi_luong_gia_tri=du_lieu.khoi_luong_gia_tri,
        khoi_luong_don_vi=du_lieu.khoi_luong_don_vi,
        id=san_pham_id,
    )


# Thêm sản phẩm mới. Thành công trả về sản phẩm đã lưu (có id và mã SPxxxx nếu được tự tạo).
# Vi phạm quy tắc (thiếu tên, trùng mã...) thì trả lỗi 400 kèm câu giải thích tiếng Việt.
@app.post("/hang-hoa", status_code=201)
def them_hang_hoa(du_lieu: SanPhamNhap):
    san_pham = tao_san_pham_tu_du_lieu(du_lieu)
    try:
        hang_hoa.luu_san_pham_moi(san_pham)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return san_pham


# Sửa sản phẩm theo id nội bộ. Thành công trả về sản phẩm sau khi sửa.
@app.put("/hang-hoa/{san_pham_id}")
def sua_hang_hoa(san_pham_id: int, du_lieu: SanPhamNhap):
    san_pham = tao_san_pham_tu_du_lieu(du_lieu, san_pham_id)
    try:
        hang_hoa.luu_sua_san_pham(san_pham)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return san_pham


# Xóa cứng một sản phẩm. Sản phẩm đã phát sinh nhập, bán... thì báo lỗi 400 "Không thể xóa dữ liệu đã phát sinh."
@app.delete("/hang-hoa/{san_pham_id}")
def xoa_hang_hoa(san_pham_id: int):
    try:
        hang_hoa.xoa_san_pham(san_pham_id)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return {"da_xoa": san_pham_id}


# ---------------------------------------------------------------------------
# Đối tác (nhà cung cấp, khách hàng, đối tượng nội bộ: một hồ sơ chung, một mã)
# ---------------------------------------------------------------------------

# Hình dạng của một đối tác khi gửi lên (các trường có "=" là không bắt buộc).
# tab: hồ sơ đang được thêm hoặc sửa ở tab nào (nha_cung_cap hoặc khach_hang),
# để chọn tiền tố NCC hoặc KH khi tự tạo mã.
class DoiTacNhap(BaseModel):
    ten_doi_tac: str
    ma_doi_tac: str = ""
    ma_so_thue: str = ""
    dia_chi: str = ""
    so_dien_thoai: str = ""
    email: str = ""
    ghi_chu: str = ""
    dang_giao_dich: bool = True
    la_khach_hang: bool = False
    la_nha_cung_cap: bool = False
    la_noi_bo: bool = False
    nhom_khach_hang: str = ""
    don_vi: str = ""
    chuc_danh: str = ""
    tab: str = "nha_cung_cap"


# Đổi dữ liệu gửi lên thành object DoiTac của phần nghiệp vụ.
# dt_id có giá trị khi sửa, là None khi thêm mới.
def tao_dt_tu_du_lieu(du_lieu, dt_id=None):
    return doi_tac.DoiTac(
        ten_doi_tac=du_lieu.ten_doi_tac,
        ma_doi_tac=du_lieu.ma_doi_tac,
        ma_so_thue=du_lieu.ma_so_thue,
        dia_chi=du_lieu.dia_chi,
        so_dien_thoai=du_lieu.so_dien_thoai,
        email=du_lieu.email,
        ghi_chu=du_lieu.ghi_chu,
        dang_giao_dich=du_lieu.dang_giao_dich,
        la_khach_hang=du_lieu.la_khach_hang,
        la_nha_cung_cap=du_lieu.la_nha_cung_cap,
        la_noi_bo=du_lieu.la_noi_bo,
        nhom_khach_hang=du_lieu.nhom_khach_hang,
        don_vi=du_lieu.don_vi,
        chuc_danh=du_lieu.chuc_danh,
        tab=du_lieu.tab,
        id=dt_id,
    )


# Tìm kiếm đối tác: /doi-tac?tu_khoa=abc&la_nha_cung_cap=true&la_khach_hang=true
# Bộ lọc loại: tick nhà cung cấp thì chỉ lấy nhà cung cấp, tick khách hàng thì chỉ lấy khách hàng,
# tick cả hai thì chỉ lấy đối tác có cả hai vai, không tick gì thì lấy tất cả.
# chi_dang_giao_dich=true thì bỏ qua đối tác đã ngừng giao dịch.
@app.get("/doi-tac")
def tim_kiem_dt(tu_khoa: str = "", la_nha_cung_cap: bool = False, la_khach_hang: bool = False,
                chi_dang_giao_dich: bool = False, la_noi_bo: bool = False):
    ket_noi = mo_ket_noi()
    try:
        return doi_tac.tim_kiem_doi_tac(ket_noi, tu_khoa, la_nha_cung_cap, la_khach_hang, chi_dang_giao_dich, la_noi_bo)
    finally:
        ket_noi.close()


# Xem chi tiết một đối tác theo id nội bộ: /doi-tac/1. Không thấy thì báo lỗi 404.
@app.get("/doi-tac/{dt_id}")
def xem_dt(dt_id: int):
    ket_noi = mo_ket_noi()
    try:
        dt = doi_tac.doc_doi_tac(ket_noi, dt_id, kem_tong_giao_dich=True)
    finally:
        ket_noi.close()
    if dt is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy đối tác.")
    return dt


# Thêm đối tác mới. Thành công trả về đối tác đã lưu (có id và mã NCCxxxx hoặc KHxxxx nếu được tự tạo).
# Vi phạm quy tắc (thiếu tên, không chọn loại nào, trùng mã...) thì trả lỗi 400 kèm câu giải thích.
@app.post("/doi-tac", status_code=201)
def them_dt(du_lieu: DoiTacNhap):
    dt = tao_dt_tu_du_lieu(du_lieu)
    try:
        doi_tac.luu_doi_tac_moi(dt)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return dt


# Sửa đối tác theo id nội bộ. Thành công trả về đối tác sau khi sửa.
@app.put("/doi-tac/{dt_id}")
def sua_dt(dt_id: int, du_lieu: DoiTacNhap):
    dt = tao_dt_tu_du_lieu(du_lieu, dt_id)
    try:
        doi_tac.luu_sua_doi_tac(dt)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return dt


# Xóa cứng một đối tác theo id nội bộ. Đã có phiếu nhập hoặc phiếu bán thì trả lỗi 400
# "Không thể xóa dữ liệu đã phát sinh."
@app.delete("/doi-tac/{dt_id}")
def xoa_dt(dt_id: int):
    try:
        doi_tac.xoa_doi_tac(dt_id)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return {"da_xoa": dt_id}


# ---------------------------------------------------------------------------
# Kho (chi nhánh)
# ---------------------------------------------------------------------------

# Hình dạng của một kho khi gửi lên. ma_kho để trống thì tự tạo KHOxxxx.
# trang_thai: "hoat_dong" hoặc "ngung_hoat_dong"
class KhoNhap(BaseModel):
    ten_kho: str
    ma_kho: str = ""
    dia_chi: str = ""
    trang_thai: str = "hoat_dong"


# Danh sách kho: /kho?tu_khoa=abc&chi_hoat_dong=true (tìm theo mã, tên hoặc địa chỉ)
@app.get("/kho")
def tim_kiem_kho(tu_khoa: str = "", chi_hoat_dong: bool = False):
    ket_noi = mo_ket_noi()
    try:
        return kho.tim_kiem_kho(ket_noi, tu_khoa, chi_hoat_dong)
    finally:
        ket_noi.close()


# Xem một kho: thông tin kho kèm danh sách sản phẩm trong kho (số lượng tồn, giá trị tồn, giá vốn bình quân)
@app.get("/kho/{kho_id}")
def xem_kho(kho_id: int):
    ket_noi = mo_ket_noi()
    try:
        chi_tiet = kho.doc_chi_tiet_kho(ket_noi, kho_id)
    finally:
        ket_noi.close()
    if chi_tiet is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy kho.")
    return chi_tiet


@app.post("/kho", status_code=201)
def them_kho(du_lieu: KhoNhap):
    k = kho.Kho(ten_kho=du_lieu.ten_kho, ma_kho=du_lieu.ma_kho, dia_chi=du_lieu.dia_chi,
                trang_thai=du_lieu.trang_thai)
    try:
        kho.luu_kho_moi(k)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return k


@app.put("/kho/{kho_id}")
def sua_kho(kho_id: int, du_lieu: KhoNhap):
    k = kho.Kho(ten_kho=du_lieu.ten_kho, ma_kho=du_lieu.ma_kho, dia_chi=du_lieu.dia_chi,
                trang_thai=du_lieu.trang_thai, id=kho_id)
    try:
        kho.luu_sua_kho(k)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return k


# Thêm sản phẩm vào danh sách sản phẩm của kho (kho do người dùng thêm). Gửi {"san_pham_ids": [1, 2]}.
# Kho mặc định luôn có đầy đủ sản phẩm nên trả lỗi 400. Trả về chi tiết kho sau khi thêm.
class KhoThemSanPhamNhap(BaseModel):
    san_pham_ids: list[int]


@app.post("/kho/{kho_id}/san-pham")
def them_san_pham_vao_kho(kho_id: int, du_lieu: KhoThemSanPhamNhap):
    try:
        kho.them_san_pham_vao_kho(kho_id, du_lieu.san_pham_ids)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return xem_kho(kho_id)


# Các sản phẩm của hàng hóa chưa có trong kho (để chọn thêm)
@app.get("/kho/{kho_id}/san-pham-co-the-them")
def xem_san_pham_co_the_them(kho_id: int):
    ket_noi = mo_ket_noi()
    try:
        ket_qua = kho.cac_san_pham_co_the_them(ket_noi, kho_id)
    finally:
        ket_noi.close()
    if ket_qua is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy kho.")
    return ket_qua


# Bỏ một sản phẩm khỏi kho (không xóa sản phẩm ở hàng hóa). Kho mặc định, hoặc sản phẩm đã có phát sinh
# trong kho (phiếu nhập, phiếu bán), thì trả lỗi 400.
@app.delete("/kho/{kho_id}/san-pham/{san_pham_id}")
def xoa_san_pham_khoi_kho(kho_id: int, san_pham_id: int):
    try:
        kho.xoa_san_pham_khoi_kho(kho_id, san_pham_id)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return {"da_xoa": san_pham_id}


# Xóa cứng kho. Kho mặc định, hoặc kho đã có phiếu nhập hoặc phiếu bán, thì trả lỗi 400.
@app.delete("/kho/{kho_id}")
def xoa_kho(kho_id: int):
    try:
        kho.xoa_kho(kho_id)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return {"da_xoa": kho_id}


# ---------------------------------------------------------------------------
# Phiếu nhập và tồn kho
# ---------------------------------------------------------------------------

# Hình dạng của một dòng hàng khi gửi lên. Không có hệ số quy đổi:
# máy chủ tự lấy hệ số từ sản phẩm. Các trường thiếu thì để mặc định,
# để phần nghiệp vụ báo lỗi bằng câu tiếng Việt.
class DongPhieuNhapNhap(BaseModel):
    san_pham_id: int | None = None
    so_luong: float = 0
    ten_don_vi: str = ""
    don_gia: float = 0
    chiet_khau_phan_tram: float = 0


# Hình dạng của một phiếu nhập khi gửi lên
class PhieuNhapNhap(BaseModel):
    nha_cung_cap_id: int | None = None
    # Kho nhận hàng; để trống là kho mặc định (khi sửa: giữ kho cũ)
    kho_id: int | None = None
    cac_dong: list[DongPhieuNhapNhap] = []
    loai_chiet_khau: str = "phan_tram"
    gia_tri_chiet_khau: float = 0
    # True là "Thanh toán ngay" (hoàn thành thì tự tạo phiếu chi), False là "Chưa thanh toán"
    thanh_toan_ngay: bool = False


# Đổi dữ liệu gửi lên thành object PhieuNhap của phần nghiệp vụ.
# phieu_id có giá trị khi sửa, là None khi thêm mới.
def tao_phieu_tu_du_lieu(du_lieu, phieu_id=None):
    return phieu_nhap.PhieuNhap(
        # Không chọn nhà cung cấp thì ghi vào "Nhà cung cấp lẻ"
        nha_cung_cap_id=du_lieu.nha_cung_cap_id or phieu_nhap.lay_ncc_le(),
        kho_id=du_lieu.kho_id,
        cac_dong=[
            phieu_nhap.DongPhieuNhap(
                san_pham_id=dong.san_pham_id,
                so_luong=dong.so_luong,
                ten_don_vi=dong.ten_don_vi,
                don_gia=dong.don_gia,
                chiet_khau_phan_tram=dong.chiet_khau_phan_tram,
            )
            for dong in du_lieu.cac_dong
        ],
        loai_chiet_khau=du_lieu.loai_chiet_khau,
        gia_tri_chiet_khau=du_lieu.gia_tri_chiet_khau,
        thanh_toan_ngay=du_lieu.thanh_toan_ngay,
        id=phieu_id,
    )


# Tìm phiếu nhập: /phieu-nhap?tu_khoa=nk&trang_thai=hoan_thanh
# Không có tu_khoa thì lấy tất cả; không có trang_thai thì lấy mọi trạng thái. Phiếu mới nhất xếp trước.
@app.get("/phieu-nhap")
def tim_kiem_phieu_nhap(tu_khoa: str = "", trang_thai: str = ""):
    ket_noi = mo_ket_noi()
    try:
        danh_sach = phieu_nhap.tim_kiem_phieu(ket_noi, tu_khoa, trang_thai)
    finally:
        # Dù thành công hay lỗi đều đóng kết nối
        ket_noi.close()
    return [phieu.thanh_dict() for phieu in danh_sach]


# Xem chi tiết một phiếu nhập theo id nội bộ: /phieu-nhap/1. Không thấy thì báo lỗi 404.
@app.get("/phieu-nhap/{phieu_id}")
def xem_phieu_nhap(phieu_id: int):
    ket_noi = mo_ket_noi()
    try:
        phieu = phieu_nhap.doc_phieu(ket_noi, phieu_id)
    finally:
        ket_noi.close()
    if phieu is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiếu nhập.")
    return phieu.thanh_dict()


# Thêm phiếu nhập mới (luôn ở trạng thái đặt hàng). Vi phạm quy tắc thì trả lỗi 400.
@app.post("/phieu-nhap", status_code=201)
def them_phieu_nhap(du_lieu: PhieuNhapNhap):
    phieu = tao_phieu_tu_du_lieu(du_lieu)
    try:
        phieu_nhap.luu_phieu_moi(phieu)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return phieu.thanh_dict()


# Sửa phiếu nhập (chỉ phiếu đang đặt hàng; phiếu hoàn thành phải Mở lại trước)
@app.put("/phieu-nhap/{phieu_id}")
def sua_phieu_nhap(phieu_id: int, du_lieu: PhieuNhapNhap):
    phieu = tao_phieu_tu_du_lieu(du_lieu, phieu_id)
    try:
        phieu_nhap.luu_sua_phieu(phieu)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return phieu.thanh_dict()


# Đổi trạng thái phiếu rồi trả về phiếu sau khi đổi (dùng chung cho 3 đường dẫn bên dưới)
def doi_trang_thai(phieu_id, trang_thai_moi):
    try:
        phieu = phieu_nhap.doi_trang_thai_phieu(phieu_id, trang_thai_moi)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return phieu.thanh_dict()


# Hoàn thành phiếu: tồn kho tăng theo phiếu
@app.post("/phieu-nhap/{phieu_id}/hoan-thanh")
def hoan_thanh_phieu_nhap(phieu_id: int):
    return doi_trang_thai(phieu_id, "hoan_thanh")


# Mở lại phiếu đã hoàn thành để sửa: tồn kho trừ lại
@app.post("/phieu-nhap/{phieu_id}/mo-lai")
def mo_lai_phieu_nhap(phieu_id: int):
    return doi_trang_thai(phieu_id, "dat_hang")


# Xóa hẳn phiếu nhập (chỉ phiếu Đặt hàng hoặc Đã hủy; phiếu Hoàn thành phải mở lại trước)
@app.delete("/phieu-nhap/{phieu_id}")
def xoa_phieu_nhap(phieu_id: int, kem_chung_tu: bool = False):
    try:
        phieu_nhap.xoa_phieu(phieu_id, kem_chung_tu)
    except chung_tu.CanXacNhan as loi:
        raise HTTPException(status_code=409, detail=str(loi))
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return {"da_xoa": True}


# Chứng từ phát sinh (phiếu chi, trả hàng) của một phiếu nhập; phiếu bán ở đường dẫn tương tự bên dưới
@app.get("/phieu-nhap/{phieu_id}/chung-tu")
def chung_tu_cua_phieu_nhap(phieu_id: int):
    ket_noi = mo_ket_noi()
    try:
        return chung_tu.liet_ke(ket_noi, "phieu_nhap", phieu_id)
    finally:
        ket_noi.close()


@app.get("/phieu-ban/{phieu_id}/chung-tu")
def chung_tu_cua_phieu_ban(phieu_id: int):
    ket_noi = mo_ket_noi()
    try:
        return chung_tu.liet_ke(ket_noi, "phieu_ban", phieu_id)
    finally:
        ket_noi.close()


# Hủy phiếu đang đặt hàng (phiếu hủy vẫn nằm trong danh sách; muốn xóa hẳn dùng DELETE bên trên)
@app.post("/phieu-nhap/{phieu_id}/huy")
def huy_phieu_nhap(phieu_id: int):
    # Hủy thẳng từ danh sách: phiếu đã hoàn thành thì mở lại (tồn kho trừ lại) rồi hủy; mở lại bị chặn thì giữ nguyên phiếu
    ket_noi = mo_ket_noi()
    try:
        hien_tai = phieu_nhap.doc_phieu(ket_noi, phieu_id)
    finally:
        ket_noi.close()
    if hien_tai is not None and hien_tai.trang_thai == "hoan_thanh":
        doi_trang_thai(phieu_id, "dat_hang")
    return doi_trang_thai(phieu_id, "da_huy")


# Xem tồn kho: danh sách các sản phẩm đã có phiếu hoàn thành, tồn tính theo đơn vị chính.
# /ton-kho là tất cả các kho cộng lại; /ton-kho?kho_id=2 chỉ tính kho đó.
@app.get("/ton-kho")
def xem_ton_kho(kho_id: int | None = None):
    ket_noi = mo_ket_noi()
    try:
        ton = ton_kho.tinh_ton_kho(ket_noi, kho_id)
    finally:
        ket_noi.close()
    return [{"san_pham_id": san_pham_id, "ton": so_luong} for san_pham_id, so_luong in ton.items()]


# Giá vốn bình quân và gợi ý nhập gần nhất của các sản phẩm đã có phiếu nhập hoàn thành: /gia-von.
# Mỗi dòng gồm id sản phẩm, giá vốn (tính cho 1 đơn vị chính, hiện trên dòng chính của bảng giá)
# và thông tin lần nhập gần nhất (dùng cho khung note gợi ý). Sản phẩm chưa nhập hàng thì không có dòng.
@app.get("/gia-von")
def xem_gia_von():
    ket_noi = mo_ket_noi()
    try:
        gia_von_cac_sp = gia_von.tinh_gia_von(ket_noi)
        goi_y_cac_sp = gia_von.goi_y_nhap_gan_nhat(ket_noi)
    finally:
        ket_noi.close()
    return [
        {"san_pham_id": san_pham_id, "gia_von": gia, "goi_y": goi_y_cac_sp.get(san_pham_id)}
        for san_pham_id, gia in gia_von_cac_sp.items()
    ]


# ---------------------------------------------------------------------------
# Bảng giá
# ---------------------------------------------------------------------------

# Hình dạng khi thêm hoặc đổi tên một bảng giá
class BangGiaNhap(BaseModel):
    ten_bang_gia: str = ""
    # "Tính theo kho": giá vốn trong bảng giá lấy từ kho này. Để trống: thêm mới thì là kho mặc định, sửa thì giữ kho cũ.
    kho_id: int | None = None


# Hình dạng khi đặt giá của một sản phẩm ở một đơn vị.
# ten_don_vi để trống là đơn vị chính. gia để trống (null) nghĩa là chưa nhập giá;
# khong_ban = true là cố ý không bán đơn vị này (chỉ dành cho đơn vị quy đổi).
class DatGiaNhap(BaseModel):
    san_pham_id: int
    ten_don_vi: str = ""
    gia: float | None = None
    khong_ban: bool = False


# Hình dạng khi thêm một sản phẩm vào bảng giá tự tạo
class SanPhamTrongBangNhap(BaseModel):
    san_pham_id: int


# Đọc lại dòng của một sản phẩm trong bảng giá, kèm tổng số dòng đang lỗ (giá thấp hơn giá vốn).
# Sau mỗi lần sửa, trang dùng kết quả này để cập nhật đúng dòng đó và thanh thông báo.
def doc_dong_san_pham_trong_bang(bang_gia_id, san_pham_id):
    ket_noi = mo_ket_noi()
    try:
        noi_dung = bang_gia.doc_noi_dung_bang_gia(ket_noi, bang_gia_id)
    finally:
        ket_noi.close()
    dong = next((d for d in noi_dung["san_pham"] if d["san_pham_id"] == san_pham_id), None)
    return {"so_dong_lo": noi_dung["so_dong_lo"], "san_pham": dong}


# Danh sách các bảng giá: hai bảng mặc định lên trước, rồi các bảng tự tạo
@app.get("/bang-gia")
def tim_cac_bang_gia():
    ket_noi = mo_ket_noi()
    try:
        return bang_gia.doc_cac_bang_gia(ket_noi)
    finally:
        ket_noi.close()


# Nội dung một bảng giá: các sản phẩm kèm giá vốn, giá, bảng con đơn vị quy đổi, gợi ý và cờ báo lỗ
@app.get("/bang-gia/{bang_gia_id}")
def xem_bang_gia(bang_gia_id: int):
    ket_noi = mo_ket_noi()
    try:
        return bang_gia.doc_noi_dung_bang_gia(ket_noi, bang_gia_id)
    except ValueError as loi:
        raise HTTPException(status_code=404, detail=str(loi))
    finally:
        ket_noi.close()


# Thêm bảng giá tự tạo. Trùng tên hoặc thiếu tên thì trả lỗi 400 kèm câu giải thích.
@app.post("/bang-gia", status_code=201)
def them_bang_gia(du_lieu: BangGiaNhap):
    bg = bang_gia.BangGia(ten_bang_gia=du_lieu.ten_bang_gia, kho_id=du_lieu.kho_id)
    try:
        bang_gia.luu_bang_gia_moi(bg)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return bg


# Đổi tên bảng giá tự tạo (hai bảng mặc định không đổi tên được)
@app.put("/bang-gia/{bang_gia_id}")
def sua_bang_gia(bang_gia_id: int, du_lieu: BangGiaNhap):
    bg = bang_gia.BangGia(ten_bang_gia=du_lieu.ten_bang_gia, kho_id=du_lieu.kho_id, id=bang_gia_id)
    try:
        bang_gia.luu_sua_bang_gia(bg)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return bg


# Xóa bảng giá tự tạo cùng các giá bên trong (hai bảng mặc định không xóa được)
@app.delete("/bang-gia/{bang_gia_id}")
def xoa_bang_gia(bang_gia_id: int):
    try:
        bang_gia.xoa_bang_gia(bang_gia_id)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return {"da_xoa": bang_gia_id}


# Đặt giá cho một sản phẩm ở một đơn vị. Trả về dòng đã cập nhật của sản phẩm và tổng số dòng đang lỗ.
@app.put("/bang-gia/{bang_gia_id}/gia")
def dat_gia(bang_gia_id: int, du_lieu: DatGiaNhap):
    try:
        bang_gia.dat_gia_don_vi(
            bang_gia_id, du_lieu.san_pham_id, du_lieu.ten_don_vi, du_lieu.gia, du_lieu.khong_ban
        )
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return doc_dong_san_pham_trong_bang(bang_gia_id, du_lieu.san_pham_id)


# Thêm một sản phẩm vào bảng giá tự tạo (giá chưa nhập)
@app.post("/bang-gia/{bang_gia_id}/san-pham", status_code=201)
def them_san_pham_vao_bang(bang_gia_id: int, du_lieu: SanPhamTrongBangNhap):
    try:
        bang_gia.them_san_pham_vao_bang_gia(bang_gia_id, du_lieu.san_pham_id)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return doc_dong_san_pham_trong_bang(bang_gia_id, du_lieu.san_pham_id)


# Bớt một sản phẩm khỏi bảng giá tự tạo, xóa luôn các giá của nó trong bảng này
@app.delete("/bang-gia/{bang_gia_id}/san-pham/{san_pham_id}")
def bot_san_pham_khoi_bang(bang_gia_id: int, san_pham_id: int):
    try:
        bang_gia.bot_san_pham_khoi_bang_gia(bang_gia_id, san_pham_id)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return doc_dong_san_pham_trong_bang(bang_gia_id, san_pham_id)


    # Hình dạng các lựa chọn của form Tính giá (dùng cho cả xem trước và áp dụng):
#   co_so: "gia_von" hoặc "niem_yet"; phep_tinh: "cong", "tru" hoặc "nhan";
#   kieu_so: "phan_tram" hoặc "gia_tri" (phép nhân thì "he_so"); gia_tri: con số nhập vào;
#   san_pham_ids: chỉ tính cho các sản phẩm này (để trống là mọi sản phẩm trong bảng);
#   ca_don_vi_quy_doi: tính cả đơn vị quy đổi; lam_tron: 1, 100 hoặc 1000 đồng
class TinhGiaNhap(BaseModel):
    co_so: str = "gia_von"
    phep_tinh: str = "cong"
    kieu_so: str = "phan_tram"
    gia_tri: float | None = None
    san_pham_ids: list[int] | None = None
    ca_don_vi_quy_doi: bool = False
    lam_tron: int = 1


# Xem trước form Tính giá: tính giá mới cho các dòng của bảng giá, KHÔNG ghi gì vào cơ sở dữ liệu.
# Trả về từng dòng (giá cũ, giá mới, lý do bỏ qua nếu có) và bảng tổng kết.
@app.post("/bang-gia/{bang_gia_id}/tinh-gia/xem-truoc")
def api_xem_truoc_tinh_gia(bang_gia_id: int, du_lieu: TinhGiaNhap):
    ket_noi = mo_ket_noi()
    try:
        return bang_gia.tinh_gia_hang_loat(
            ket_noi, bang_gia_id, du_lieu.co_so, du_lieu.phep_tinh, du_lieu.kieu_so, du_lieu.gia_tri,
            du_lieu.san_pham_ids, du_lieu.ca_don_vi_quy_doi, du_lieu.lam_tron,
        )
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    finally:
        ket_noi.close()


# Áp dụng form Tính giá: tính như xem trước rồi ghi giá mới vào bảng giá, tất cả trong một lần
# (có lỗi thì không ghi gì cả). Trả về kết quả tính, giống xem trước.
@app.post("/bang-gia/{bang_gia_id}/tinh-gia/ap-dung")
def api_ap_dung_tinh_gia(bang_gia_id: int, du_lieu: TinhGiaNhap):
    try:
        return bang_gia.ap_dung_tinh_gia(
            bang_gia_id, du_lieu.co_so, du_lieu.phep_tinh, du_lieu.kieu_so, du_lieu.gia_tri,
            du_lieu.san_pham_ids, du_lieu.ca_don_vi_quy_doi, du_lieu.lam_tron,
        )
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))


    # ---------------------------------------------------------------------------
# Bảng định mức giá
# ---------------------------------------------------------------------------

# Hình dạng của một công thức (một mức) trong bảng định mức giá.
#   so_luong: từ số lượng này (đơn vị chính) trở lên thì áp dụng công thức;
#   phep_tinh: "cong", "tru" hoặc "nhan"; kieu_so: "phan_tram" hoặc "gia_tri" (phép nhân thì "he_so").
# Các trường thiếu thì để mặc định, để phần nghiệp vụ báo lỗi bằng câu tiếng Việt.
class CongThucNhap(BaseModel):
    so_luong: float | None = None
    phep_tinh: str = "tru"
    kieu_so: str = "gia_tri"
    gia_tri: float | None = None


# Hình dạng khi thêm hoặc sửa một bảng định mức giá: nhãn hàng, phân loại,
# danh sách công thức (nhiều mức) và danh sách sản phẩm được áp dụng
# (các sản phẩm phải thuộc đúng nhãn hàng và phân loại đã chọn).
class DinhMucNhap(BaseModel):
    nhan_hang: str = ""
    phan_loai: str = ""
    cac_cong_thuc: list[CongThucNhap] = []
    san_pham_ids: list[int] = []


# Đổi dữ liệu gửi lên thành object DinhMucGia (kèm các object CongThucDinhMuc) của phần nghiệp vụ.
# dinh_muc_id có giá trị khi sửa, là None khi thêm mới.
def tao_dinh_muc_tu_du_lieu(du_lieu, dinh_muc_id=None):
    return dinh_muc_gia.DinhMucGia(
        nhan_hang=du_lieu.nhan_hang,
        phan_loai=du_lieu.phan_loai,
        cac_cong_thuc=[
            dinh_muc_gia.CongThucDinhMuc(ct.so_luong, ct.phep_tinh, ct.kieu_so, ct.gia_tri)
            for ct in du_lieu.cac_cong_thuc
        ],
        san_pham_ids=list(du_lieu.san_pham_ids),
        id=dinh_muc_id,
    )


# Đọc lại một bảng định mức (kèm sản phẩm) để trả về sau khi thêm hoặc sửa
def doc_dinh_muc_de_tra_ve(dinh_muc_id):
    ket_noi = mo_ket_noi()
    try:
        return dinh_muc_gia.doc_mot_dinh_muc(ket_noi, dinh_muc_id)
    finally:
        ket_noi.close()


# Danh sách các bảng định mức, mỗi bảng kèm sản phẩm của nó
@app.get("/dinh-muc-gia")
def tim_cac_dinh_muc():
    ket_noi = mo_ket_noi()
    try:
        return dinh_muc_gia.doc_cac_dinh_muc(ket_noi)
    finally:
        ket_noi.close()


# Các cặp (nhãn hàng, phân loại) đang có ở sản phẩm, dùng cho hai ô chọn của form thêm định mức.
# (Hai đường dẫn tĩnh này đặt trước các đường dẫn có {dinh_muc_id}.)
@app.get("/dinh-muc-gia/nhan-hang")
def tim_nhan_hang_phan_loai():
    ket_noi = mo_ket_noi()
    try:
        return dinh_muc_gia.doc_cac_nhan_hang_phan_loai(ket_noi)
    finally:
        ket_noi.close()


# Sản phẩm của một phân loại trong một nhãn hàng, kèm bảng định mức đang chứa nó (nếu có):
# /dinh-muc-gia/san-pham?nhan_hang=Nước xả COMFORT&phan_loai=Nước xả COMFORT DÂY
@app.get("/dinh-muc-gia/san-pham")
def tim_san_pham_cua_phan_loai(nhan_hang: str = "", phan_loai: str = ""):
    ket_noi = mo_ket_noi()
    try:
        return dinh_muc_gia.doc_san_pham_cua_phan_loai(ket_noi, nhan_hang, phan_loai)
    finally:
        ket_noi.close()


# Thêm bảng định mức. Vi phạm quy tắc (thiếu sản phẩm, sản phẩm đã có ở bảng khác...) thì trả lỗi 400
# kèm câu giải thích và không ghi gì.
@app.post("/dinh-muc-gia", status_code=201)
def them_dinh_muc(du_lieu: DinhMucNhap):
    dm = tao_dinh_muc_tu_du_lieu(du_lieu)
    try:
        dinh_muc_gia.luu_dinh_muc_moi(dm)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return doc_dinh_muc_de_tra_ve(dm.id)


# Sửa bảng định mức (nhãn hàng và phân loại bị khóa; sửa được số lượng, công thức, sản phẩm)
@app.put("/dinh-muc-gia/{dinh_muc_id}")
def sua_dinh_muc(dinh_muc_id: int, du_lieu: DinhMucNhap):
    dm = tao_dinh_muc_tu_du_lieu(du_lieu, dinh_muc_id)
    try:
        dinh_muc_gia.luu_sua_dinh_muc(dm)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return doc_dinh_muc_de_tra_ve(dinh_muc_id)


# Xóa bảng định mức; các sản phẩm của nó được tự do để vào bảng khác
@app.delete("/dinh-muc-gia/{dinh_muc_id}")
def xoa_dinh_muc(dinh_muc_id: int):
    try:
        dinh_muc_gia.xoa_dinh_muc(dinh_muc_id)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return {"da_xoa": dinh_muc_id}


# ---------------------------------------------------------------------------
# Phiếu bán (phần 1: đầu phiếu)
# ---------------------------------------------------------------------------

# Hình dạng của một dòng hàng khi lưu phiếu bán:
#   ten_don_vi để trống là đơn vị chính, còn lại là tên đơn vị quy đổi (thùng, lốc...);
#   don_gia để trống (null) là lấy giá bảng giá bán lẻ hiện tại, có số thì dùng đúng số đó.
class DongPhieuBanNhap(BaseModel):
    san_pham_id: int
    so_luong: float | None = None
    ten_don_vi: str = ""
    # don_gia: có số là giá gõ tay (dòng ra khỏi khối định mức). Để trống (null) là giá bảng giá:
    # dòng đã lưu giữ giá bảng giá cũ, dòng mới lấy giá hiện tại.
    don_gia: float | None = None
    # true là lấy lại giá bảng giá hiện tại cho dòng này (xóa trắng ô giá, nút Cập nhật)
    lam_moi_gia: bool = False
    # Chiết khấu của dòng (tính trên mỗi đơn vị): "phan_tram" hoặc "gia_tri", và ghi chú riêng của dòng
    chiet_khau_kieu: str = "phan_tram"
    chiet_khau_gia_tri: float = 0
    ghi_chu: str = ""

# Hình dạng của một phiếu bán khi gửi lên. khach_hang_id để trống (null) nghĩa là bán cho người tiêu dùng.
# Mã phiếu, ngày giờ và trạng thái do máy chủ tự điền.
class PhieuBanNhap(BaseModel):
    khach_hang_id: int | None = None
    ghi_chu: str = ""

    # Kho chung của phiếu (null là kho mặc định; khi sửa là giữ kho cũ)
    kho_id: int | None = None
    # Chiết khấu cả hóa đơn: kiểu "phan_tram" hoặc "gia_tri" và giá trị (trống: phiếu mới không chiết khấu, khi sửa giữ cũ)
    chiet_khau_kieu: str | None = None
    chiet_khau_gia_tri: float | None = None
    # Thanh toán: "tien_mat" hoặc "chuyen_khoan" và tiền khách trả (trống: phiếu mới tiền mặt, 0 đồng; khi sửa giữ cũ)
    hinh_thuc_thanh_toan: str | None = None
    khach_tra: float | None = None
    # True là "Thu tiền ngay" (hoàn thành thì tự tạo phiếu thu), False là "Chưa thu tiền" (trống: mới là chưa, sửa giữ cũ)
    thu_tien_ngay: bool | None = None
    # True: bỏ chọn kho xuất (về "chưa chọn kho xuất"). Đã chọn kho thì mọi sản phẩm trên phiếu phải thuộc kho đó.
    bo_chon_kho: bool = False

    # Bảng giá của phiếu: giá các dòng lấy từ bảng này (null là bảng giá bán lẻ mặc định; khi sửa là giữ bảng cũ).
    # Chỉ bảng giá bán lẻ mặc định mới áp dụng định mức giá.
    bang_gia_id: int | None = None

    # Ngày giờ của phiếu, sửa được: "2026-12-19 11:30" hoặc "2026-12-19T11:30". Trống: phiếu mới lấy giờ hiện tại,
    # khi sửa giữ ngày giờ cũ.
    ngay_gio: str = ""

    # Trạng thái sau khi lưu: "dat_hang" hoặc "hoan_thanh". Trống: phiếu mới là Đặt hàng, khi sửa giữ trạng thái cũ.
    # Phiếu đang Hoàn thành muốn sửa thì gửi "dat_hang" (mở lại và sửa trong cùng lần lưu).
    trang_thai: str | None = None

    # Loại hình: "ban_si" (bán sỉ, không áp dụng định mức giá) hoặc "nguoi_tieu_dung". Trống: phiếu mới là
    # "nguoi_tieu_dung", khi sửa thì giữ loại hình cũ.
    loai_hinh: str | None = None

    # Danh sách dòng hàng. Không gửi (null) là giữ nguyên dòng hàng đã lưu; gửi danh sách (kể cả rỗng)
    # là thay toàn bộ dòng hàng của phiếu bằng danh sách này.
    cac_dong: list[DongPhieuBanNhap] | None = None

    # id các bảng định mức đang tick "không áp dụng" (khối vẫn giữ nhưng không giảm giá)
    cac_khoi_khong_ap_dung: list[int] | None = None
    # true là làm mới cả các mức định mức theo bảng định mức hiện tại (nút Cập nhật)
    lam_moi_dinh_muc: bool = False

# Đọc lại một phiếu bán (kèm mã và tên khách hàng) để trả về sau khi thêm, sửa hoặc hủy
def doc_phieu_ban_de_tra_ve(phieu_id):
    ket_noi = mo_ket_noi()
    try:
        return phieu_ban.doc_phieu_ban(ket_noi, phieu_id)
    finally:
        ket_noi.close()

# Đổi danh sách dòng hàng gửi lên thành các object DongPhieuBan của phần nghiệp vụ (None là không đụng đến dòng hàng)
def tao_cac_dong_tu_du_lieu(du_lieu):
    if du_lieu.cac_dong is None:
        return None
    return [
        phieu_ban.DongPhieuBan(d.san_pham_id, d.so_luong, d.ten_don_vi, d.don_gia, d.lam_moi_gia,
                               d.chiet_khau_kieu, d.chiet_khau_gia_tri, d.ghi_chu)
        for d in du_lieu.cac_dong
    ]

# Tìm kiếm phiếu bán, mới nhất lên trước: /phieu-ban?tu_khoa=abc&trang_thai=dat_hang
# tu_khoa tìm trong mã phiếu, mã và tên khách hàng, ghi chú. trang_thai để trống là lấy mọi trạng thái
# (dat_hang, hoan_thanh hoặc da_huy).
@app.get("/phieu-ban")
def tim_cac_phieu_ban(tu_khoa: str = "", trang_thai: str = ""):
    ket_noi = mo_ket_noi()
    try:
        return phieu_ban.tim_kiem_phieu_ban(ket_noi, tu_khoa, trang_thai)
    finally:
        ket_noi.close()


# Xem một phiếu bán theo id nội bộ: /phieu-ban/1. Không thấy thì báo lỗi 404.
@app.get("/phieu-ban/{phieu_id}")
def xem_phieu_ban(phieu_id: int):
    phieu = doc_phieu_ban_de_tra_ve(phieu_id)
    if phieu is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiếu bán.")
    phieu["nguoi_lap_ten"] = pham_vi.ten_nguoi_lap("phieu_ban", phieu_id)    # in lên phiếu giao nhận & thanh toán
    return phieu


# Thêm phiếu bán mới: tự tạo mã phiếu BHddmmyy-xxxx, ghi ngày giờ lúc tạo, trạng thái Đặt hàng.
# Vi phạm quy tắc (khách hàng không hợp lệ...) thì trả lỗi 400 kèm câu giải thích và không ghi gì.
# Nhân viên bán hàng chỉ được sửa giá / nhập chiết khấu khi Admin bật trong Cài đặt (Admin và Kế toán luôn được)
def kiem_tra_quyen_khi_ban(request: Request, du_lieu):
    if request.state.nguoi_dung["vai_tro"] != "ban_hang":
        return
    cai = cai_dat.doc_tat_ca()
    cac_dong = du_lieu.cac_dong or []
    if not cai["nvbh_sua_gia"] and any(d.don_gia is not None for d in cac_dong):
        raise HTTPException(status_code=403, detail="Bạn không có quyền sửa giá khi bán. Hãy dùng giá trong bảng giá hoặc nhờ Admin bật quyền này trong Cài đặt.")
    if not cai["nvbh_chiet_khau"] and (any(d.chiet_khau_gia_tri for d in cac_dong) or (du_lieu.chiet_khau_gia_tri or 0) > 0):
        raise HTTPException(status_code=403, detail="Bạn không có quyền nhập chiết khấu hoặc giảm giá khi bán. Hãy nhờ Admin bật quyền này trong Cài đặt.")


@app.post("/phieu-ban", status_code=201)
def them_phieu_ban(du_lieu: PhieuBanNhap, request: Request):
    kiem_tra_quyen_khi_ban(request, du_lieu)
    phieu = phieu_ban.PhieuBan(
        khach_hang_id=du_lieu.khach_hang_id, ghi_chu=du_lieu.ghi_chu, loai_hinh=du_lieu.loai_hinh,
        kho_id=du_lieu.kho_id, bo_chon_kho=du_lieu.bo_chon_kho, chiet_khau_kieu=du_lieu.chiet_khau_kieu, chiet_khau_gia_tri=du_lieu.chiet_khau_gia_tri,
        hinh_thuc_thanh_toan=du_lieu.hinh_thuc_thanh_toan, khach_tra=du_lieu.khach_tra, thu_tien_ngay=du_lieu.thu_tien_ngay, bang_gia_id=du_lieu.bang_gia_id, ngay_gio=du_lieu.ngay_gio,
        trang_thai=du_lieu.trang_thai, cac_dong=tao_cac_dong_tu_du_lieu(du_lieu),
        cac_khoi_khong_ap_dung=du_lieu.cac_khoi_khong_ap_dung, lam_moi_dinh_muc=du_lieu.lam_moi_dinh_muc,
    )
    try:
        phieu_ban.luu_phieu_ban_moi(phieu)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return doc_phieu_ban_de_tra_ve(phieu.id)


# Sửa phiếu bán: ngày giờ, khách hàng, ghi chú, kho, bảng giá, dòng hàng (chỉ khi phiếu đang Đặt hàng; phiếu
# Hoàn thành thì gửi trang_thai = "dat_hang" để mở lại và sửa). Gửi trang_thai = "hoan_thanh" để lưu xong hoàn thành luôn.
@app.put("/phieu-ban/{phieu_id}")
def sua_phieu_ban(phieu_id: int, du_lieu: PhieuBanNhap, request: Request):
    kiem_tra_quyen_khi_ban(request, du_lieu)
    phieu = phieu_ban.PhieuBan(
        khach_hang_id=du_lieu.khach_hang_id, ghi_chu=du_lieu.ghi_chu, id=phieu_id, loai_hinh=du_lieu.loai_hinh,
        kho_id=du_lieu.kho_id, bo_chon_kho=du_lieu.bo_chon_kho, chiet_khau_kieu=du_lieu.chiet_khau_kieu, chiet_khau_gia_tri=du_lieu.chiet_khau_gia_tri,
        hinh_thuc_thanh_toan=du_lieu.hinh_thuc_thanh_toan, khach_tra=du_lieu.khach_tra, thu_tien_ngay=du_lieu.thu_tien_ngay, bang_gia_id=du_lieu.bang_gia_id, ngay_gio=du_lieu.ngay_gio,
        trang_thai=du_lieu.trang_thai, cac_dong=tao_cac_dong_tu_du_lieu(du_lieu),
        cac_khoi_khong_ap_dung=du_lieu.cac_khoi_khong_ap_dung, lam_moi_dinh_muc=du_lieu.lam_moi_dinh_muc,
    )
    try:
        phieu_ban.luu_sua_phieu_ban(phieu)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return doc_phieu_ban_de_tra_ve(phieu_id)


# Đổi trạng thái phiếu bán không kèm sửa nội dung: {"trang_thai": "hoan_thanh" | "dat_hang" | "da_huy"}.
# Đặt hàng sang Hoàn thành hoặc Hủy; Hoàn thành mở lại về Đặt hàng; Đã hủy là cuối.
class DoiTrangThaiNhap(BaseModel):
    trang_thai: str

@app.post("/phieu-ban/{phieu_id}/trang-thai")
def api_doi_trang_thai_phieu_ban(phieu_id: int, du_lieu: DoiTrangThaiNhap):
    try:
        return phieu_ban.doi_trang_thai_phieu_ban(phieu_id, du_lieu.trang_thai)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))


# Xóa phiếu bán ở mọi trạng thái; còn phiếu thu thì hỏi lại (409) rồi xóa kèm
@app.delete("/phieu-ban/{phieu_id}")
def api_xoa_phieu_ban(phieu_id: int, kem_chung_tu: bool = False):
    try:
        phieu_ban.xoa_phieu_ban(phieu_id, kem_chung_tu)
    except chung_tu.CanXacNhan as loi:
        raise HTTPException(status_code=409, detail=str(loi))
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return {"da_xoa": True}


# Hủy phiếu bán. Phiếu hủy vẫn nằm trong danh sách với trạng thái Đã hủy; muốn xóa hẳn dùng DELETE bên trên.
@app.post("/phieu-ban/{phieu_id}/huy")
def api_huy_phieu_ban(phieu_id: int):
    try:
        return phieu_ban.huy_phieu_ban(phieu_id)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))


# Tìm sản phẩm để thêm vào dòng hàng của phiếu bán lẻ: /ban-hang/tim-san-pham?tu_khoa=abc
# Gõ tên hoặc mã (mã sản phẩm hoặc mã đơn vị quy đổi); khớp đúng nguyên mã (quét máy) thì xếp lên đầu.
# Chỉ lấy sản phẩm đang bán. Mỗi sản phẩm kèm các đơn vị bán được và giá bán lẻ hiện tại của từng đơn vị.
@app.get("/ban-hang/tim-san-pham")
def tim_san_pham_de_ban(tu_khoa: str = "", bang_gia_id: int | None = None):
    ket_noi = mo_ket_noi()
    try:
        return phieu_ban.tim_san_pham_de_ban(ket_noi, tu_khoa, bang_gia_id=bang_gia_id)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    finally:
        ket_noi.close()


# Giá vốn bình quân và gợi ý nhập gần nhất của các sản phẩm trong dòng hàng phiếu bán:
# /ban-hang/gia-von?san_pham_ids=1,2,3
# Trả về {"1": {"gia_von": ..., "goi_y": ...}, ...}; sản phẩm chưa nhập hàng thì hai giá trị để trống (null).
@app.get("/ban-hang/gia-von")
def api_gia_von_cho_ban_hang(san_pham_ids: str = "", kho_id: int | None = None):
    # Chỉ lấy các id là số, bỏ qua chữ lạ
    cac_id = [int(phan) for phan in (p.strip() for p in san_pham_ids.split(",")) if phan.isdigit()]
    ket_noi = mo_ket_noi()
    try:
        return phieu_ban.doc_gia_von_cac_san_pham(ket_noi, cac_id, kho_id)
    finally:
        ket_noi.close()


# Hình dạng khi xin tính thử các dòng hàng của phiếu bán: giống lúc lưu phiếu, thêm phieu_id của phiếu đang sửa
# (để giữ ảnh chụp cũ của các dòng đã lưu; để trống nếu là phiếu mới)
class TinhDongHangNhap(BaseModel):
    phieu_id: int | None = None
    cac_dong: list[DongPhieuBanNhap] = []
    cac_khoi_khong_ap_dung: list[int] | None = None
    lam_moi_dinh_muc: bool = False
    # Bảng giá đang chọn trên form (trống: bảng của phiếu đang sửa, hoặc bảng giá bán lẻ mặc định nếu phiếu mới)
    bang_gia_id: int | None = None
    # Loại hình đang chọn trên form ("ban_si" thì không áp dụng định mức giá); trống: loại hình của phiếu đang sửa
    loai_hinh: str | None = None


# Tính thử các dòng hàng: giá sau giảm định mức, thành tiền, các khối định mức và tổng thanh toán,
# đúng như khi lưu phiếu nhưng KHÔNG ghi gì. Trang gọi mỗi khi số lượng, đơn vị hay giá thay đổi.
@app.post("/ban-hang/tinh-dong-hang")
def api_tinh_dong_hang(du_lieu: TinhDongHangNhap):
    cac_dong = [
        phieu_ban.DongPhieuBan(d.san_pham_id, d.so_luong, d.ten_don_vi, d.don_gia, d.lam_moi_gia,
                               d.chiet_khau_kieu, d.chiet_khau_gia_tri, d.ghi_chu)
        for d in du_lieu.cac_dong
    ]
    ket_noi = mo_ket_noi()
    try:
        return phieu_ban.xem_truoc_dong_hang(
            ket_noi, du_lieu.phieu_id, cac_dong, du_lieu.cac_khoi_khong_ap_dung, du_lieu.lam_moi_dinh_muc,
            du_lieu.bang_gia_id, du_lieu.loai_hinh,
        )
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    finally:
        ket_noi.close()


# ---------------------------------------------------------------------------
# Danh sách phiếu (chỉ đọc: gom phiếu nhập và phiếu bán)
# ---------------------------------------------------------------------------

# /danh-sach-phieu?tu_khoa=abc&loai=nhap_hang|ban_le|phieu_chi|phieu_thu&trang_thai=dat_hang|hoan_thanh|da_huy
@app.get("/danh-sach-phieu")
def liet_ke_danh_sach_phieu(request: Request, tu_khoa: str = "", loai: str = "", trang_thai: str = ""):
    ket_noi = mo_ket_noi()
    try:
        danh_sach = danh_sach_phieu.liet_ke_phieu(ket_noi, tu_khoa, loai, trang_thai)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    finally:
        ket_noi.close()
    # Kèm người lập, số lần sửa và việc nút Sửa / Xóa của người đang đăng nhập có bấm được không
    return quyen_phieu.bo_sung_danh_sach(danh_sach, request.state.nguoi_dung, pham_vi.BANG_THEO_LOAI_DANH_SACH)


# Lịch sử sửa của một phiếu: /danh-sach-phieu/lich-su?loai=nhap_hang|ban_le|phieu_chi|phieu_thu&id=12
@app.get("/danh-sach-phieu/lich-su")
def xem_lich_su_sua_phieu(request: Request, loai: str, id: int):
    bang = pham_vi.BANG_THEO_LOAI_DANH_SACH.get(loai)
    if bang is None:
        raise HTTPException(status_code=400, detail="Loại phiếu không hợp lệ.")
    nguoi = request.state.nguoi_dung
    if nguoi["vai_tro"] in pham_vi.VAI_TRO_CHI_THAY_PHIEU_CUA_MINH and pham_vi.la_phieu_cua_toi(bang, id, nguoi["id"]) is not True:
        raise HTTPException(status_code=403, detail="Phiếu này không phải do bạn lập.")
    return quyen_phieu.doc_lich_su(bang, id)


# ---------------------------------------------------------------------------
# Phiếu chi (tab Chi của Thu & chi; cũng là nơi trả tiền cho phiếu nhập)
# ---------------------------------------------------------------------------

class PhieuChiNhap(BaseModel):
    # Chỉ dùng khi sửa: "da_huy" = hủy phiếu ngay trong form (bỏ qua các thay đổi khác); "hoan_thanh" hoặc để trống = lưu bình thường
    trang_thai: str = ""
    hang_muc: str = "chi_khac"
    gia_tri: float = 0
    # Để trống thì lấy giờ hiện tại; dạng 2026-12-22 19:30 hoặc 2026-12-22T19:30
    ngay_gio: str = ""
    dien_giai: str = ""
    hinh_thuc: str = "tien_mat"
    nguoi_chi_id: int | None = None
    nguoi_chi_ten: str = ""
    nguoi_nhan_id: int | None = None
    nguoi_nhan_ten: str = ""
    # Phiếu nhập được trả tiền (chỉ khi thêm mới; sửa thì giữ liên kết cũ)
    phieu_nhap_id: int | None = None
    # Làm tròn / giảm trừ (tối đa 10.000 đ, chỉ khi trả nốt để phiếu nhập hết nợ)
    giam_tru: float = 0


def tao_phieu_chi_tu_du_lieu(du_lieu, phieu_id=None):
    return phieu_chi.PhieuChi(
        hang_muc=du_lieu.hang_muc, gia_tri=du_lieu.gia_tri, ngay_gio=du_lieu.ngay_gio, dien_giai=du_lieu.dien_giai,
        hinh_thuc=du_lieu.hinh_thuc, nguoi_chi_id=du_lieu.nguoi_chi_id, nguoi_chi_ten=du_lieu.nguoi_chi_ten,
        nguoi_nhan_id=du_lieu.nguoi_nhan_id, nguoi_nhan_ten=du_lieu.nguoi_nhan_ten,
        phieu_nhap_id=du_lieu.phieu_nhap_id, giam_tru=du_lieu.giam_tru, id=phieu_id,
    )


# /phieu-chi?tu_khoa=pc&trang_thai=hoan_thanh|da_huy&hang_muc=tra_tien_hang
@app.get("/phieu-chi")
def tim_kiem_phieu_chi(tu_khoa: str = "", trang_thai: str = "", hang_muc: str = ""):
    ket_noi = mo_ket_noi()
    try:
        return [p.thanh_dict() for p in phieu_chi.tim_kiem(ket_noi, tu_khoa, trang_thai, hang_muc)]
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    finally:
        ket_noi.close()


@app.get("/phieu-chi/{phieu_id}")
def xem_phieu_chi(phieu_id: int):
    ket_noi = mo_ket_noi()
    try:
        phieu = phieu_chi.doc_phieu_chi(ket_noi, phieu_id)
    finally:
        ket_noi.close()
    if phieu is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiếu chi.")
    return phieu.thanh_dict()


@app.post("/phieu-chi", status_code=201)
def them_phieu_chi(du_lieu: PhieuChiNhap):
    try:
        phieu = phieu_chi.them_phieu_chi(tao_phieu_chi_tu_du_lieu(du_lieu))
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return phieu.thanh_dict()


@app.put("/phieu-chi/{phieu_id}")
def sua_phieu_chi(phieu_id: int, du_lieu: PhieuChiNhap):
    if du_lieu.trang_thai not in ("", "hoan_thanh", "da_huy"):
        raise HTTPException(status_code=400, detail="Trạng thái không hợp lệ.")
    try:
        if du_lieu.trang_thai == "da_huy":
            # Đổi trạng thái sang Đã hủy ngay trong form: chỉ hủy phiếu đang hoàn thành, không lưu các thay đổi khác
            ket_noi = mo_ket_noi()
            try:
                hien_tai = phieu_chi.doc_phieu_chi(ket_noi, phieu_id)
            finally:
                ket_noi.close()
            if hien_tai is None:
                raise ValueError("Không tìm thấy phiếu chi.")
            if hien_tai.trang_thai == "da_huy":
                raise ValueError(f"Phiếu {hien_tai.ma_phieu} đã hủy rồi.")
            phieu_chi.xoa_phieu_chi(phieu_id)
            ket_noi = mo_ket_noi()
            try:
                return phieu_chi.doc_phieu_chi(ket_noi, phieu_id).thanh_dict()
            finally:
                ket_noi.close()
        phieu = phieu_chi.sua_phieu_chi(tao_phieu_chi_tu_du_lieu(du_lieu, phieu_id))
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return phieu.thanh_dict()


# Xóa: phiếu đang hoàn thành thì chuyển sang Đã hủy; phiếu đã hủy thì xóa hẳn
@app.delete("/phieu-chi/{phieu_id}")
def xoa_phieu_chi(phieu_id: int):
    try:
        ket_qua = phieu_chi.xoa_phieu_chi(phieu_id)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return {ket_qua: True}


# ---------------------------------------------------------------------------
# Phiếu thu (tab Thu của Thu & chi; cũng là nơi thu tiền cho phiếu bán). Làm giống phiếu chi.
# ---------------------------------------------------------------------------

class PhieuThuNhap(BaseModel):
    trang_thai: str = ""
    hang_muc: str = "thu_khac"
    gia_tri: float = 0
    # Để trống thì lấy giờ hiện tại; dạng 2026-12-22 19:30 hoặc 2026-12-22T19:30
    ngay_gio: str = ""
    dien_giai: str = ""
    hinh_thuc: str = "tien_mat"
    nguoi_thu_id: int | None = None
    nguoi_thu_ten: str = ""
    nguoi_nop_id: int | None = None
    nguoi_nop_ten: str = ""
    # Phiếu bán được thu tiền (chỉ khi thêm mới; sửa thì giữ liên kết cũ)
    phieu_ban_id: int | None = None
    # Làm tròn / giảm trừ (tối đa 10.000 đ, chỉ khi thu nốt để phiếu bán hết nợ)
    giam_tru: float = 0


def tao_phieu_thu_tu_du_lieu(du_lieu, phieu_id=None):
    return phieu_thu.PhieuThu(
        hang_muc=du_lieu.hang_muc, gia_tri=du_lieu.gia_tri, ngay_gio=du_lieu.ngay_gio, dien_giai=du_lieu.dien_giai,
        hinh_thuc=du_lieu.hinh_thuc, nguoi_thu_id=du_lieu.nguoi_thu_id, nguoi_thu_ten=du_lieu.nguoi_thu_ten,
        nguoi_nop_id=du_lieu.nguoi_nop_id, nguoi_nop_ten=du_lieu.nguoi_nop_ten,
        phieu_ban_id=du_lieu.phieu_ban_id, giam_tru=du_lieu.giam_tru, id=phieu_id,
    )


# /phieu-thu?tu_khoa=pt&trang_thai=hoan_thanh|da_huy&hang_muc=thu_tien_hang
@app.get("/phieu-thu")
def tim_kiem_phieu_thu(tu_khoa: str = "", trang_thai: str = "", hang_muc: str = ""):
    ket_noi = mo_ket_noi()
    try:
        return [p.thanh_dict() for p in phieu_thu.tim_kiem(ket_noi, tu_khoa, trang_thai, hang_muc)]
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    finally:
        ket_noi.close()


@app.get("/phieu-thu/{phieu_id}")
def xem_phieu_thu(phieu_id: int):
    ket_noi = mo_ket_noi()
    try:
        phieu = phieu_thu.doc_phieu_thu(ket_noi, phieu_id)
    finally:
        ket_noi.close()
    if phieu is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiếu thu.")
    return phieu.thanh_dict()


@app.post("/phieu-thu", status_code=201)
def them_phieu_thu(du_lieu: PhieuThuNhap):
    try:
        phieu = phieu_thu.them_phieu_thu(tao_phieu_thu_tu_du_lieu(du_lieu))
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return phieu.thanh_dict()


@app.put("/phieu-thu/{phieu_id}")
def sua_phieu_thu(phieu_id: int, du_lieu: PhieuThuNhap):
    if du_lieu.trang_thai not in ("", "hoan_thanh", "da_huy"):
        raise HTTPException(status_code=400, detail="Trạng thái không hợp lệ.")
    try:
        if du_lieu.trang_thai == "da_huy":
            # Đổi trạng thái sang Đã hủy ngay trong form: chỉ hủy phiếu đang hoàn thành, không lưu các thay đổi khác
            ket_noi = mo_ket_noi()
            try:
                hien_tai = phieu_thu.doc_phieu_thu(ket_noi, phieu_id)
            finally:
                ket_noi.close()
            if hien_tai is None:
                raise ValueError("Không tìm thấy phiếu thu.")
            if hien_tai.trang_thai == "da_huy":
                raise ValueError(f"Phiếu {hien_tai.ma_phieu} đã hủy rồi.")
            phieu_thu.xoa_phieu_thu(phieu_id)
            ket_noi = mo_ket_noi()
            try:
                return phieu_thu.doc_phieu_thu(ket_noi, phieu_id).thanh_dict()
            finally:
                ket_noi.close()
        phieu = phieu_thu.sua_phieu_thu(tao_phieu_thu_tu_du_lieu(du_lieu, phieu_id))
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return phieu.thanh_dict()


# Xóa: phiếu đang hoàn thành thì chuyển sang Đã hủy; phiếu đã hủy thì xóa hẳn
@app.delete("/phieu-thu/{phieu_id}")
def xoa_phieu_thu(phieu_id: int):
    try:
        ket_qua = phieu_thu.xoa_phieu_thu(phieu_id)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    return {ket_qua: True}


# ---------------------------------------------------------------------------
# Công nợ: loai là phai_thu (khách hàng nợ mình) hoặc phai_chi (mình nợ nhà cung cấp)
# ---------------------------------------------------------------------------

class PhanBoNhap(BaseModel):
    phieu_id: int
    gia_tri: float = 0
    # Làm tròn / giảm trừ (tối đa 10.000 đ, chỉ khi khoản này trả nốt để phiếu hết nợ)
    giam_tru: float = 0


class XemTruocCongNoNhap(BaseModel):
    # None là khách lẻ (phiếu bán không chọn khách)
    doi_tac_id: int | None = None
    so_tien: float = 0


class ThanhToanCongNoNhap(BaseModel):
    doi_tac_id: int | None = None
    # Nhập số tiền thì chia theo phiếu cũ trước; hoặc gửi phan_bo (đã chỉnh tay) thay cho số tiền
    so_tien: float | None = None
    phan_bo: list[PhanBoNhap] | None = None
    ngay_gio: str = ""
    hinh_thuc: str = "tien_mat"
    # Người thu (phải thu) hoặc người chi (phải chi): chọn nhân viên hoặc nhập tay
    nguoi_id: int | None = None
    nguoi_ten: str = ""
    dien_giai: str = ""


# /cong-no/phai_thu?tu_khoa=an
@app.get("/cong-no/{loai}")
def xem_cong_no(loai: str, tu_khoa: str = ""):
    ket_noi = mo_ket_noi()
    try:
        return cong_no.danh_sach_cong_no(ket_noi, loai, tu_khoa)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    finally:
        ket_noi.close()


# Xem trước cách chia một số tiền cho các phiếu của đối tác (chưa ghi gì)
@app.post("/cong-no/{loai}/xem-truoc")
def xem_truoc_cong_no(loai: str, du_lieu: XemTruocCongNoNhap):
    ket_noi = mo_ket_noi()
    try:
        return cong_no.xem_truoc(ket_noi, loai, du_lieu.doi_tac_id, du_lieu.so_tien)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))
    finally:
        ket_noi.close()


# Thu / trả tiền cả đối tác: tạo mỗi phiếu được chia tiền một phiếu thu (hoặc chi)
@app.post("/cong-no/{loai}/thanh-toan", status_code=201)
def thanh_toan_cong_no(loai: str, du_lieu: ThanhToanCongNoNhap):
    try:
        return cong_no.thanh_toan(
            loai, du_lieu.doi_tac_id, so_tien=du_lieu.so_tien,
            phan_bo=None if du_lieu.phan_bo is None else [d.model_dump() for d in du_lieu.phan_bo],
            ngay_gio=du_lieu.ngay_gio, hinh_thuc=du_lieu.hinh_thuc, nguoi_id=du_lieu.nguoi_id,
            nguoi_ten=du_lieu.nguoi_ten, dien_giai=du_lieu.dien_giai,
        )
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))


# ---------------------------------------------------------------------------
# Trả hàng: "da_ban" (khách trả hàng đã mua, tồn tăng) và "da_nhap" (trả hàng cho nhà cung cấp, tồn giảm)
# ---------------------------------------------------------------------------

class DongTraHangNhap(BaseModel):
    san_pham_id: int
    so_luong: float = 0
    don_gia: float = 0
    # Để trống là đơn vị chính (trả theo hóa đơn thì lấy theo dòng của hóa đơn)
    ten_don_vi: str = ""


class PhieuTraHangNhap(BaseModel):
    # Chỉ cần khi thêm mới: "da_ban" hoặc "da_nhap"; sửa thì giữ loại cũ
    loai: str = ""
    cac_dong: list[DongTraHangNhap] = []
    # Để trống thì lấy giờ hiện tại; dạng 2026-12-22 19:30 hoặc 2026-12-22T19:30
    ngay_gio: str = ""
    phieu_ban_id: int | None = None
    phieu_nhap_id: int | None = None
    doi_tac_id: int | None = None
    kho_id: int | None = None
    ghi_chu: str = ""


def tao_phieu_tra_hang_tu_du_lieu(du_lieu):
    return tra_hang.PhieuTraHang(
        loai=du_lieu.loai, ngay_gio=du_lieu.ngay_gio, phieu_ban_id=du_lieu.phieu_ban_id, phieu_nhap_id=du_lieu.phieu_nhap_id,
        doi_tac_id=du_lieu.doi_tac_id, kho_id=du_lieu.kho_id, ghi_chu=du_lieu.ghi_chu,
        cac_dong=[tra_hang.DongTraHang(d.san_pham_id, d.so_luong, d.don_gia, d.ten_don_vi) for d in du_lieu.cac_dong],
    )


def _chay_tra_hang(ham, *tham_so):
    try:
        return ham(*tham_so)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))


# Các hóa đơn đã hoàn thành để chọn: /tra-hang/hoa-don?loai=da_ban&tu_khoa=BH
@app.get("/tra-hang/hoa-don")
def tra_hang_danh_sach_hoa_don(loai: str, tu_khoa: str = ""):
    ket_noi = mo_ket_noi()
    try:
        return _chay_tra_hang(tra_hang.danh_sach_hoa_don, ket_noi, loai, tu_khoa)
    finally:
        ket_noi.close()


# Các dòng hàng của một hóa đơn, kèm số đã trả và số còn trả được: /tra-hang/hoa-don/da_ban/5
@app.get("/tra-hang/hoa-don/{loai}/{phieu_id}")
def tra_hang_doc_hoa_don(loai: str, phieu_id: int, tru_phieu_tra_id: int | None = None):
    ket_noi = mo_ket_noi()
    try:
        return _chay_tra_hang(tra_hang.doc_hoa_don, ket_noi, loai, phieu_id, tru_phieu_tra_id)
    finally:
        ket_noi.close()


# Sản phẩm để trả hàng không theo hóa đơn, kèm đơn vị và đơn giá mặc định: /tra-hang/san-pham?loai=da_nhap&tu_khoa=
@app.get("/tra-hang/san-pham")
def tra_hang_tim_san_pham(loai: str, tu_khoa: str = "", kho_id: int | None = None):
    ket_noi = mo_ket_noi()
    try:
        return _chay_tra_hang(tra_hang.tim_san_pham, ket_noi, loai, tu_khoa, kho_id)
    finally:
        ket_noi.close()


# /tra-hang?loai=da_ban&tu_khoa=th&trang_thai=hoan_thanh|da_huy
@app.get("/tra-hang")
def tra_hang_tim_kiem(loai: str, tu_khoa: str = "", trang_thai: str = ""):
    ket_noi = mo_ket_noi()
    try:
        return tra_hang.tim_kiem(ket_noi, loai, tu_khoa, trang_thai)
    finally:
        ket_noi.close()


@app.get("/tra-hang/{phieu_id}")
def tra_hang_xem(phieu_id: int):
    ket_noi = mo_ket_noi()
    try:
        phieu = tra_hang.doc_phieu(ket_noi, phieu_id)
    finally:
        ket_noi.close()
    if phieu is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiếu trả hàng.")
    return phieu


@app.post("/tra-hang", status_code=201)
def tra_hang_them(du_lieu: PhieuTraHangNhap):
    return _chay_tra_hang(tra_hang.them_phieu, tao_phieu_tra_hang_tu_du_lieu(du_lieu))


@app.put("/tra-hang/{phieu_id}")
def tra_hang_sua(phieu_id: int, du_lieu: PhieuTraHangNhap):
    return _chay_tra_hang(tra_hang.sua_phieu, phieu_id, tao_phieu_tra_hang_tu_du_lieu(du_lieu))


# "Xóa": phiếu đang hoàn thành thì chuyển sang Đã hủy (tồn kho trả lại); phiếu đã hủy thì xóa hẳn
@app.delete("/tra-hang/{phieu_id}")
def tra_hang_xoa(phieu_id: int):
    phieu, da_xoa_han = _chay_tra_hang(tra_hang.xoa_phieu, phieu_id)
    return {"da_xoa_han": da_xoa_han, "ma_phieu": phieu["ma_phieu"]}


# ---------------------------------------------------------------------------
# Kiểm kê kho và thẻ kho (lịch sử làm đổi tồn của một sản phẩm)
# ---------------------------------------------------------------------------

class DongKiemKeNhap(BaseModel):
    san_pham_id: int
    # Số lượng đếm được (đơn vị chính); để trống (null) là chưa kiểm sản phẩm này
    ton_thuc_te: float | None = None


class PhieuKiemKeNhap(BaseModel):
    kho_id: int | None = None
    cac_dong: list[DongKiemKeNhap] = []
    ngay_gio: str = ""
    ghi_chu: str = ""
    # true: lưu xong cân bằng kho luôn (tồn kho đổi theo số thực tế); false: chỉ lưu nháp
    can_bang: bool = False


def _chay_kiem_ke(ham, *tham_so, **tu_khoa):
    try:
        return ham(*tham_so, **tu_khoa)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))


def _cac_dong_kiem_ke(du_lieu):
    return [{"san_pham_id": d.san_pham_id, "ton_thuc_te": d.ton_thuc_te} for d in du_lieu.cac_dong]


# Sản phẩm của một kho kèm tồn sổ sách hiện tại, để mở phiếu kiểm kê mới: /kiem-ke/san-pham-kho?kho_id=1
@app.get("/kiem-ke/san-pham-kho")
def kiem_ke_san_pham_kho(kho_id: int | None = None):
    ket_noi = mo_ket_noi()
    try:
        from nghiep_vu.phieu_nhap import kiem_tra_kho_nhan_hang
        return _chay_kiem_ke(lambda: kiem_ke.san_pham_cua_kho(ket_noi, kiem_tra_kho_nhan_hang(ket_noi, kho_id)))
    finally:
        ket_noi.close()


# Thẻ kho: /the-kho?san_pham_id=1&kho_id=1&tu_ngay=2026-12-01&den_ngay=2026-12-31
@app.get("/the-kho")
def xem_the_kho(san_pham_id: int, kho_id: int | None = None, tu_ngay: str = "", den_ngay: str = ""):
    ket_noi = mo_ket_noi()
    try:
        return _chay_kiem_ke(kiem_ke.the_kho, ket_noi, san_pham_id, kho_id, tu_ngay, den_ngay)
    finally:
        ket_noi.close()


# /kiem-ke?tu_khoa=kk&trang_thai=nhap|da_can_bang|da_huy
@app.get("/kiem-ke")
def kiem_ke_tim_kiem(tu_khoa: str = "", trang_thai: str = ""):
    ket_noi = mo_ket_noi()
    try:
        ds = kiem_ke.tim_kiem(ket_noi, tu_khoa, trang_thai)
    finally:
        ket_noi.close()
    return ds


@app.get("/kiem-ke/{phieu_id}")
def kiem_ke_xem(phieu_id: int):
    ket_noi = mo_ket_noi()
    try:
        phieu = kiem_ke.doc_phieu(ket_noi, phieu_id)
    finally:
        ket_noi.close()
    if phieu is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiếu kiểm kê.")
    return phieu


@app.post("/kiem-ke", status_code=201)
def kiem_ke_them(du_lieu: PhieuKiemKeNhap):
    return _chay_kiem_ke(kiem_ke.them_phieu, du_lieu.kho_id, _cac_dong_kiem_ke(du_lieu), du_lieu.ngay_gio, du_lieu.ghi_chu, du_lieu.can_bang)


@app.put("/kiem-ke/{phieu_id}")
def kiem_ke_sua(phieu_id: int, du_lieu: PhieuKiemKeNhap):
    return _chay_kiem_ke(kiem_ke.sua_phieu, phieu_id, _cac_dong_kiem_ke(du_lieu), du_lieu.ngay_gio, du_lieu.ghi_chu, du_lieu.can_bang)


# "Xóa": phiếu nháp hoặc đã hủy thì xóa hẳn; phiếu đã cân bằng kho thì chuyển sang Đã hủy (tồn tính lại)
@app.delete("/kiem-ke/{phieu_id}")
def kiem_ke_xoa(phieu_id: int):
    phieu, da_xoa_han = _chay_kiem_ke(kiem_ke.xoa_phieu, phieu_id)
    return {"da_xoa_han": da_xoa_han, "ma_phieu": phieu["ma_phieu"]}


# ---------------------------------------------------------------------------
# Báo cáo (chỉ đọc): /bao-cao/ban-hang?tu_ngay=2026-12-01&den_ngay=2026-12-31
# loại: ban-hang, nhap-hang, loi-nhuan, ton-kho (có thể kèm kho_id), so-quy, cong-no
# ---------------------------------------------------------------------------

@app.get("/bao-cao/{loai}")
def xem_bao_cao(loai: str, tu_ngay: str = "", den_ngay: str = "", kho_id: int | None = None):
    try:
        return bao_cao.tao_bao_cao(loai, tu_ngay, den_ngay, kho_id)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))


# ---------------------------------------------------------------------------
# Sao lưu / khôi phục dữ liệu
# ---------------------------------------------------------------------------

class CaiDatSaoLuu(BaseModel):
    thu_muc: str


class BanSaoLuu(BaseModel):
    nhom: str
    ten: str


def _chay_sao_luu(ham, *doi_so):
    try:
        return ham(*doi_so)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))


@app.get("/sao-luu")
def sao_luu_trang_thai():
    return sao_luu.trang_thai()


@app.put("/sao-luu/cai-dat")
def sao_luu_doi_thu_muc(du_lieu: CaiDatSaoLuu):
    _chay_sao_luu(sao_luu.dat_thu_muc, du_lieu.thu_muc)
    sao_luu._chay_mot_luot()    # sao lưu ngay vào thư mục mới (nếu hôm nay chưa có); lỗi nếu có sẽ hiện ở trang Cài đặt
    return sao_luu.trang_thai()


@app.post("/sao-luu", status_code=201)
def sao_luu_ngay():
    try:
        ten = sao_luu.sao_luu_ngay()
    except OSError as loi:
        raise HTTPException(status_code=400, detail=f"Không sao lưu được: {loi.strerror or loi}")
    return {"ten": ten}


@app.get("/sao-luu/tai/{nhom}/{ten}")
def sao_luu_tai_ve(nhom: str, ten: str):
    duong_dan = _chay_sao_luu(sao_luu.duong_dan_file, nhom, ten)
    return FileResponse(duong_dan, filename=ten, media_type="application/octet-stream")


@app.post("/sao-luu/khoi-phuc")
def sao_luu_khoi_phuc(du_lieu: BanSaoLuu):
    ban_an_toan = _chay_sao_luu(sao_luu.khoi_phuc, du_lieu.nhom, du_lieu.ten)
    return {"ban_an_toan": ban_an_toan}


# ---------------------------------------------------------------------------
# Đăng nhập, người dùng, cài đặt hệ thống
# ---------------------------------------------------------------------------

class DangNhapNhap(BaseModel):
    ten_dang_nhap: str
    mat_khau: str


class ThietLapNhap(BaseModel):
    ten_dang_nhap: str
    ten_hien_thi: str
    mat_khau: str


class NguoiDungNhap(BaseModel):
    ten_dang_nhap: str = ""
    ten_hien_thi: str
    vai_tro: str
    nhan_vien_id: int | None = None
    dang_hoat_dong: bool = True
    mat_khau: str = ""


class DoiMatKhauNhap(BaseModel):
    mat_khau_cu: str
    mat_khau_moi: str


def _chay_nguoi_dung(ham, *doi_so, **tu_khoa):
    try:
        return ham(*doi_so, **tu_khoa)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))


def _dat_cookie(phan_hoi: Response, ma_phien: str):
    phan_hoi.set_cookie(TEN_COOKIE_PHIEN, ma_phien, httponly=True, samesite="lax", path="/",
                        max_age=nguoi_dung.SO_GIO_PHIEN * 3600)


@app.get("/trang/dang-nhap")
def trang_dang_nhap():
    return FileResponse(THU_MUC_GIAO_DIEN / "dang_nhap.html")


# Khung giao diện dùng chung (menu trái, thanh trên, kiểu chung) cho các trang theo mẫu mới
@app.get("/tai-nguyen/khung.js")
def tai_nguyen_khung_js():
    return FileResponse(THU_MUC_GIAO_DIEN / "khung.js", media_type="text/javascript")


@app.get("/tai-nguyen/khung.css")
def tai_nguyen_khung_css():
    return FileResponse(THU_MUC_GIAO_DIEN / "khung.css", media_type="text/css")


# Trang Tổng quan (dashboard) và dữ liệu của nó: chỉ Admin và Kế toán (có số liệu giá vốn, chi phí)
@app.get("/trang/tong-quan")
def trang_tong_quan():
    return FileResponse(THU_MUC_GIAO_DIEN / "dashboard.html")


@app.get("/tong-quan")
def xem_tong_quan(ky: str = "thang_nay"):
    try:
        return tong_quan.tong_quan(ky)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))


@app.get("/tong-quan/bieu-do")
def xem_bieu_do_tong_quan(so_ngay: int = 30):
    try:
        return tong_quan.bieu_do(so_ngay)
    except ValueError as loi:
        raise HTTPException(status_code=400, detail=str(loi))


@app.get("/tai-nguyen/phien.js")
def tai_nguyen_phien():
    return FileResponse(THU_MUC_GIAO_DIEN / "phien.js", media_type="text/javascript")


# Chưa có tài khoản nào thì trang đăng nhập hiện form tạo tài khoản Admin đầu tiên
@app.get("/dang-nhap/trang-thai")
def dang_nhap_trang_thai():
    return {"can_thiet_lap": not nguoi_dung.co_nguoi_dung_nao()}


@app.post("/thiet-lap-ban-dau", status_code=201)
def thiet_lap_ban_dau(du_lieu: ThietLapNhap, phan_hoi: Response):
    if nguoi_dung.co_nguoi_dung_nao():
        raise HTTPException(status_code=400, detail="Phần mềm đã có tài khoản. Hãy đăng nhập.")
    _chay_nguoi_dung(nguoi_dung.them, du_lieu.ten_dang_nhap, du_lieu.ten_hien_thi, du_lieu.mat_khau, "admin")
    ma_phien, nguoi = _chay_nguoi_dung(nguoi_dung.dang_nhap, du_lieu.ten_dang_nhap, du_lieu.mat_khau)
    _dat_cookie(phan_hoi, ma_phien)
    return nguoi


@app.post("/dang-nhap")
def dang_nhap(du_lieu: DangNhapNhap, phan_hoi: Response):
    ma_phien, nguoi = _chay_nguoi_dung(nguoi_dung.dang_nhap, du_lieu.ten_dang_nhap, du_lieu.mat_khau)
    _dat_cookie(phan_hoi, ma_phien)
    return nguoi


@app.post("/dang-xuat")
def dang_xuat(request: Request, phan_hoi: Response):
    nguoi_dung.dang_xuat(request.cookies.get(TEN_COOKIE_PHIEN))
    phan_hoi.delete_cookie(TEN_COOKIE_PHIEN, path="/")
    return {"ok": True}


# Thông tin người đang đăng nhập: vai trò, các trang được vào, và các nút bật/tắt dành cho nhân viên bán hàng
@app.get("/nguoi-dung/toi")
def nguoi_dung_toi(request: Request):
    nguoi = request.state.nguoi_dung
    cai = cai_dat.doc_tat_ca()
    return {
        **nguoi,
        "cac_trang": phan_quyen.cac_trang_duoc_phep(nguoi["vai_tro"]),
        "bao_cao": phan_quyen.BAO_CAO_DUOC_XEM.get(nguoi["vai_tro"], []),
        "tra_hang": phan_quyen.LOAI_TRA_HANG_DUOC_VAO.get(nguoi["vai_tro"], []),
        "quyen": phan_quyen.MUC_QUYEN.get(nguoi["vai_tro"], {}),
        "ten_cua_hang": cai["ten_cua_hang"], "mau_in": cai["mau_in"],
        "nvbh_sua_gia": cai["nvbh_sua_gia"], "nvbh_chiet_khau": cai["nvbh_chiet_khau"],
    }


@app.put("/nguoi-dung/toi/mat-khau")
def nguoi_dung_doi_mat_khau(du_lieu: DoiMatKhauNhap, request: Request):
    _chay_nguoi_dung(nguoi_dung.doi_mat_khau_cua_toi, request.state.nguoi_dung["id"], du_lieu.mat_khau_cu, du_lieu.mat_khau_moi,
                     giu_phien=nguoi_dung.ma_bam_cua(request.cookies.get(TEN_COOKIE_PHIEN)))
    return {"ok": True}


@app.get("/nguoi-dung")
def nguoi_dung_danh_sach():
    return {"nguoi_dung": nguoi_dung.danh_sach(),
            "vai_tro": [{"ma": ma, "ten": ten} for ma, ten in phan_quyen.VAI_TRO.items()]}


@app.post("/nguoi-dung", status_code=201)
def nguoi_dung_them(du_lieu: NguoiDungNhap):
    ma = _chay_nguoi_dung(nguoi_dung.them, du_lieu.ten_dang_nhap, du_lieu.ten_hien_thi, du_lieu.mat_khau, du_lieu.vai_tro, du_lieu.nhan_vien_id)
    return {"id": ma}


@app.put("/nguoi-dung/{nguoi_dung_id}")
def nguoi_dung_sua(nguoi_dung_id: int, du_lieu: NguoiDungNhap, request: Request):
    if nguoi_dung_id == request.state.nguoi_dung["id"] and (not du_lieu.dang_hoat_dong or du_lieu.vai_tro != "admin"):
        raise HTTPException(status_code=400, detail="Bạn không thể tự khóa hoặc tự hạ quyền tài khoản đang đăng nhập.")
    _chay_nguoi_dung(nguoi_dung.sua, nguoi_dung_id, du_lieu.ten_hien_thi, du_lieu.vai_tro, du_lieu.nhan_vien_id,
                     du_lieu.dang_hoat_dong, du_lieu.mat_khau)
    return {"ok": True}


@app.get("/cai-dat")
def cai_dat_doc():
    return cai_dat.doc_tat_ca()


@app.put("/cai-dat")
def cai_dat_luu(du_lieu: dict):
    _chay_nguoi_dung(cai_dat.luu, du_lieu)
    return cai_dat.doc_tat_ca()

"""Kiểm thử giới hạn phạm vi theo vai trò: người lập phiếu, lọc danh sách phiếu của mình, che giá vốn. Dùng file dữ liệu tạm.
Chạy (từ thư mục gốc):  python -m kiem_thu.kiem_thu_pham_vi"""
import tempfile
from pathlib import Path

from nghiep_vu import co_so_du_lieu
co_so_du_lieu.DUONG_DAN_CSDL = Path(tempfile.mkdtemp()) / "thu.db"

from nghiep_vu.co_so_du_lieu import tao_bang, mo_ket_noi
from nghiep_vu import pham_vi, nguoi_dung


def kiem_tra(mo_ta, dieu_kien):
    print(("ĐẠT   " if dieu_kien else "LỖI   ") + mo_ta)
    assert dieu_kien, mo_ta


tao_bang()
kiem_tra("Các bảng phiếu đều có cột người lập", all(
    "nguoi_lap_id" in [d["name"] for d in mo_ket_noi().execute(f"PRAGMA table_info({b})")]
    for b in ("phieu_nhap", "phieu_ban", "phieu_thu", "phieu_chi", "phieu_tra_hang", "phieu_kiem_ke")))
tao_bang()
kiem_tra("Chạy tao_bang() lần hai không lỗi (cột đã có)", True)

# --- Đường dẫn của một phiếu cụ thể ---
kiem_tra("Nhận ra phiếu trong đường dẫn", pham_vi.phieu_trong_duong_dan("/phieu-ban/12") == ("phieu_ban", 12)
         and pham_vi.phieu_trong_duong_dan("/phieu-nhap/3/huy") == ("phieu_nhap", 3)
         and pham_vi.phieu_trong_duong_dan("/kiem-ke/7") == ("phieu_kiem_ke", 7)
         and pham_vi.phieu_trong_duong_dan("/tra-hang/hoa-don/da_ban/5") == ("phieu_ban", 5)
         and pham_vi.phieu_trong_duong_dan("/tra-hang/hoa-don/da_nhap/6") == ("phieu_nhap", 6))
kiem_tra("Đường dẫn không phải phiếu cụ thể thì bỏ qua", pham_vi.phieu_trong_duong_dan("/phieu-ban") is None
         and pham_vi.phieu_trong_duong_dan("/tra-hang/hoa-don") is None and pham_vi.phieu_trong_duong_dan("/tra-hang/san-pham") is None
         and pham_vi.phieu_trong_duong_dan("/phieu-ban/abc") is None)

# --- Người lập ---
ket_noi = mo_ket_noi()
ket_noi.execute("INSERT INTO phieu_chi (id, ma_phieu, hang_muc, gia_tri, ngay_gio, hinh_thuc, trang_thai) VALUES (1, 'PC0001', 'chi_khac', 100, '2026-12-01 08:00', 'tien_mat', 'hoan_thanh')")
ket_noi.execute("INSERT INTO phieu_chi (id, ma_phieu, hang_muc, gia_tri, ngay_gio, hinh_thuc, trang_thai) VALUES (2, 'PC0002', 'chi_khac', 200, '2026-12-02 08:00', 'tien_mat', 'hoan_thanh')")
ket_noi.execute("INSERT INTO phieu_chi (id, ma_phieu, hang_muc, gia_tri, ngay_gio, hinh_thuc, trang_thai) VALUES (3, 'PC0003', 'chi_khac', 300, '2026-12-03 08:00', 'tien_mat', 'hoan_thanh')")
ket_noi.commit(); ket_noi.close()
kiem_tra("Phiếu chưa có người lập: không phải của ai", pham_vi.la_phieu_cua_toi("phieu_chi", 1, 5) is False)
kiem_tra("Phiếu không tồn tại: trả về None", pham_vi.la_phieu_cua_toi("phieu_chi", 99, 5) is None)
pham_vi.ghi_nguoi_lap("phieu_chi", 1, 5)
pham_vi.ghi_nguoi_lap("phieu_chi", 2, 6)
kiem_tra("Ghi người lập rồi: đúng chủ là của mình, người khác thì không",
         pham_vi.la_phieu_cua_toi("phieu_chi", 1, 5) is True and pham_vi.la_phieu_cua_toi("phieu_chi", 1, 6) is False)
pham_vi.ghi_nguoi_lap("phieu_chi", 1, 6)
kiem_tra("Ghi lại lần hai không đổi chủ phiếu", pham_vi.la_phieu_cua_toi("phieu_chi", 1, 5) is True)

# --- Lọc danh sách ---
ds = [{"id": 1}, {"id": 2}, {"id": 3}]
kiem_tra("Lọc danh sách: chỉ giữ phiếu của mình", pham_vi.loc_danh_sach_phieu("/phieu-chi", ds, 5) == [{"id": 1}])
kiem_tra("Phiếu cũ chưa có người lập bị ẩn", {"id": 3} not in pham_vi.loc_danh_sach_phieu("/phieu-chi", ds, 6))
dsp = [{"loai": "phieu_chi", "id": 1}, {"loai": "phieu_chi", "id": 2}, {"loai": "nhap_hang", "id": 1}]
kiem_tra("Lọc Danh sách phiếu theo từng loại (mã trùng giữa các loại không lẫn)",
         pham_vi.loc_danh_sach_phieu("/danh-sach-phieu", dsp, 5) == [{"loai": "phieu_chi", "id": 1}])
kiem_tra("Lọc hóa đơn khi trả hàng theo loại trong ?loai=", pham_vi.loc_danh_sach_phieu("/tra-hang/hoa-don", [{"id": 1}], 5, {"loai": "da_ban"}) == []
         and pham_vi.loc_danh_sach_phieu("/tra-hang/hoa-don", [{"id": 1}], 5, {}) == [])

# --- Che giá vốn ---
du_lieu = {"san_pham_id": 1, "gia_von": 5000, "goi_y": {"gia": 4000}, "ton": 3,
           "cac_dong": [{"gia_von": 100, "thap_hon_gia_von": True, "ten": "A"}], "so_dong_thap_hon_gia_von": 2, "gia_von_binh_quan": 1.5, "gia_tri_ton": 99}
da_che = pham_vi.che_gia_von(du_lieu)
kiem_tra("Che giá vốn ở mọi cấp, giữ nguyên các khóa khác",
         da_che["gia_von"] is None and da_che["goi_y"] is None and da_che["ton"] == 3 and da_che["cac_dong"][0]["gia_von"] is None
         and da_che["cac_dong"][0]["thap_hon_gia_von"] is False and da_che["cac_dong"][0]["ten"] == "A"
         and da_che["so_dong_thap_hon_gia_von"] == 0 and da_che["gia_von_binh_quan"] is None and da_che["gia_tri_ton"] is None)
kiem_tra("Dữ liệu gốc không bị sửa", du_lieu["gia_von"] == 5000)
kiem_tra("Danh sách và giá trị đơn giản đi qua nguyên vẹn", pham_vi.che_gia_von([1, "a", None]) == [1, "a", None])
bao_cao = {"tom_tat": [{"nhan": "Số sản phẩm còn tồn", "gia_tri": 2}, {"nhan": "Tổng giá trị tồn", "gia_tri": 900}],
           "bang": [{"cot": [{"ten": "Sản phẩm"}, {"ten": "Tồn"}, {"ten": "Giá vốn"}, {"ten": "Giá trị tồn"}, {"ten": "Cảnh báo"}],
                     "dong": [["A", 3, 100, 300, ""], ["B", 1, 50, 50, "x"]]}]}
da_che = pham_vi.che_gia_von(bao_cao)
kiem_tra("Báo cáo tồn kho: bỏ cột giá vốn, giá trị tồn và dòng tổng giá trị",
         [c["ten"] for c in da_che["bang"][0]["cot"]] == ["Sản phẩm", "Tồn", "Cảnh báo"] and da_che["bang"][0]["dong"] == [["A", 3, ""], ["B", 1, "x"]]
         and [t["nhan"] for t in da_che["tom_tat"]] == ["Số sản phẩm còn tồn"])

print("\nTất cả kiểm thử phạm vi theo vai trò đều đạt.")

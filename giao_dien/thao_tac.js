// Cột "Thao tác" (sửa / xóa) dùng chung cho các trang danh sách, cùng vài hàm phụ: thông báo nhỏ ở góc trên bên phải
// và lấy câu báo lỗi từ máy chủ.
// Mỗi trang nạp bằng: <script src="/tai-nguyen/thao_tac.js"></script> rồi dùng ThaoTac.xxx
(function () {
  const BIEU_TUONG = {
    sua: '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M3 17.25V21h3.75L17.8 9.95l-3.75-3.75L3 17.25zM20.7 7.05a1 1 0 0 0 0-1.4l-2.35-2.35a1 1 0 0 0-1.4 0l-1.85 1.85 3.75 3.75 1.85-1.85z"/></svg>',
    xoa: '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M6 19a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V8H6v11zM19 4h-3.5l-1-1h-5l-1 1H5v2h14V4zM9 10h1.5v9H9v-9zm4.5 0H15v9h-1.5v-9z"/></svg>',
  };
  const TEN = { sua: "Sửa", xoa: "Xóa" };

  // Các kiểu dùng chung, chèn một lần
  const kieu = document.createElement("style");
  kieu.textContent = `
    td.o-thao-tac, th.o-thao-tac { text-align: center; white-space: nowrap; width: 1%; }
    .nhom-thao-tac { display: inline-flex; gap: 2px; }
    .nut-thao-tac { border: 0; background: none; padding: 6px; border-radius: 6px; line-height: 0; cursor: pointer; }
    .nut-thao-tac:hover:not(:disabled) { background: #eef2fb; }
    .nut-thao-tac.sua { color: #2563eb; }
    .nut-thao-tac.xoa { color: #dc2626; }
    .nut-thao-tac.xoa:hover:not(:disabled) { background: #fdeceb; }
    .nut-thao-tac:disabled { opacity: .35; cursor: not-allowed; }
    .thong-bao-nho { position: fixed; z-index: 9999; top: 16px; right: 16px; max-width: min(420px, 92vw); padding: 10px 14px; border-radius: 8px;
      background: #1d2723; color: #fff; font-size: 14px; box-shadow: 0 6px 20px rgba(0, 0, 0, .25); }
    .thong-bao-nho.loi { background: #b23a2b; }
  `;
  document.head.appendChild(kieu);

  // Tạo ô <td> có 2 biểu tượng sửa và xóa. cacHanhDong = { sua, xoa }: hàm chạy khi bấm (bỏ trống thì không có nút đó).
  // tat = { sua: "lý do", xoa: "lý do" }: nút bị làm mờ, rê chuột vào thấy lý do.
  function taoO(cacHanhDong, tat = {}) {
    const o = document.createElement("td");
    o.className = "o-thao-tac";
    const nhom = document.createElement("div");
    nhom.className = "nhom-thao-tac";
    for (const khoa of ["sua", "xoa"]) {
      if (!cacHanhDong[khoa]) continue;
      const nut = document.createElement("button");
      nut.type = "button";
      nut.className = "nut-thao-tac " + khoa;
      nut.innerHTML = BIEU_TUONG[khoa];
      nut.title = tat[khoa] || TEN[khoa];
      nut.setAttribute("aria-label", TEN[khoa]);
      if (tat[khoa]) nut.disabled = true;
      // Bấm nút không được kích hoạt luôn việc bấm vào dòng
      nut.addEventListener("click", (suKien) => { suKien.stopPropagation(); cacHanhDong[khoa](); });
      nhom.appendChild(nut);
    }
    o.appendChild(nhom);
    return o;
  }

  // Thông báo nhỏ tự tắt sau vài giây (loai = "loi" thì nền đỏ)
  function thongBao(noiDung, loai) {
    const o = document.createElement("div");
    o.className = "thong-bao-nho" + (loai === "loi" ? " loi" : "");
    o.setAttribute("role", "status");
    o.textContent = noiDung;
    document.body.appendChild(o);
    setTimeout(() => o.remove(), loai === "loi" ? 6000 : 2500);
  }

  // Lấy câu báo lỗi từ phản hồi của máy chủ
  async function layLoi(phanHoi, macDinh) {
    try {
      const d = await phanHoi.json();
      if (typeof d.detail === "string") return d.detail;
    } catch (e) { /* bỏ qua */ }
    return macDinh;
  }

  window.ThaoTac = { taoO, thongBao, layLoi };
})();

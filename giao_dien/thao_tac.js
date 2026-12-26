// Cột "Thao tác" (sửa / xóa) dùng chung cho các trang danh sách, cùng vài hàm phụ: thông báo nhỏ ở góc trên bên phải
// và lấy câu báo lỗi từ máy chủ.
// Mỗi trang nạp bằng: <script src="/tai-nguyen/thao_tac.js"></script> rồi dùng ThaoTac.xxx
(function () {
  const BIEU_TUONG = {
    sua: '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M3 17.25V21h3.75L17.8 9.95l-3.75-3.75L3 17.25zM20.7 7.05a1 1 0 0 0 0-1.4l-2.35-2.35a1 1 0 0 0-1.4 0l-1.85 1.85 3.75 3.75 1.85-1.85z"/></svg>',
    xoa: '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M6 19a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V8H6v11zM19 4h-3.5l-1-1h-5l-1 1H5v2h14V4zM9 10h1.5v9H9v-9zm4.5 0H15v9h-1.5v-9z"/></svg>',
  };
  BIEU_TUONG.huy = '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm0 2a8 8 0 0 1 6.32 12.9L7.1 5.68A7.96 7.96 0 0 1 12 4zM4 12a8 8 0 0 1 1.68-4.9l11.22 11.22A8 8 0 0 1 4 12z"/></svg>';
  BIEU_TUONG.nhanBan = '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M16 1H4a2 2 0 0 0-2 2v14h2V3h12V1zm3 4H8a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2zm0 16H8V7h11v14z"/></svg>';
  const TEN = { sua: "Sửa", nhanBan: "Nhân bản", huy: "Hủy phiếu", xoa: "Xóa" };

  // Các kiểu dùng chung, chèn một lần
  const kieu = document.createElement("style");
  kieu.textContent = `
    td.o-thao-tac, th.o-thao-tac { text-align: center; white-space: nowrap; width: 1%; }
    .nhom-thao-tac { display: inline-flex; gap: 2px; }
    .nut-thao-tac { border: 0; background: none; padding: 6px; border-radius: 6px; line-height: 0; cursor: pointer; }
    .nut-thao-tac:hover:not(:disabled) { background: #eef2fb; }
    .nut-thao-tac.sua { color: #2563eb; }
    .nut-thao-tac.xoa { color: #dc2626; }
    .nut-thao-tac.nhanBan { color: #2f6df0; }
    .nut-thao-tac.huy { color: #d97706; }
    .nut-thao-tac.huy:hover:not(:disabled) { background: #fdf3e3; }
    .nut-thao-tac.xoa:hover:not(:disabled) { background: #fdeceb; }
    .nut-thao-tac:disabled { opacity: .35; cursor: not-allowed; }
    .thong-bao-nho { position: fixed; z-index: 9999; top: 16px; right: 16px; max-width: min(420px, 92vw); padding: 10px 14px; border-radius: 8px;
      background: #1d2723; color: #fff; font-size: 14px; box-shadow: 0 6px 20px rgba(0, 0, 0, .25); }
    .thong-bao-nho.loi { background: #b23a2b; }
  `;
  document.head.appendChild(kieu);

  // Tạo ô <td> có các biểu tượng sửa / hủy / xóa. cacHanhDong = { sua, nhanBan, huy, xoa }: hàm chạy khi bấm (bỏ trống thì không có nút đó).
  // tat = { sua: "lý do", xoa: "lý do" }: nút bị làm mờ, rê chuột vào thấy lý do.
  function taoO(cacHanhDong, tat = {}) {
    const o = document.createElement("td");
    o.className = "o-thao-tac";
    const nhom = document.createElement("div");
    nhom.className = "nhom-thao-tac";
    for (const khoa of ["sua", "nhanBan", "huy", "xoa"]) {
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

  // Hộp xác nhận / thông báo của chương trình (thay cho confirm / alert của trình duyệt).
  // Dùng <dialog> để luôn nằm trên các form đang mở. xacNhan trả về Promise<true|false>; baoLoi chỉ có nút Đóng.
  function themKieuHop() {
    if (document.getElementById("kieu-hop-xac-nhan")) return;
    const k = document.createElement("style");
    k.id = "kieu-hop-xac-nhan";
    k.textContent = `
      dialog.hop-xac-nhan { width: min(420px, 92vw); padding: 0; border: 1px solid #d6dad3; border-radius: 12px; color: #1d2723;
        font-family: inherit; box-shadow: 0 12px 40px rgba(20, 30, 26, .25); }
      dialog.hop-xac-nhan::backdrop { background: rgba(20, 30, 26, .45); }
      .hop-xac-nhan .xn-dau { display: flex; align-items: center; gap: 10px; padding: 16px 20px 6px; font-weight: 650; font-size: 18px; }
      .hop-xac-nhan .xn-dau svg { flex: none; }
      .hop-xac-nhan .xn-dau span { flex: 1; }
      .hop-xac-nhan .xn-dong { border: 0; background: none; font-size: 22px; line-height: 1; cursor: pointer; color: #5d6a64; padding: 2px 6px; border-radius: 6px; }
      .hop-xac-nhan .xn-dong:hover { background: #f0f2ee; }
      .hop-xac-nhan .xn-noi-dung { padding: 10px 20px 18px; line-height: 1.5; white-space: pre-line; }
      .hop-xac-nhan .xn-nut { display: flex; justify-content: flex-end; gap: 8px; padding: 0 20px 18px; }
      .hop-xac-nhan .xn-nut button { padding: 8px 20px; border: 1px solid #d6dad3; border-radius: 8px; background: #fff; color: #1d2723; font: inherit; cursor: pointer; }
      .hop-xac-nhan .xn-nut button:hover { background: #f0f2ee; }
      .hop-xac-nhan .xn-nut button.xn-chinh { background: #0e6655; border-color: #0e6655; color: #fff; font-weight: 600; }
      .hop-xac-nhan .xn-nut button.xn-chinh:hover { background: #0b5547; }
      .hop-xac-nhan .xn-nut button.xn-nguy { background: #b23a2b; border-color: #b23a2b; }
      .hop-xac-nhan .xn-nut button.xn-nguy:hover { background: #962f22; }
    `;
    document.head.appendChild(k);
  }

  const ICON_CANH_BAO = '<svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3 2 20h20L12 3z" fill="#f5a623" stroke="#e8890c" stroke-width="1.5" stroke-linejoin="round"/><path d="M12 9.5v5" stroke="#fff" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="17.2" r="1.2" fill="#fff"/></svg>';

  function hienHop(tieuDe, noiDung, cacNut) {
    themKieuHop();
    return new Promise((xong) => {
      const h = document.createElement("dialog");
      h.className = "hop-xac-nhan";
      const dau = document.createElement("div"); dau.className = "xn-dau";
      dau.insertAdjacentHTML("beforeend", ICON_CANH_BAO);
      const t = document.createElement("span"); t.textContent = tieuDe;
      const x = document.createElement("button"); x.type = "button"; x.className = "xn-dong"; x.setAttribute("aria-label", "Đóng"); x.textContent = "×";
      dau.append(t, x);
      const nd = document.createElement("div"); nd.className = "xn-noi-dung"; nd.textContent = noiDung;
      const nut = document.createElement("div"); nut.className = "xn-nut";
      let ketQua = false, chinh = null;
      for (const c of cacNut) {
        const b = document.createElement("button"); b.type = "button"; b.textContent = c.chu;
        if (c.chinh) { b.classList.add("xn-chinh"); if (c.nguy) b.classList.add("xn-nguy"); chinh = b; }
        b.addEventListener("click", () => { ketQua = c.giaTri; h.close(); });
        nut.appendChild(b);
      }
      x.addEventListener("click", () => h.close());
      h.addEventListener("close", () => { h.remove(); xong(ketQua); });
      h.append(dau, nd, nut);
      document.body.appendChild(h);
      h.showModal();
      if (chinh) chinh.focus();
    });
  }

  // Hỏi xác nhận: trả về true nếu người dùng chọn nút chính, false nếu Hủy / đóng / bấm Esc.
  // tuyChon: { tieuDe, nutCo, nutKhong, nguy } (nguy = true là nút chính màu đỏ, dùng cho xóa hẳn)
  function xacNhan(noiDung, tuyChon) {
    const o = tuyChon || {};
    return hienHop(o.tieuDe || "Xác nhận", noiDung, [
      { chu: o.nutKhong || "Hủy", giaTri: false },
      { chu: o.nutCo || "Có", giaTri: true, chinh: true, nguy: !!o.nguy },
    ]);
  }

  // Báo một thông điệp cần người dùng đọc (thường là lỗi), chỉ có nút Đóng
  function baoLoi(noiDung, tieuDe) {
    return hienHop(tieuDe || "Thông báo", noiDung, [{ chu: "Đóng", giaTri: true, chinh: true }]);
  }

  // Xóa phiếu gốc (phiếu nhập / bán): hỏi xác nhận; nếu phiếu đã phát sinh chứng từ thu/chi thì hỏi thêm một lần
  // "... đã phát sinh chứng từ liên quan thu/chi, bạn có muốn xóa không?" rồi xóa kèm. Trả về true nếu đã xóa.
  async function xoaPhieuGoc(duongDan, ma) {
    if (!(await xacNhan(`Xóa phiếu ${ma}? Phiếu sẽ biến mất khỏi danh sách (vẫn được giữ trong cơ sở dữ liệu).`, { nutCo: "Xóa", nguy: true }))) return false;
    let ph = await fetch(duongDan, { method: "DELETE" });
    if (ph.status === 409) {
      const cau = await layLoi(ph, `${ma} đã phát sinh chứng từ liên quan, bạn có muốn xóa không?`);
      if (!(await xacNhan(cau, { nutCo: "Xóa cả chứng từ", nguy: true }))) return false;
      ph = await fetch(duongDan + "?kem_chung_tu=true", { method: "DELETE" });
    }
    if (!ph.ok) { thongBao(await layLoi(ph, "Không xóa được phiếu."), "loi"); return false; }
    thongBao(`Đã xóa phiếu ${ma}.`);
    return true;
  }

  // Hủy phiếu thẳng từ danh sách (không cần mở phiếu ra). duongDanHuy: POST .../huy (phiếu nhập, bán) hoặc DELETE (phiếu thu, chi)
  async function huyPhieu(duongDan, ma, phuongThuc = "POST") {
    if (!(await xacNhan(`Hủy phiếu ${ma}? Phiếu đã hủy vẫn còn trong danh sách nhưng chỉ xem được, không sửa lại.`, { nutCo: "Hủy phiếu", nguy: true }))) return false;
    const ph = await fetch(duongDan, { method: phuongThuc });
    if (!ph.ok) { thongBao(await layLoi(ph, "Không hủy được phiếu."), "loi"); return false; }
    thongBao(`Đã hủy phiếu ${ma}.`);
    return true;
  }

  window.ThaoTac = { taoO, thongBao, layLoi, xacNhan, baoLoi, xoaPhieuGoc, huyPhieu };
})();

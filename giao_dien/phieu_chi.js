// Form phiếu chi dùng chung cho trang Danh sách phiếu (nút "Trả tiền") và trang Thu & chi (tab Chi).
// Nạp bằng: <script src="/tai-nguyen/thao_tac.js"></script> rồi <script src="/tai-nguyen/phieu_chi.js"></script>
//   PhieuChiForm.moThem({ phieuNhapId }, khiXong)  - phiếu chi mới; có phieuNhapId thì điền sẵn như trả tiền cho phiếu nhập đó
//   PhieuChiForm.moSua(phieuChiId, khiXong)        - xem / sửa một phiếu chi (đã hủy thì chỉ xem)
//   PhieuChiForm.xoa(phieuChi, khiXong)            - hủy phiếu chi (hoặc xóa hẳn nếu đã hủy), có hỏi lại
(function () {
  const HANG_MUC = [
    ["chi_phi_quan_ly", "Chi phí quản lý doanh nghiệp"], ["tra_tien_hang", "Trả tiền hàng"],
    ["tra_tien_nhan_cong", "Trả tiền nhân công"], ["chi_khac", "Chi khác"],
  ];
  const kieu = document.createElement("style");
  kieu.textContent = `
    #hop-phieu-chi { width: min(680px, 95vw); padding: 0; border: 1px solid #d6dad3; border-radius: 10px; color: #1d2723; font-family: inherit; }
    #hop-phieu-chi::backdrop { background: rgba(20, 30, 26, .45); }
    #hop-phieu-chi .pc-dau { padding: 14px 20px; border-bottom: 1px solid #d6dad3; font-weight: 650; font-size: 17px; display: flex; align-items: center; gap: 10px; }
    #hop-phieu-chi .pc-than { padding: 16px 20px; max-height: 72vh; overflow-y: auto; display: grid; grid-template-columns: 1fr 1fr; gap: 12px 14px; }
    #hop-phieu-chi .pc-chan { padding: 12px 20px; border-top: 1px solid #d6dad3; display: flex; gap: 10px; justify-content: flex-end; align-items: center; flex-wrap: wrap; }
    #hop-phieu-chi label { display: block; font-size: 13px; color: #5d6a64; margin-bottom: 4px; }
    #hop-phieu-chi input, #hop-phieu-chi select, #hop-phieu-chi textarea { width: 100%; box-sizing: border-box; padding: 8px 10px; border: 1px solid #d6dad3; border-radius: 6px; font: inherit; background: #fff; color: #1d2723; }
    #hop-phieu-chi textarea { resize: vertical; min-height: 64px; }
    #hop-phieu-chi input:disabled, #hop-phieu-chi select:disabled, #hop-phieu-chi textarea:disabled { background: #f3f4f0; color: #5d6a64; }
    #hop-phieu-chi .pc-rong { grid-column: 1 / -1; }
    #hop-phieu-chi .pc-tay { margin-top: 6px; }
    #hop-phieu-chi .pc-ghi-chu { font-size: 13px; color: #0e6655; background: #e8f3ee; border-radius: 6px; padding: 8px 10px; }
    #hop-phieu-chi .pc-loi { color: #b23a2b; margin-right: auto; font-size: 14px; }
    #hop-phieu-chi button { padding: 8px 14px; border: 1px solid #d6dad3; border-radius: 6px; background: #fff; font: inherit; cursor: pointer; }
    #hop-phieu-chi button.chinh { background: #0e6655; border-color: #0e6655; color: #fff; font-weight: 600; }
    #hop-phieu-chi button:disabled { opacity: .5; cursor: not-allowed; }
    #hop-phieu-chi .pc-nhan { display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; background: #e0f1e6; color: #1e7a3c; }
    #hop-phieu-chi .pc-nhan.da_huy { background: #f6e0dc; color: #b23a2b; }
    @media (max-width: 560px) { #hop-phieu-chi .pc-than { grid-template-columns: 1fr; } }
  `;
  document.head.appendChild(kieu);

  let hop = null, o = {}, dangMo = null, khiXongHienTai = null, nhanVien = [], nhaCungCap = [];

  function tao(the, lop, chu) {
    const e = document.createElement(the);
    if (lop) e.className = lop;
    if (chu != null) e.textContent = chu;
    return e;
  }
  function truong(nhan, oNhap, rong) {
    const d = tao("div", rong ? "pc-rong" : "");
    const l = tao("label", "", nhan);
    d.append(l, oNhap);
    return d;
  }

  // Ô "người chi / người nhận": chọn trong danh sách, để trống hoặc nhập tay
  function taoOChonNguoi() {
    const chon = tao("select");
    const tay = tao("input", "pc-tay"); tay.type = "text"; tay.placeholder = "Nhập tên"; tay.hidden = true;
    chon.addEventListener("change", () => { tay.hidden = chon.value !== "__tay"; if (!tay.hidden) tay.focus(); });
    const boc = tao("div"); boc.append(chon, tay);
    return { chon, tay, boc };
  }
  function napDanhSach(oc, ds, giaTri, ten) {
    oc.chon.innerHTML = "";
    const them = (v, t) => { const op = tao("option", "", t); op.value = v; oc.chon.appendChild(op); };
    them("", "— Để trống —");
    for (const d of ds) them(String(d.id), `${d.ma_doi_tac} · ${d.ten_doi_tac}`);
    // Người đã chọn từ trước nhưng không còn trong danh sách (ngừng giao dịch): vẫn hiện đúng tên đã lưu
    if (giaTri && !ds.some((d) => d.id === giaTri)) them(String(giaTri), ten || "(đã ngừng giao dịch)");
    them("__tay", "Nhập tay…");
    if (giaTri) oc.chon.value = String(giaTri);
    else if (ten) { oc.chon.value = "__tay"; oc.tay.value = ten; }
    else oc.chon.value = "";
    oc.tay.hidden = oc.chon.value !== "__tay";
    if (oc.tay.hidden) oc.tay.value = "";
  }
  function docNguoi(oc) {
    if (oc.chon.value === "__tay") return { id: null, ten: oc.tay.value.trim() };
    if (oc.chon.value === "") return { id: null, ten: "" };
    return { id: Number(oc.chon.value), ten: "" };
  }

  function dung() {
    if (hop) return;
    hop = tao("dialog"); hop.id = "hop-phieu-chi";
    o.tieuDe = tao("div", "pc-dau");
    const than = tao("div", "pc-than");
    o.ghiChu = tao("div", "pc-ghi-chu pc-rong"); o.ghiChu.hidden = true;
    o.ma = tao("input"); o.ma.type = "text"; o.ma.disabled = true;
    o.ngay = tao("input"); o.ngay.type = "datetime-local";
    o.hangMuc = tao("select");
    for (const [v, t] of HANG_MUC) { const op = tao("option", "", t); op.value = v; o.hangMuc.appendChild(op); }
    o.hinhThuc = tao("select");
    for (const [v, t] of [["tien_mat", "Tiền mặt"], ["chuyen_khoan", "Chuyển khoản"]]) { const op = tao("option", "", t); op.value = v; o.hinhThuc.appendChild(op); }
    // Trạng thái: phiếu mới luôn Hoàn thành; phiếu đang Hoàn thành đổi được sang Đã hủy ngay tại form; phiếu Đã hủy chỉ xem
    o.trangThai = tao("select");
    for (const [v, t] of [["hoan_thanh", "Hoàn thành"], ["da_huy", "Đã hủy"]]) { const op = tao("option", "", t); op.value = v; o.trangThai.appendChild(op); }
    o.giaTri = tao("input"); o.giaTri.type = "number"; o.giaTri.min = "0"; o.giaTri.step = "any"; o.giaTri.inputMode = "decimal";
    o.chi = taoOChonNguoi(); o.nhan = taoOChonNguoi();
    o.dienGiai = tao("textarea"); o.dienGiai.placeholder = "Có thể để trống";
    than.append(
      o.ghiChu,
      truong("Mã phiếu chi", o.ma), truong("Ngày giờ chi", o.ngay),
      truong("Hạng mục chi *", o.hangMuc), truong("Giá trị *", o.giaTri),
      truong("Người chi tiền", o.chi.boc), truong("Người nhận tiền", o.nhan.boc),
      truong("Hình thức chi", o.hinhThuc),
      truong("Trạng thái", o.trangThai),
      truong("Diễn giải", o.dienGiai, true),
    );
    o.loi = tao("span", "pc-loi"); o.loi.setAttribute("role", "alert");
    o.nutDong = tao("button", "", "Đóng"); o.nutDong.type = "button";
    o.nutLuu = tao("button", "chinh", "Lưu"); o.nutLuu.type = "button";
    const chan = tao("div", "pc-chan"); chan.append(o.loi, o.nutDong, o.nutLuu);
    hop.append(o.tieuDe, than, chan);
    document.body.appendChild(hop);
    o.nutDong.addEventListener("click", () => hop.close());
    o.nutLuu.addEventListener("click", luu);
  }

  const dinhDangTien = (so) => Number(so).toLocaleString("vi-VN");
  function ngayGioChoO(chuoi) { return (chuoi || "").replace(" ", "T").slice(0, 16); }
  function bayGio() {
    const d = new Date(), p = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
  }

  async function taiDanhSachNguoi() {
    const [a, b] = await Promise.all([
      fetch("/doi-tac?la_noi_bo=true&chi_dang_giao_dich=true").then((r) => r.json()),
      fetch("/doi-tac?la_nha_cung_cap=true&chi_dang_giao_dich=true").then((r) => r.json()),
    ]);
    nhanVien = a; nhaCungCap = b;
  }

  // Đặt dữ liệu lên form. p: phiếu chi đã có, hoặc null (mới)
  function dat(p, macDinh, phieuNhap) {
    const huy = p && p.trang_thai === "da_huy";
    dangMo = p;
    o.loi.textContent = "";
    o.tieuDe.textContent = p ? "Phiếu chi " + p.ma_phieu : "Thêm phiếu chi";
    if (huy) o.tieuDe.appendChild(tao("span", "pc-nhan da_huy", "Đã hủy"));
    const d = p || macDinh || {};
    o.ma.value = p ? p.ma_phieu : "Tự tạo khi lưu";
    o.ngay.value = p ? ngayGioChoO(p.ngay_gio) : bayGio();
    o.hangMuc.value = d.hang_muc || "chi_khac";
    o.giaTri.value = d.gia_tri || "";
    o.hinhThuc.value = d.hinh_thuc || "tien_mat";
    o.dienGiai.value = d.dien_giai || "";
    napDanhSach(o.chi, nhanVien, d.nguoi_chi_id, d.nguoi_chi_ten);
    napDanhSach(o.nhan, nhaCungCap, d.nguoi_nhan_id, d.nguoi_nhan_ten);
    // Ghi chú khi phiếu chi gắn với phiếu nhập
    const maPn = p ? p.ma_phieu_nhap : (phieuNhap && phieuNhap.ma_phieu);
    o.ghiChu.hidden = !maPn;
    if (maPn) {
      o.ghiChu.textContent = phieuNhap
        ? `Trả tiền cho phiếu nhập ${maPn}. Còn nợ: ${dinhDangTien(phieuNhap.con_no)} đ (có thể trả một phần).`
        : `Trả tiền cho phiếu nhập ${maPn}.`;
    }
    if (p && Number(p.giam_tru) > 0) { o.ghiChu.hidden = false; o.ghiChu.textContent += ` Làm tròn / giảm trừ: ${dinhDangTien(p.giam_tru)} đ (không tính vào số tiền thực).`; }
    for (const e of [o.ngay, o.hangMuc, o.giaTri, o.hinhThuc, o.dienGiai, o.chi.chon, o.chi.tay, o.nhan.chon, o.nhan.tay]) e.disabled = !!huy;
    o.trangThai.value = p ? p.trang_thai : "hoan_thanh";
    o.trangThai.disabled = !p || !!huy;
    o.nutLuu.hidden = !!huy;
    if (!hop.open) hop.showModal();
  }

  async function moThem(tuyChon, khiXong) {
    dung(); khiXongHienTai = khiXong;
    await taiDanhSachNguoi();
    let phieuNhap = null, macDinh = null;
    if (tuyChon && tuyChon.phieuNhapId) {
      const r = await fetch("/phieu-nhap/" + tuyChon.phieuNhapId);
      if (!r.ok) { ThaoTac.thongBao(await ThaoTac.layLoi(r, "Không tìm thấy phiếu nhập."), "loi"); return; }
      phieuNhap = await r.json();
      macDinh = {
        hang_muc: "tra_tien_hang", gia_tri: phieuNhap.con_no,
        dien_giai: `Thanh toán tiền nhập hàng của ${phieuNhap.ma_phieu}`,
        nguoi_nhan_id: phieuNhap.nha_cung_cap_id, nguoi_nhan_ten: phieuNhap.ten_nha_cung_cap,
      };
      // Phiếu nhập chưa hoàn thành hoặc đã trả đủ thì không còn gì để trả
      if (phieuNhap.trang_thai !== "hoan_thanh" || !(phieuNhap.con_no > 0)) {
        ThaoTac.thongBao(`Phiếu ${phieuNhap.ma_phieu} không còn khoản nào cần trả.`, "loi"); return;
      }
    }
    o.phieuNhapId = phieuNhap ? phieuNhap.id : null;
    o.conNo = phieuNhap ? Number(phieuNhap.con_no) : 0;
    dat(null, macDinh, phieuNhap);
    o.giaTri.focus();
  }

  async function moSua(id, khiXong) {
    dung(); khiXongHienTai = khiXong;
    const r = await fetch("/phieu-chi/" + id);
    if (!r.ok) { ThaoTac.thongBao(await ThaoTac.layLoi(r, "Không tìm thấy phiếu chi."), "loi"); return; }
    await taiDanhSachNguoi();
    o.phieuNhapId = null; o.conNo = 0;
    dat(await r.json(), null, null);
  }

  // Hỏi khi tiền thực chi nhỏ hơn số còn nợ một khoản nhỏ (<= 10.000 đ): giữ công nợ hay làm tròn.
  // Trả về "no" (giữ công nợ), "giam" (làm tròn / giảm trừ phần chênh) hoặc null (quay lại).
  function hoiGhiNhanNo(chenh, vietLai) {
    return new Promise((xong) => {
      const h = tao("dialog"); h.id = "hop-hoi-no";
      h.style.cssText = "width:min(460px,92vw);padding:0;border:1px solid #d6dad3;border-radius:10px;color:#1d2723;font-family:inherit";
      const t = tao("div", "", ""); t.style.cssText = "padding:16px 20px;line-height:1.5";
      t.textContent = `Tiền thực chi < giá trị còn nợ ${dinhDangTien(chenh)} đ, bạn có muốn ghi nhận công nợ không?`;
      const c = tao("div", ""); c.style.cssText = "padding:12px 20px;border-top:1px solid #d6dad3;display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap";
      let kq = null;
      const nut = (chu, v, chinh) => {
        const b = tao("button", chinh ? "chinh" : "", chu); b.type = "button";
        b.style.cssText = "padding:8px 14px;border:1px solid " + (chinh ? "#0e6655" : "#d6dad3") + ";border-radius:6px;font:inherit;cursor:pointer;background:" + (chinh ? "#0e6655;color:#fff;font-weight:600" : "#fff");
        b.addEventListener("click", () => { kq = v; h.close(); }); return b;
      };
      c.append(nut("Quay lại", null), nut("Không – làm tròn", "giam"), nut("Ghi nhận công nợ", "no", true));
      h.append(t, c); document.body.appendChild(h);
      h.addEventListener("close", () => { h.remove(); xong(kq); });
      h.showModal();
    });
  }

  async function luu() {
    o.loi.textContent = "";
    const chi = docNguoi(o.chi), nhan = docNguoi(o.nhan);
    const huyPhieu = !!dangMo && o.trangThai.value === "da_huy";
    if (huyPhieu && !(await ThaoTac.xacNhan(`Hủy phiếu chi ${dangMo.ma_phieu}? Phiếu vẫn được giữ trong danh sách với trạng thái Đã hủy và chỉ xem được.`, { nutCo: "Hủy phiếu", nguy: true }))) return;
    const noiDung = {
      trang_thai: o.trangThai.value,
      hang_muc: o.hangMuc.value, gia_tri: Number(o.giaTri.value || 0), ngay_gio: o.ngay.value,
      dien_giai: o.dienGiai.value, hinh_thuc: o.hinhThuc.value,
      nguoi_chi_id: chi.id, nguoi_chi_ten: chi.ten, nguoi_nhan_id: nhan.id, nguoi_nhan_ten: nhan.ten,
      phieu_nhap_id: dangMo ? dangMo.phieu_nhap_id : o.phieuNhapId,
      giam_tru: dangMo ? Number(dangMo.giam_tru || 0) : 0,
    };
    // Phiếu mới gắn với phiếu còn nợ: thiếu một khoản nhỏ (<= 10.000 đ) thì hỏi giữ công nợ hay làm tròn
    if (!dangMo && noiDung.phieu_nhap_id && o.conNo > 0) {
      const chenh = Math.round((o.conNo - noiDung.gia_tri) * 100) / 100;
      if (noiDung.gia_tri > 0 && chenh > 0 && chenh <= 10000) {
        const lua = await hoiGhiNhanNo(chenh);
        if (lua === null) return;
        if (lua === "giam") noiDung.giam_tru = chenh;
      }
    }
    o.nutLuu.disabled = true;
    try {
      const r = await fetch(dangMo ? "/phieu-chi/" + dangMo.id : "/phieu-chi", {
        method: dangMo ? "PUT" : "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(noiDung),
      });
      if (!r.ok) { o.loi.textContent = await ThaoTac.layLoi(r, "Không lưu được phiếu chi."); return; }
      const p = await r.json();
      hop.close();
      ThaoTac.thongBao(huyPhieu ? `Đã hủy phiếu chi ${p.ma_phieu}.` : dangMo ? `Đã lưu phiếu chi ${p.ma_phieu}.` : `Đã tạo phiếu chi ${p.ma_phieu}.`);
      if (khiXongHienTai) khiXongHienTai(p);
    } finally { o.nutLuu.disabled = false; }
  }

  // Xóa phiếu chi: phiếu đang hoàn thành chỉ chuyển sang Đã hủy (còn dấu vết); phiếu đã hủy thì xóa hẳn
  async function xoa(phieu, khiXong) {
    const huy = phieu.trang_thai === "da_huy";
    const hoi = huy ? `Xóa phiếu chi ${phieu.ma_phieu}? Phiếu sẽ biến mất khỏi danh sách (vẫn được giữ trong cơ sở dữ liệu).`
      : `Hủy phiếu chi ${phieu.ma_phieu}? Phiếu vẫn được giữ trong danh sách với trạng thái Đã hủy` +
        (phieu.phieu_nhap_id ? " và số tiền sẽ trở lại thành còn nợ của phiếu nhập." : ".");
    if (!(await ThaoTac.xacNhan(hoi))) return;
    const r = await fetch("/phieu-chi/" + phieu.id, { method: "DELETE" });
    if (!r.ok) { ThaoTac.thongBao(await ThaoTac.layLoi(r, "Không xóa được phiếu chi."), "loi"); return; }
    ThaoTac.thongBao(huy ? `Đã xóa phiếu chi ${phieu.ma_phieu}.` : `Đã hủy phiếu chi ${phieu.ma_phieu}.`);
    if (khiXong) khiXong();
  }

  window.PhieuChiForm = { moThem, moSua, xoa };
})();

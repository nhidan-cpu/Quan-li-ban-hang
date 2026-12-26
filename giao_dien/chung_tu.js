// Danh sách chứng từ phát sinh của một phiếu nhập / phiếu bán (phiếu chi, phiếu thu, phiếu trả hàng), đặt ở chân form.
// Nạp: thao_tac.js, rồi phieu_chi.js (phiếu nhập) hoặc phieu_thu.js (phiếu bán), rồi chung_tu.js.
//   ChungTu.tai(vung, "phieu-nhap" | "phieu-ban", phieuId, khiDoi)
// Bấm vào một chứng từ thì mở chi tiết (phiếu chi / phiếu thu mở form xem / sửa ngay tại chỗ); khiDoi chạy sau khi sửa xong.
(function () {
  const kieu = document.createElement("style");
  kieu.textContent = `
    .chung-tu { margin: 10px 0 0; border: 1px solid #d6dad3; border-radius: 8px; background: #fff; font-size: 14px; }
    .chung-tu summary { cursor: pointer; padding: 8px 12px; font-weight: 600; color: #0e6655; }
    .chung-tu table { width: 100%; border-collapse: collapse; }
    .chung-tu th, .chung-tu td { padding: 6px 12px; text-align: left; border-top: 1px solid #e6e9e3; }
    .chung-tu th { font-size: 12px; color: #5d6a64; font-weight: 600; }
    .chung-tu td.so { text-align: right; white-space: nowrap; }
    .chung-tu tr.bam { cursor: pointer; }
    .chung-tu tr.bam:hover { background: #eef6f2; }
    .chung-tu .huy { color: #b23a2b; }
    .chung-tu .trong { padding: 8px 12px; color: #5d6a64; border-top: 1px solid #e6e9e3; }
  `;
  document.head.appendChild(kieu);

  const TEN_LOAI = { phieu_chi: "Phiếu chi", phieu_thu: "Phiếu thu", tra_hang: "Trả hàng" };
  const TEN_TT = { hoan_thanh: "Hoàn thành", da_huy: "Đã hủy" };
  const ngayGio = (s) => { const [n, g] = s.split(" "); return `${n.split("-").reverse().join("/")} ${(g || "").slice(0, 5)}`; };

  async function tai(vung, loaiGoc, phieuId, khiDoi) {
    vung.innerHTML = "";
    if (!phieuId) return;
    let ds;
    try {
      const ph = await fetch(`/${loaiGoc}/${phieuId}/chung-tu`);
      if (!ph.ok) return;
      ds = await ph.json();
    } catch (e) { return; }
    const lamMoi = () => { tai(vung, loaiGoc, phieuId, khiDoi); if (khiDoi) khiDoi(); };
    const khung = document.createElement("details");
    khung.className = "chung-tu";
    khung.open = ds.length > 0;
    const tieuDe = document.createElement("summary");
    tieuDe.textContent = `Chứng từ phát sinh (${ds.length})`;
    khung.appendChild(tieuDe);
    if (ds.length === 0) {
      const t = document.createElement("div"); t.className = "trong"; t.textContent = "Phiếu này chưa phát sinh chứng từ nào."; khung.appendChild(t);
    } else {
      const bang = document.createElement("table");
      bang.innerHTML = "<thead><tr><th>Mã phiếu</th><th>Loại</th><th>Ngày giờ</th><th class='so' style='text-align:right'>Số tiền</th><th>Trạng thái</th></tr></thead>";
      const than = document.createElement("tbody");
      for (const c of ds) {
        const tr = document.createElement("tr");
        const o = (nd, lop) => { const td = document.createElement("td"); td.textContent = nd; if (lop) td.className = lop; return td; };
        tr.append(o(c.ma_phieu), o(TEN_LOAI[c.loai] || c.loai), o(ngayGio(c.ngay_gio)),
          o(c.gia_tri == null ? "" : Number(c.gia_tri).toLocaleString("vi-VN"), "so"), o(TEN_TT[c.trang_thai] || c.trang_thai, c.trang_thai === "da_huy" ? "huy" : ""));
        if (c.loai === "phieu_chi" && window.PhieuChiForm) { tr.className = "bam"; tr.addEventListener("click", () => PhieuChiForm.moSua(c.id, lamMoi)); }
        else if (c.loai === "phieu_thu" && window.PhieuThuForm) { tr.className = "bam"; tr.addEventListener("click", () => PhieuThuForm.moSua(c.id, lamMoi)); }
        else if (c.loai === "tra_hang") { tr.className = "bam"; tr.addEventListener("click", () => window.open(`/trang/tra-hang?loai=${loaiGoc === "phieu-nhap" ? "da_nhap" : "da_ban"}`, "_blank")); }
        than.appendChild(tr);
      }
      bang.appendChild(than);
      khung.appendChild(bang);
    }
    vung.appendChild(khung);
  }

  window.ChungTu = { tai };
})();

// Phiên làm việc dùng chung cho mọi trang: hết phiên thì quay về trang đăng nhập, ẩn bớt mục menu mà vai trò không dùng được,
// hiện tên người đăng nhập kèm "Đổi mật khẩu" và "Đăng xuất". Nạp bằng: <script src="/tai-nguyen/phien.js"></script>
(function () {
  const fetchGoc = window.fetch.bind(window);
  window.fetch = async function (...doiSo) {
    const phanHoi = await fetchGoc(...doiSo);
    if (phanHoi.status === 401 && !location.pathname.startsWith("/trang/dang-nhap")) location.href = "/trang/dang-nhap";
    return phanHoi;
  };

  const kieu = document.createElement("style");
  kieu.textContent = `
    nav.menu.dang-cho { visibility: hidden; }
    nav.menu { flex-wrap: wrap; row-gap: 6px; align-items: baseline; }
    nav.menu a, nav.menu summary { white-space: nowrap; }
    .nguoi-dung-menu { margin-left: auto; color: #5d6a64; display: flex; gap: 10px; align-items: baseline; white-space: nowrap; }
    .nguoi-dung-menu b { color: #1d2723; font-weight: 600; }
    dialog.doi-mat-khau { border: 0; border-radius: 12px; padding: 20px 22px; width: min(380px, 92vw); box-shadow: 0 10px 40px rgba(0,0,0,.3); font-family: system-ui, "Segoe UI", sans-serif; color: #1d2723; }
    dialog.doi-mat-khau::backdrop { background: rgba(20, 30, 26, .45); }
    dialog.doi-mat-khau h3 { margin: 0 0 12px; }
    dialog.doi-mat-khau label { display: block; font-size: 13px; color: #5d6a64; margin: 10px 0 4px; }
    dialog.doi-mat-khau input { width: 100%; box-sizing: border-box; padding: 8px 10px; border: 1px solid #d6dad3; border-radius: 6px; font: inherit; }
    dialog.doi-mat-khau .loi { color: #b23a2b; font-size: 14px; min-height: 18px; margin: 10px 0 0; }
    dialog.doi-mat-khau .nut { display: flex; justify-content: flex-end; gap: 8px; margin-top: 12px; }
    dialog.doi-mat-khau button { padding: 8px 14px; border: 1px solid #d6dad3; border-radius: 6px; background: #fff; font: inherit; cursor: pointer; }
    dialog.doi-mat-khau button.chinh { background: #0e6655; border-color: #0e6655; color: #fff; font-weight: 600; }
  `;
  document.head.appendChild(kieu);

  let giaiQuyet;
  const sanSang = new Promise((r) => { giaiQuyet = r; });
  window.PhienLamViec = { sanSang, nguoi: null };

  // Ô nhập số trên mọi form: không cho gõ hay dán dấu "-" (cũng bỏ "+", "e" mà ô số của trình duyệt cho gõ)
  const laOSo = (o) => o && o.tagName === "INPUT" && (o.type === "number" || (o.type === "text" && o.getAttribute("inputmode") === "decimal"));
  document.addEventListener("keydown", (su) => {
    if (laOSo(su.target) && !su.ctrlKey && !su.metaKey && ["-", "+", "e", "E"].includes(su.key)) {
      if (su.target.type === "number" || su.key === "-" || su.key === "+") su.preventDefault();
    }
  }, true);
  document.addEventListener("input", (su) => {
    const o = su.target;
    if (laOSo(o) && /[-+]/.test(o.value)) {
      const sach = o.value.replace(/[-+]/g, "");
      if (sach !== o.value) { o.value = sach; o.dispatchEvent(new Event("input", { bubbles: true })); }
    }
  }, true);

  function duocPhep(nguoi, href) {
    let url;
    try { url = new URL(href, location.origin); } catch (e) { return true; }
    if (url.origin !== location.origin) return true;
    const duong = url.pathname;
    if (duong === "/") return nguoi.cac_trang.includes("/");
    if (!nguoi.cac_trang.some((t) => t !== "/" && (duong === t || duong.startsWith(t + "/")))) return false;
    if (duong === "/trang/bao-cao") return nguoi.bao_cao.includes(url.searchParams.get("loai") || "ban-hang");
    if (duong === "/trang/tra-hang") return nguoi.tra_hang.includes(url.searchParams.get("loai") === "da_nhap" ? "da_nhap" : "da_ban");
    return true;
  }

  function hopDoiMatKhau() {
    const hop = document.createElement("dialog");
    hop.className = "doi-mat-khau";
    hop.innerHTML = `<h3>Đổi mật khẩu</h3>
      <label>Mật khẩu hiện tại</label><input type="password" id="mk-cu" autocomplete="current-password">
      <label>Mật khẩu mới (ít nhất 6 ký tự)</label><input type="password" id="mk-moi" autocomplete="new-password">
      <label>Nhập lại mật khẩu mới</label><input type="password" id="mk-lai" autocomplete="new-password">
      <p class="loi" id="mk-loi" role="alert"></p>
      <div class="nut"><button type="button" id="mk-huy">Hủy</button><button type="button" class="chinh" id="mk-luu">Đổi mật khẩu</button></div>`;
    document.body.appendChild(hop);
    const o = (id) => hop.querySelector("#" + id);
    o("mk-huy").onclick = () => { hop.close(); hop.remove(); };
    o("mk-luu").onclick = async () => {
      if (o("mk-moi").value !== o("mk-lai").value) { o("mk-loi").textContent = "Hai lần nhập mật khẩu mới chưa giống nhau."; return; }
      const phanHoi = await fetch("/nguoi-dung/toi/mat-khau", { method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mat_khau_cu: o("mk-cu").value, mat_khau_moi: o("mk-moi").value }) });
      if (!phanHoi.ok) {
        let loi = "Không đổi được mật khẩu.";
        try { const d = await phanHoi.json(); if (typeof d.detail === "string") loi = d.detail; } catch (e) { /* bỏ qua */ }
        o("mk-loi").textContent = loi; return;
      }
      hop.innerHTML = '<h3>Đã đổi mật khẩu</h3><p>Các nơi khác đang đăng nhập bằng tài khoản này đã bị đăng xuất.</p>';
      setTimeout(() => { hop.close(); hop.remove(); }, 1800);
    };
    hop.showModal();
    o("mk-cu").focus();
  }

  const dangXuat = async () => {
    await fetchGoc("/dang-xuat", { method: "POST" });
    location.href = "/trang/dang-nhap";
  };
  Object.assign(window.PhienLamViec, { duocPhep, doiMatKhau: hopDoiMatKhau, dangXuat });

  const menu = () => document.querySelector("nav.menu");
  const chuanBi = () => { const n = menu(); if (n) n.classList.add("dang-cho"); };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", chuanBi); else chuanBi();

  async function chay() {
    if (document.readyState === "loading") await new Promise((xong) => document.addEventListener("DOMContentLoaded", xong));
    const phanHoi = await fetchGoc("/nguoi-dung/toi");
    if (phanHoi.status === 401) { location.href = "/trang/dang-nhap"; return; }
    if (!phanHoi.ok) { const n = menu(); if (n) n.classList.remove("dang-cho"); return; }
    const nguoi = await phanHoi.json();
    window.PhienLamViec.nguoi = nguoi;
    const n = menu();
    if (n) {
      // Trang chưa chuyển sang giao diện mới vẫn có đường về Tổng quan (chỉ vai trò được xem)
      if (duocPhep(nguoi, "/trang/tong-quan") && !n.querySelector('a[href="/trang/tong-quan"]')) {
        const a = document.createElement("a"); a.href = "/trang/tong-quan"; a.textContent = "Tổng quan"; n.prepend(a);
      }
      n.querySelectorAll("a[href]").forEach((a) => { if (!duocPhep(nguoi, a.getAttribute("href"))) a.remove(); });
      n.querySelectorAll("details.menu-con").forEach((d) => { if (!d.querySelector(".menu-xo a")) d.remove(); });
      const khung = document.createElement("span");
      khung.className = "nguoi-dung-menu";
      khung.innerHTML = '<span><b></b> (<span class="vt"></span>)</span><a href="#" id="nut-doi-mk">Đổi mật khẩu</a><a href="#" id="nut-dang-xuat">Đăng xuất</a>';
      khung.querySelector("b").textContent = nguoi.ten_hien_thi;
      khung.querySelector(".vt").textContent = nguoi.ten_vai_tro;
      n.appendChild(khung);
      khung.querySelector("#nut-doi-mk").onclick = (e) => { e.preventDefault(); hopDoiMatKhau(); };
      khung.querySelector("#nut-dang-xuat").onclick = (e) => { e.preventDefault(); dangXuat(); };
      n.classList.remove("dang-cho");
    }
    giaiQuyet(nguoi);
  }
  chay();
})();

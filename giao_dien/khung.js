// Khung giao diện dùng chung theo mẫu mới: dựng menu trái (ẩn mục mà vai trò không vào được) và thanh trên, rồi đưa nội dung
// của trang vào vùng bên phải. Cách dùng trong một trang (đặt ngay đầu <body>):
//   <link rel="stylesheet" href="/tai-nguyen/khung.css">   (trong <head>)
//   <script src="/tai-nguyen/phien.js"></script><script src="/tai-nguyen/khung.js"></script>
// Nội dung trang viết ngay sau đó như bình thường. Muốn thêm gì lên thanh trên: #khe-tren-trai, #khe-tren-phai.
(function () {
  "use strict";
  const MENU = [
    { ten: "Tổng quan", icon: "nha", href: "/trang/tong-quan" },
    { ten: "Hàng hóa", icon: "hop", con: [
        { ten: "Danh sách hàng hóa", href: "/" }, { ten: "Bảng giá", href: "/trang/bang-gia" }, { ten: "Định mức giá", href: "/trang/dinh-muc-gia" } ] },
    { ten: "Nhập hàng", icon: "xe", con: [
        { ten: "Phiếu nhập", href: "/trang/phieu-nhap" }, { ten: "Trả hàng đã nhập", href: "/trang/tra-hang?loai=da_nhap" } ] },
    { ten: "Bán hàng", icon: "gio", con: [
        { ten: "Phiếu bán", href: "/trang/phieu-ban" }, { ten: "Trả hàng đã bán", href: "/trang/tra-hang?loai=da_ban" } ] },
    { ten: "Đối tác", icon: "nguoi", con: [
        { ten: "Khách hàng", href: "/trang/doi-tac?tab=khach-hang" }, { ten: "Nhà cung cấp", href: "/trang/doi-tac?tab=nha-cung-cap" }, { ten: "Nhân viên", href: "/trang/doi-tac?tab=nhan-vien" } ] },
    { ten: "Thu chi", icon: "vi", con: [
        { ten: "Chi", href: "/trang/thu-chi?tab=chi" }, { ten: "Thu", href: "/trang/thu-chi?tab=thu" } ] },
    { ten: "Công nợ", icon: "vi", con: [
        { ten: "Phải thu", href: "/trang/cong-no?tab=thu" }, { ten: "Phải chi", href: "/trang/cong-no?tab=chi" } ] },
    { ten: "Kho", icon: "kho", con: [
        { ten: "Danh sách kho", href: "/trang/kho" }, { ten: "Kiểm kê", href: "/trang/kiem-ke" } ] },
    { ten: "Danh sách phiếu", icon: "bao-cao", href: "/trang/danh-sach-phieu" },
    { ten: "Báo cáo", icon: "bao-cao", con: [
        { ten: "Báo cáo bán hàng", href: "/trang/bao-cao?loai=ban-hang" }, { ten: "Báo cáo nhập hàng", href: "/trang/bao-cao?loai=nhap-hang" },
        { ten: "Báo cáo lợi nhuận", href: "/trang/bao-cao?loai=loi-nhuan" }, { ten: "Lợi nhuận theo đơn hàng", href: "/trang/bao-cao?loai=don-hang" }, { ten: "Báo cáo tồn kho", href: "/trang/bao-cao?loai=ton-kho" },
        { ten: "Sổ quỹ thu chi", href: "/trang/bao-cao?loai=so-quy" }, { ten: "Báo cáo công nợ", href: "/trang/bao-cao?loai=cong-no" } ] },
    { ten: "Cài đặt", icon: "cai-dat", href: "/trang/cai-dat" },
  ];

  const BIEU_TUONG = {
    "nha": '<path d="M3 11 12 3l9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" fill="currentColor"/>',
    "hop": '<path d="M12 2 3 7v10l9 5 9-5V7zM3.3 7.2 12 12l8.7-4.8M12 12v10" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>',
    "xe": '<path d="M2 6h12v9H2zM14 9h4l3 3v3h-7zM6 19a2 2 0 1 0 0-.1M17 19a2 2 0 1 0 0-.1" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>',
    "gio": '<path d="M2 3h3l2.5 12h11L21 7H6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="9" cy="20" r="1.6" fill="currentColor"/><circle cx="17" cy="20" r="1.6" fill="currentColor"/>',
    "nguoi": '<circle cx="9" cy="8" r="3.5" fill="currentColor"/><path d="M2 20c0-4 3-6 7-6s7 2 7 6zM17 11a3 3 0 1 0 0-6M18 14c3 .3 4 2.5 4 6h-3" fill="currentColor" opacity=".85"/>',
    "vi": '<path d="M3 7h15a3 3 0 0 1 3 3v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM3 7V6a2 2 0 0 1 2-2h11" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><circle cx="16.5" cy="14" r="1.4" fill="currentColor"/>',
    "kho": '<path d="M3 10 12 4l9 6v10H3zM8 20v-6h8v6" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>',
    "bao-cao": '<path d="M5 20V10M12 20V4M19 20v-7" stroke="currentColor" stroke-width="3" stroke-linecap="round"/>',
    "cai-dat": '<circle cx="12" cy="12" r="3" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
    "gio-cua": '<path d="M2 3h3l2.5 12h11L21 7H6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="9" cy="20" r="1.6" fill="currentColor"/><circle cx="17" cy="20" r="1.6" fill="currentColor"/>',
    "tien": '<rect x="3" y="6" width="18" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="2.5" fill="currentColor"/>',
    "tai-lieu": '<path d="M6 3h9l4 4v14H6zM9 12h7M9 16h7M9 8h3" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>',
    "bat-tay": '<path d="M3 12l4-4 4 2 4-2 6 5-5 5-3-1-3 2-6-4z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>',
  };
  
  const svg = (ten) => `<svg viewBox="0 0 24 24" aria-hidden="true">${BIEU_TUONG[ten] || ""}</svg>`;
  const MUI = '<svg class="mui" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>';
  const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // Mục đang xem: so đường dẫn; mục có ?tab= / ?loai= thì phải trùng cả tham số đó
  function laHienTai(href) {
    if (!href) return false;
    const u = new URL(href, location.origin), now = new URLSearchParams(location.search);
    if (u.pathname !== location.pathname) return false;
    for (const k of ["tab", "loai"]) if (u.searchParams.has(k) && u.searchParams.get(k) !== now.get(k)) return false;
    return true;
  }

  function dungMenu(nguoi) {
    // Có phiên làm việc thì chờ biết vai trò mới hiện mục menu (tránh nháy hiện rồi ẩn)
    const duoc = (href) => (!window.PhienLamViec || !window.PhienLamViec.duocPhep) ? true : (nguoi ? window.PhienLamViec.duocPhep(nguoi, href) : false);
    let h = `<div class="thuong-hieu"><svg viewBox="0 0 40 40" fill="none" stroke="#fff" stroke-width="2.4" stroke-linejoin="round"><path d="M6 14 9 6h22l3 8M6 14h28v4a4 4 0 0 1-7 2.5A4 4 0 0 1 20 20a4 4 0 0 1-7 .5A4 4 0 0 1 6 18zM9 24v10h22V24M16 34v-7h8v7"/></svg><span>${esc((nguoi && nguoi.ten_cua_hang) || "Quản lý bán hàng").replace(/ /, "<br>")}</span></div>`;
    for (const muc of MENU) {
      if (muc.con) {
        const con = muc.con.filter((c) => duoc(c.href));
        if (!con.length) continue;
        h += `<details class="nhom"${con.some((c) => laHienTai(c.href)) ? " open" : ""}><summary class="muc">${svg(muc.icon)}<span>${esc(muc.ten)}</span>${MUI}</summary><div class="con">` +
          con.map((c) => `<a href="${esc(c.href)}"${laHienTai(c.href) ? ' class="hien-tai"' : ""}>${esc(c.ten)}</a>`).join("") + `</div></details>`;
      } else if (duoc(muc.href)) {
        h += `<a class="muc${laHienTai(muc.href) ? " hien-tai" : ""}" href="${esc(muc.href)}">${svg(muc.icon)}<span>${esc(muc.ten)}</span></a>`;
      }
    }
    if (nguoi) {
      const chuDau = nguoi.ten_hien_thi.trim().split(/\s+/).map((t) => t[0]).join("").slice(-2).toUpperCase();
      h += `<div class="chan-menu"><div class="nguoi-dung"><div class="anh-dai-dien">${esc(chuDau)}</div><div>${esc(nguoi.ten_hien_thi)}<small>${esc(nguoi.ten_vai_tro)}</small></div></div>
        <button type="button" class="dong-chan" id="khung-doi-mk"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>Đổi mật khẩu</button>
        <button type="button" class="dong-chan" id="khung-dang-xuat"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h4M16 8l4 4-4 4M20 12H9"/></svg>Đăng xuất</button></div>`;
    }
    const m = document.getElementById("menu-trai");
    m.innerHTML = h;
    const doiMk = document.getElementById("khung-doi-mk"), dx = document.getElementById("khung-dang-xuat");
    if (doiMk) doiMk.onclick = () => window.PhienLamViec.doiMatKhau();
    if (dx) dx.onclick = () => window.PhienLamViec.dangXuat();
  }

  // Dựng khung ngay khi script chạy (nội dung trang đến sau, được chuyển vào khung ở DOMContentLoaded)
  const khung = document.createElement("div");
  khung.className = "khung";
  khung.innerHTML = `<aside class="menu-trai" id="menu-trai" aria-label="Menu chính"></aside>
    <main class="noi-dung" id="noi-dung-trang"><header class="thanh-tren">
      <button class="nut-menu" id="nut-menu" type="button" aria-label="Mở menu"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 6h16M4 12h16M4 18h16"/></svg></button>
      <div id="khe-tren-trai"></div><div class="khe-tren-phai" id="khe-tren-phai"></div></header></main>`;
  document.body.appendChild(khung);
  dungMenu(null);

  document.addEventListener("DOMContentLoaded", () => {
    const vung = document.getElementById("noi-dung-trang");
    for (const nut of [...document.body.childNodes]) {
      if (nut === khung || (nut.nodeType === 1 && (nut.tagName === "SCRIPT" || nut.tagName === "DIALOG"))) continue;
      vung.appendChild(nut);
    }
  });
  document.addEventListener("click", (e) => {
    if (e.target.closest("#nut-menu")) document.body.classList.toggle("mo-menu");
    else if (document.body.classList.contains("mo-menu") && !e.target.closest("#menu-trai")) document.body.classList.remove("mo-menu");
  });
  if (window.PhienLamViec) window.PhienLamViec.sanSang.then(dungMenu);
})();

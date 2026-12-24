"""Chạy toàn bộ kiểm thử.  Chạy từ thư mục gốc:  python -m kiem_thu.chay_tat_ca"""
import sys as _s
if hasattr(_s.stdout, "reconfigure"):
    _s.stdout.reconfigure(encoding="utf-8", errors="replace")
import os, subprocess, sys
from pathlib import Path

thu_muc = Path(__file__).parent
cac_file = sorted(thu_muc.glob("kiem_thu_*.py"))
loi = []
# Windows mặc định dùng bảng mã cp1252/cp1258 khi in qua ống dẫn -> ép UTF-8 cho tiến trình con
moi_truong = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
for f in cac_file:
    ket_qua = subprocess.run([sys.executable, "-m", f"kiem_thu.{f.stem}"],
                             cwd=thu_muc.parent, capture_output=True, text=True, encoding="utf-8", errors="replace", env=moi_truong)
    ok = ket_qua.returncode == 0
    print(("ĐẠT  " if ok else "LỖI  ") + f.name)
    if not ok:
        loi.append(f.name)
        print((ket_qua.stdout or "")[-800:], (ket_qua.stderr or "")[-800:])
print(f"\n{len(cac_file) - len(loi)}/{len(cac_file)} file đạt")
sys.exit(1 if loi else 0)

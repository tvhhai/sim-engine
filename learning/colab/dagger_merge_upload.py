"""Gộp các phần DAgger chạy song song của một lượt, nén zip và chép lên Drive (dùng trong notebook zone_pilot, bước 5).

    python dagger_merge_upload.py <tên lượt> <thư mục local> <thư mục datasets trên Drive>

Phần nào không có ván nào (hết seed mà thầy không sửa được ván nào) thì bỏ qua. Mỗi phần có `dagger_log.json` (số ván giữ, lý do bỏ):
chép sang `<Drive>/../report/<tên lượt>_p<k>_dagger_log.json` để thống kê sau. Chạy lại an toàn: bỏ qua phần đã làm.
"""
import glob
import json
import os
import shutil
import subprocess
import sys

name, loc, ds = sys.argv[1:4]
report = os.path.join(os.path.dirname(ds.rstrip("/")), "report")
os.makedirs(report, exist_ok=True)
parts = []
for p in sorted(glob.glob(f"{loc}/{name}_p[0-9]")):
    info = f"{p}/meta/info.json"
    log = f"{p}/dagger_log.json"
    if os.path.exists(log):
        shutil.copy(log, f"{report}/{os.path.basename(p)}_dagger_log.json")
    if os.path.exists(info) and json.load(open(info)).get("total_episodes", 0) > 0:
        parts.append(p)
print(name, "số phần có ván:", len(parts))
if parts and not os.path.isdir(f"{loc}/{name}"):
    shutil.rmtree(f"{loc}/{name}.tmp", ignore_errors=True)   # .tmp sót từ lần gộp hỏng trước: không xoá thì merge báo FileExistsError mãi
    subprocess.run([sys.executable, "-m", "sim_engine.learning.merge_datasets", "--out", f"{loc}/{name}.tmp", "--repo-id", f"local/{name}", *parts], check=True)
    os.rename(f"{loc}/{name}.tmp", f"{loc}/{name}")
if os.path.isdir(f"{loc}/{name}") and not os.path.exists(f"{ds}/{name}.zip"):
    subprocess.run(f"cd {loc}/{name} && rm -f /content/{name}.zip && zip -qr /content/{name}.zip . && cp /content/{name}.zip {ds}/{name}.zip.tmp && mv {ds}/{name}.zip.tmp {ds}/{name}.zip", shell=True, check=True)
if os.path.isdir(f"{loc}/{name}"):
    n = json.load(open(f"{loc}/{name}/meta/info.json"))["total_episodes"]
    print("OK", name, n, "ván -> Drive", f"{ds}/{name}.zip")
else:
    print("Không có ván nào cho", name)

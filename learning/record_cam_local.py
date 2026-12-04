"""Ghi demo cho một góc camera ngay ở máy nhà (CPU, nhiều tiến trình), cùng tên dataset và cùng seed như notebook Colab `so101_cam_b_colab.ipynb`.

Vì sao ghi ở máy nhà: việc ghi chỉ dùng CPU, mà Colab tính giờ máy GPU kể cả khi GPU rảnh; máy nhà ghi 1 ván hộp ≈ 9 giây một tiến trình.
Ra: D:/vla/cam_<góc>/datasets/<tên>.zip (dataset đã gộp, giải nén được bằng notebook), rồi tải các zip này lên Drive MyDrive/vla/cam_<góc>/datasets/.

    cd <thư mục cha của sim_engine>
    set SIM_REAR_CAM=b   (PowerShell: $env:SIM_REAR_CAM='b')
    D:/vla/venv-lerobot/Scripts/python.exe -m sim_engine.learning.record_cam_local --variant b --what single      # 500 hộp + 500 bóng
    D:/vla/venv-lerobot/Scripts/python.exe -m sim_engine.learning.record_cam_local --variant b --what two         # 200 bố cục x 2 lệnh (cảnh hai vật, bản cũ)
    D:/vla/venv-lerobot/Scripts/python.exe -m sim_engine.learning.record_cam_local --variant b --what four        # 200 bố cục x 4 lệnh = 800 ván (màu + hình)

Chạy lại an toàn: phần nào đã có thư mục thì bỏ qua. Dùng `--workers` để chừa lõi cho việc khác (mặc định 8).
"""

import argparse
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .camera_variants import VARIANTS, variant_dirs

PY = sys.executable


def run_parts(jobs, workers):
    """jobs: [(tên phần, dòng lệnh, thư mục đích)]; chạy song song, ghi vào <đích>.tmp rồi đổi tên khi xong."""
    def one(job):
        name, cmd, dest = job
        if dest.exists():
            return name, 0
        tmp = Path(str(dest) + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        log = open(dest.parent / f"{name}.log", "w", encoding="utf-8")
        rc = subprocess.run(cmd + ["--root", str(tmp)], stdout=log, stderr=subprocess.STDOUT, env=os.environ).returncode
        if rc == 0:
            tmp.rename(dest)
        print(f"{name}: {'xong' if rc == 0 else 'LỖI rc=' + str(rc)}", flush=True)
        return name, rc
    with ThreadPoolExecutor(workers) as ex:
        bad = [n for n, rc in ex.map(one, jobs) if rc]
    if bad:
        raise SystemExit(f"phần lỗi: {bad} (xem log .log cạnh thư mục)")


def merge_and_zip(out_dir, name, parts):
    final = out_dir / name
    if not final.exists():
        tmp = Path(str(final) + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        subprocess.run([PY, "-m", "sim_engine.learning.merge_datasets", "--out", str(tmp), "--repo-id", f"local/{name}", *[str(p) for p in parts]], check=True)
        tmp.rename(final)
    z = out_dir / f"{name}.zip"
    if not z.exists():
        shutil.make_archive(str(z)[:-4], "zip", final)
    print(f"{name}: {z} ({z.stat().st_size / 1e6:.0f} MB)")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--variant", default="b", choices=sorted(VARIANTS))
    parser.add_argument("--what", required=True, choices=["single", "two", "four"])
    parser.add_argument("--root", default="D:/vla", help="thư mục gốc (Drive trên Colab là MyDrive/vla)")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--parts", type=int, default=10)
    args = parser.parse_args()
    os.environ["SIM_REAR_CAM"] = args.variant                      # mọi tiến trình con kế thừa góc này
    d = variant_dirs(args.root, args.variant)
    work = d["datasets"].parent / "datasets_local"                  # chỗ ghi các phần; zip cuối nằm ở d["datasets"]
    work.mkdir(parents=True, exist_ok=True)
    d["datasets"].mkdir(parents=True, exist_ok=True)
    mod = "sim_engine.learning.record_dataset"
    if args.what == "single":
        jobs, names = [], {}
        for name, kind in (("so101_box4v2_rearwrist", "box"), ("so101_ball4v2_rearwrist", "sphere")):
            parts = []
            for k in range(args.parts):
                dest = work / f"{name}_p{k}"
                parts.append(dest)
                jobs.append((f"{name}_p{k}", [PY, "-m", mod, "--kind", kind, "--size", "0.04", "--episodes", "50", "--cameras", "rear,wrist",
                                              "--seed-start", str(3000 + k), "--seed-step", str(args.parts), "--repo-id", f"local/{name}_p{k}"], dest))
            names[name] = parts
        run_parts(jobs, args.workers)
        for name, parts in names.items():
            merge_and_zip(work, name, parts)
        merge_and_zip(d["datasets"], "so101_bbv2_rearwrist", [work / "so101_box4v2_rearwrist", work / "so101_ball4v2_rearwrist"])
    elif args.what == "four":
        name, layouts = "so101_four_rearwrist", 200                  # 200 bố cục x 4 lệnh = 800 ván
        per = layouts // args.parts
        parts, jobs = [], []
        for k in range(args.parts):
            dest = work / f"{name}_p{k}"
            parts.append(dest)
            jobs.append((f"{name}_p{k}", [PY, "-m", "sim_engine.learning.record_four_objects", "--layouts", str(per), "--seed-start", str(8000 + k),
                                          "--seed-step", str(args.parts), "--cameras", "rear,wrist", "--repo-id", f"local/{name}_p{k}"], dest))
        run_parts(jobs, args.workers)
        merge_and_zip(d["datasets"], name, parts)
    else:
        name, layouts = "so101_two_rearwrist", 200
        per = layouts // args.parts
        parts, jobs = [], []
        for k in range(args.parts):
            dest = work / f"{name}_p{k}"
            parts.append(dest)
            jobs.append((f"{name}_p{k}", [PY, "-m", "sim_engine.learning.record_two_objects", "--layouts", str(per), "--seed-start", str(8000 + k),
                                          "--seed-step", str(args.parts), "--cameras", "rear,wrist", "--repo-id", f"local/{name}_p{k}"], dest))
        run_parts(jobs, args.workers)
        merge_and_zip(d["datasets"], name, parts)


if __name__ == "__main__":
    main()

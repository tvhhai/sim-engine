"""Danh sách bố cục demo cho ACT: vài cụm, mỗi cụm nhiều ván lệch nhẹ vài cm, trong vùng giữa của Lab, tránh hộp xám.

Dùng:  python -m sim_engine.learning.make_act_layouts --out-dir results/demo_layouts
Ghi act_tray_box.json và act_tray_sphere.json (danh sách {"seed", "x", "y", "yaw", "cluster"}) cho record_dataset --layout-file.

Vì sao theo cụm: ACT ít demo (60 mỗi loại vật), phủ đều vùng giữa sẽ loãng. Mỗi cụm 10 ván lệch ngẫu nhiên trong đĩa bán kính 3 cm quanh tâm
cụm: đủ để mạng thấy "vật hơi khác chỗ thì tay hơi khác" mà không cần phủ kín. 6 cụm trải góc -30..48 độ, bán kính 26-34 cm.
Mỗi cụm có CANDIDATES ứng viên xếp xen kẽ giữa các cụm: ván hỏng bị bỏ thì ứng viên kế của cùng cụm thay, nên các cụm vẫn gần đều nhau.
Vùng (Lab): bán kính 22-37 cm quanh trục vai (0, -0,15), |góc| <= 60 độ so với hướng +y. Hộp xám ở Lab X -21, Y 0 = thế giới (-0,21; -0,15): bố cục cách hộp < 5 cm bị loại.
Seed chỉ là nhãn ván: 20000+ (hộp) và 21000+ (bóng), không trùng bộ chấm (0-199, <=1022, 2000-2499), validation 2500-2999 hay train cũ 3000+.
"""
import argparse
import json
import math
import random
from pathlib import Path

from .. import config

PAN = config.PICK_PAN_XY
R_MIN, R_MAX, ANGLE_MAX = 0.22, 0.37, 60.0
TRAY_XY, TRAY_HALF, CLEAR = (-0.21, -0.15), (0.06, 0.05), 0.05    # toạ độ THẾ GIỚI; Lab hiện X -21, Y 0 vì Lab tính từ trục khớp 1 (0; -0,15)
CENTERS = ((-30, 0.34), (-12, 0.27), (0, 0.33), (14, 0.26), (30, 0.34), (48, 0.28))    # (góc độ, bán kính m)
JITTER = 0.03          # bán kính đĩa lệch quanh tâm cụm (m)
CANDIDATES = 14
SEED_BASE = {"box": 20000, "sphere": 21000}


def polar(angle_deg, radius):
    a = math.radians(angle_deg)
    return PAN[0] + radius * math.sin(a), PAN[1] + radius * math.cos(a)


def valid(x, y):
    r, a = math.hypot(x - PAN[0], y - PAN[1]), math.degrees(math.atan2(x - PAN[0], y - PAN[1]))
    near_tray = abs(x - TRAY_XY[0]) < TRAY_HALF[0] + CLEAR and abs(y - TRAY_XY[1]) < TRAY_HALF[1] + CLEAR
    return R_MIN <= r <= R_MAX and abs(a) <= ANGLE_MAX and not near_tray


def layouts(kind, rng):
    per_cluster = []
    for index, (angle, radius) in enumerate(CENTERS):
        cx, cy = polar(angle, radius)
        points = []
        while len(points) < CANDIDATES:
            d, t = JITTER * math.sqrt(rng.random()), rng.uniform(0, 2 * math.pi)
            x, y = cx + d * math.cos(t), cy + d * math.sin(t)
            if valid(x, y):
                points.append({"x": round(x, 4), "y": round(y, 4), "yaw": 0.0, "cluster": index})
        per_cluster.append(points)
    out = [per_cluster[c][j] for j in range(CANDIDATES) for c in range(len(CENTERS))]      # xen kẽ giữa các cụm
    for i, item in enumerate(out):
        item["seed"] = SEED_BASE[kind] + i
    return [{"seed": item["seed"], **{k: v for k, v in item.items() if k != "seed"}} for item in out]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out-dir", default="results/demo_layouts")
    args = parser.parse_args()
    for center in CENTERS:
        assert valid(*polar(*center)), center
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for kind in ("box", "sphere"):
        items = layouts(kind, random.Random(7 if kind == "box" else 8))
        (out / f"act_tray_{kind}.json").write_text(json.dumps(items, indent=1), encoding="utf-8")
        print(kind, len(items), "bố cục,", len(CENTERS), "cụm ->", out / f"act_tray_{kind}.json")


if __name__ == "__main__":
    main()

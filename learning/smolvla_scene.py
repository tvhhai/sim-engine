"""Cảnh SmolVLA: ba hộp vuông ĐỎ / XANH LÁ / CAM + (khoảng 30% bố cục) một vật xám gây nhiễu, đích là hộp xám chữ nhật (tray) ở Lab X -21, Y 0 (thế giới -0,21; -0,15).

Một bố cục = vị trí ba hộp màu (và vật xám nếu có). Cùng một bố cục ghi BA ván, mỗi ván một màu đích ("Pick up the red box and place it in the gray tray"...):
cùng ảnh đầu, chỉ đổi chữ là tay đổi mục tiêu, hai hộp màu còn lại (và vật xám) là vật nhiễu. 120 bố cục x 3 màu = 360 ván.

Vùng đặt vật (Lab): bán kính 20-37 cm quanh trục vai (0; -0,15), |góc| <= 90 độ so với hướng +y; cách hộp xám >= 5 cm; các vật cách nhau >= MIN_SEPARATION.
Bố cục sinh theo CHỈ SỐ (cùng chỉ số luôn ra cùng bố cục). Nhãn seed của ván = SEED_BASE + chỉ số, không trùng bộ chấm (0-199, <=1022, 2000-2499),
validation 2500-2999, train cũ 3000+, ACT 20000+/21000+.

    python -m sim_engine.learning.smolvla_scene --count 120      # in tóm tắt: số bố cục có vật xám, góc / bán kính nhỏ nhất, lớn nhất
"""

import argparse
import math
import random

from .. import config

PAN = config.PICK_PAN_XY
R_MIN, R_MAX, ANGLE_MAX = 0.20, 0.37, 90.0
TRAY_XY, TRAY_SIZE = (-0.21, -0.15), (0.12, 0.10)     # tâm THẾ GIỚI (= Lab X -21, Y 0: Lab tính từ trục khớp 1 (0; -0,15)); dài (x) x rộng (y); tường ~3 mm
TRAY_CLEAR = 0.05                                      # tâm vật cách mép hộp xám tối thiểu (m)
SIZE = 0.04                                            # hộp vuông cạnh 4 cm, bóng đường kính 4 cm
MIN_SEPARATION = 0.12                                  # hai vật cách nhau tối thiểu (m): không đè nhau, camera thấy rõ cả hai
GREY_FRACTION = 0.30
SEED_BASE = 30000
COLORS = {"red": "#e5484d", "green": "#2ea043", "orange": "#f5871f"}   # tên trong câu lệnh -> màu hiển thị (khác xám của hộp, vàng của tay)
GREY = "#7d8590"
TARGETS = tuple(COLORS)
COMMANDS = {c: f"Pick up the {c} box and place it in the gray tray" for c in COLORS}


def _valid(x, y):
    r, a = math.hypot(x - PAN[0], y - PAN[1]), math.degrees(math.atan2(x - PAN[0], y - PAN[1]))
    near_tray = abs(x - TRAY_XY[0]) < TRAY_SIZE[0] / 2 + TRAY_CLEAR and abs(y - TRAY_XY[1]) < TRAY_SIZE[1] / 2 + TRAY_CLEAR
    return R_MIN <= r <= R_MAX and abs(a) <= ANGLE_MAX and not near_tray


def _sample_point(rng):
    for _ in range(1000):
        r = math.sqrt(rng.uniform(R_MIN ** 2, R_MAX ** 2))        # đều theo diện tích
        a = math.radians(rng.uniform(-ANGLE_MAX, ANGLE_MAX))
        x, y = PAN[0] + r * math.sin(a), PAN[1] + r * math.cos(a)
        if _valid(x, y):
            return (round(x, 4), round(y, 4))
    raise RuntimeError("không lấy được điểm hợp lệ")


def layout_for_index(index):
    """Bố cục thứ `index`: {"seed", "tray", "objects": [{"id", "type", "x", "y", "color", "target"}...]}.
    ID = tên màu (red / green / orange) cho ba hộp màu; "grey" cho vật xám (hộp hoặc bóng, nếu có)."""
    rng = random.Random(SEED_BASE + int(index))
    has_grey = rng.random() < GREY_FRACTION
    count = 3 + int(has_grey)
    spots = []
    for _ in range(2000):
        p = _sample_point(rng)
        if all(math.dist(p, q) >= MIN_SEPARATION for q in spots):
            spots.append(p)
            if len(spots) == count:
                break
    if len(spots) < count:
        raise ValueError(f"chỉ số {index}: không đủ chỗ cho {count} vật")
    colors = list(COLORS)
    rng.shuffle(colors)
    objects = [{"id": c, "type": "box", "x": spots[i][0], "y": spots[i][1], "yaw": 0.0, "size": SIZE, "color": COLORS[c]}
               for i, c in enumerate(colors)]
    if has_grey:
        objects.append({"id": "grey", "type": rng.choice(("box", "sphere")), "x": spots[3][0], "y": spots[3][1],
                        "yaw": 0.0, "size": SIZE, "color": GREY})
    return {"seed": SEED_BASE + int(index), "tray": list(TRAY_XY), "objects": objects}


def make_env(layout, target, images=True):
    """Env cảnh SmolVLA (hộp xám làm đích); `target` là màu đích (id vật). Trả (env, options cho reset)."""
    from ..env import SO101PickPlaceEnv
    from ..renderer import OffscreenRenderer
    from . import sim_setup
    env = SO101PickPlaceEnv(render_images=False, end_on_success=False, lab_objects=[dict(o) for o in layout["objects"]],
                            lab_bowl={"shape": "box"}, target_id=target)
    env.grasp_override = None
    env._lr_renderer = OffscreenRenderer(env.model, sim_setup.IMAGE_W, sim_setup.IMAGE_H) if images else None
    env._renderer = env._lr_renderer
    return env, {"bowl_xy": [float(v) for v in layout["tray"]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--count", type=int, default=120)
    args = parser.parse_args()
    items = [layout_for_index(i) for i in range(args.count)]
    grey = sum(any(o["id"] == "grey" for o in it["objects"]) for it in items)
    polar = [(math.hypot(o["x"] - PAN[0], o["y"] - PAN[1]), math.degrees(math.atan2(o["x"] - PAN[0], o["y"] - PAN[1])))
             for it in items for o in it["objects"]]
    print(f"{len(items)} bố cục, {grey} có vật xám ({grey / len(items):.0%}); r {min(p[0] for p in polar):.3f}-{max(p[0] for p in polar):.3f} m, "
          f"góc {min(p[1] for p in polar):.0f}..{max(p[1] for p in polar):.0f} độ")


if __name__ == "__main__":
    main()

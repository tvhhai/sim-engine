"""Validated Lab scene definitions shared by the editor, MuJoCo and replay."""

import copy
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import mujoco

from .. import config


def in_workspace(xy):
    dx, dy = xy[0] - config.PICK_PAN_XY[0], xy[1] - config.PICK_PAN_XY[1]
    radius = math.hypot(dx, dy)
    angle = math.degrees(math.atan2(dx, dy))
    region = config.PICK_GREEN
    return (region["r_min"] - 1e-8 <= radius <= region["r_max"] + 1e-8
            and region["angle_min_deg"] - 1e-8 <= angle <= region["angle_max_deg"] + 1e-8)


# Cạnh hộp / đường kính bóng (m). 5 cm là cỡ thử nghiệm: hộp 5 cm đạt 24/45 trong phép quét trước.
DEFAULT_SIZE, MIN_SIZE, MAX_SIZE = 0.03, 0.02, 0.05
BOWL_FIT_MARGIN = 0.02                                        # đường kính lòng bát >= cỡ vật + 2 cm
BOWL_WALL = 0.003                                             # nửa độ dày tường bát (m)
DEFAULT_BOWL = {"color": "#3366d9", "radius": 0.045, "height": 0.04}   # radius = bán kính tới TÂM tường; lòng bát = radius - BOWL_WALL
# Hộp chữ nhật (shape="box"): thay bát tròn cho thí nghiệm SmolVLA (09/12/2026). length chạy theo trục X thế giới, width theo Y;
# kích thước ngoài (dài x rộng x cao). Tường mỏng 3 mm (nửa độ dày BOX_WALL_HALF = 1,5 mm), màu xám để không trùng màu vật.
BOX_WALL_HALF = 0.0015
DEFAULT_TRAY = {"shape": "box", "color": "#8b9099", "length": 0.12, "width": 0.10, "height": 0.06}


def bowl_shape(bowl):
    return (bowl or {}).get("shape", "round")


def bowl_inner_half(bowl):
    """Nửa kích thước LÒNG bát theo (x, y) (m): bát tròn là (r, r), hộp chữ nhật là nửa dài / nửa rộng trừ tường."""
    if bowl_shape(bowl) == "box":
        return bowl["length"] / 2 - 2 * BOX_WALL_HALF, bowl["width"] / 2 - 2 * BOX_WALL_HALF
    r = bowl["radius"] - BOWL_WALL
    return r, r


def normalize_bowl(bowl=None):
    """Cấu hình bát của Lab: màu, bán kính (3-9 cm) và chiều cao tường (2-8 cm). None = bát mặc định."""
    if bowl is not None and not isinstance(bowl, dict):
        raise ValueError("Cấu hình bát không hợp lệ")
    if bowl_shape(bowl) == "box":
        cfg = dict(DEFAULT_TRAY)
        cfg.update({k: bowl[k] for k in cfg if k in bowl})
        cfg["shape"] = "box"
        for key in ("length", "width", "height"):
            cfg[key] = float(cfg[key])
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(cfg["color"])):
            raise ValueError("Màu hộp không hợp lệ")
        if not (0.08 <= cfg["length"] <= 0.20 and 0.06 <= cfg["width"] <= 0.16 and 0.02 <= cfg["height"] <= 0.08):
            raise ValueError("Hộp: dài 8-20 cm, rộng 6-16 cm, cao 2-8 cm")
        return cfg
    if bowl_shape(bowl) != "round":
        raise ValueError("Hình dạng bát phải là round hoặc box")
    cfg = dict(DEFAULT_BOWL)
    if bowl:
        cfg.update({k: bowl[k] for k in cfg if k in bowl})
    cfg["radius"], cfg["height"] = float(cfg["radius"]), float(cfg["height"])
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(cfg["color"])):
        raise ValueError("Màu bát không hợp lệ")
    if not (0.03 <= cfg["radius"] <= 0.09 and 0.02 <= cfg["height"] <= 0.08):
        raise ValueError("Bát: bán kính 3-9 cm, chiều cao 2-8 cm")
    return cfg


def tray_packs(sizes, hx, hy):
    """Các vật (cạnh hộp / đường kính bóng, m) xếp được một lớp trong lòng hộp 2hx x 2hy không? Xếp theo hàng (shelf), vật lớn trước,
    thử cả hai chiều. Cùng thuật toán với trayPacks trong web/joint-lab/src/studio/scene.ts."""
    sizes = sorted(sizes, reverse=True)
    for width, depth in ((2 * hx, 2 * hy), (2 * hy, 2 * hx)):
        x = y = shelf = 0.0
        ok = True
        for s in sizes:
            if x + s > width + 1e-9:                       # hết hàng: sang hàng mới
                y, x, shelf = y + shelf, 0.0, 0.0
            if y + s > depth + 1e-9:
                ok = False
                break
            x, shelf = x + s, max(shelf, s)
        if ok:
            return True
    return False


def check_bowl_fits(objects, bowl):
    """Kiểm tra khoảng hở khi thả vật lớn nhất."""
    biggest = max((o["size"] for o in objects), default=DEFAULT_SIZE)
    if bowl_shape(bowl) == "box":
        hx, hy = bowl_inner_half(bowl)
        if 2 * min(hx, hy) < biggest + BOWL_FIT_MARGIN - 1e-9:
            raise ValueError(f"Hộp quá hẹp cho vật {biggest * 100:.1f} cm: lòng hộp cần rộng >= {(biggest + BOWL_FIT_MARGIN) * 100:.1f} cm")
        return
    inner = 2 * (bowl["radius"] - BOWL_WALL)
    if inner < biggest + BOWL_FIT_MARGIN - 1e-9:
        raise ValueError(f"Bát quá nhỏ cho vật {biggest * 100:.1f} cm: cần bán kính >= {((biggest + BOWL_FIT_MARGIN) / 2 + BOWL_WALL) * 100:.1f} cm")


def check_bowl_capacity(objects, bowl):
    """Ước lượng các vật có thể xếp một lớp ở đáy bát."""
    check_bowl_fits(objects, bowl)
    if len(objects) < 2:
        return
    if bowl_shape(bowl) == "box":
        hx, hy = bowl_inner_half(bowl)
        if not tray_packs([o["size"] for o in objects], hx, hy):
            raise ValueError(f"Hộp chưa đủ chỗ cho {len(objects)} vật (lòng hộp {2 * hx * 100:.1f} x {2 * hy * 100:.1f} cm). "
                             "Hãy tăng dài/rộng hộp hoặc giảm cỡ/số vật.")
        return
    inner = 2 * (bowl["radius"] - BOWL_WALL)
    # Thử lưới ô vuông: hộp vừa khít theo cạnh, bóng vừa theo đường kính.
    # Nếu đường chéo cả lưới lọt lòng bát thì mọi vật xếp được trên một lớp.
    size = max(o["size"] for o in objects)
    for cols in range(1, len(objects) + 1):
        rows = math.ceil(len(objects) / cols)
        if size * math.hypot(cols, rows) <= inner + 1e-9:
            return
    # Đĩa bao vật theo mặt XY. Xếp vật lớn trước, sát mép trước để chừa giữa bát.
    radii = sorted((o["size"] * (math.sqrt(2) if o.get("type") == "box" else 1) / 2 for o in objects), reverse=True)
    placed = []
    for radius in radii:
        edge = inner / 2 - radius
        candidates = ((r * math.cos(a * math.tau / 24), r * math.sin(a * math.tau / 24))
                      for r in (edge, edge * .75, edge * .5, edge * .25, 0) for a in range(24))
        point = next(((x, y) for x, y in candidates
                      if all(math.hypot(x - px, y - py) + 1e-9 >= radius + pr for px, py, pr in placed)), None)
        if point is None:
            raise ValueError("Bát chưa đủ chỗ cho các vật theo kích thước hiện tại. Hãy tăng bán kính bát hoặc giảm cỡ/số vật.")
        placed.append((*point, radius))


def normalize_objects(objects, target_id=None):
    if not isinstance(objects, list) or not 1 <= len(objects) <= 5:
        raise ValueError("Cảnh phải có từ 1 đến 5 vật thể")
    result, ids = [], set()
    for i, obj in enumerate(objects):
        if not isinstance(obj, dict):
            raise ValueError("Vật thể không hợp lệ")
        ident = str(obj.get("id", f"object-{i + 1}"))
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", ident) or ident in ids:
            raise ValueError("ID vật thể phải duy nhất")
        ids.add(ident)
        kind, color = obj.get("type", "box"), obj.get("color", "#e85d55")
        if kind not in ("box", "sphere") or not re.fullmatch(r"#[0-9a-fA-F]{6}", str(color)):
            raise ValueError("Loại hoặc màu vật thể không hợp lệ")
        values = {key: float(obj.get(key, 0)) for key in ("x", "y", "yaw")}
        values["size"] = float(obj.get("size", DEFAULT_SIZE))          # hộp: cạnh; bóng: đường kính (m)
        if not math.isfinite(values["size"]):
            raise ValueError("Kích thước vật không hợp lệ")
        values["size"] = min(MAX_SIZE, max(MIN_SIZE, values["size"]))   # tự đưa cảnh cũ về giới hạn cỡ hiện tại
        if not all(math.isfinite(v) for v in values.values()):
            raise ValueError("Tọa độ và góc phải hữu hạn")
        if abs(values["x"]) > config.TABLE_HALF[0] or abs(values["y"]) > config.TABLE_HALF[1]:
            raise ValueError("Vật thể phải nằm trong mặt bàn")
        result.append(dict(id=ident, type=kind, color=color, **values))
    target_id = target_id or result[0]["id"]
    if target_id not in ids:
        raise ValueError("Vật cần gắp không tồn tại")
    for i, obj in enumerate(result):
        obj["body"] = "box" if obj["id"] == target_id else f"lab_object_{i}"
    return result


def scene_model(objects, bowl=None):
    """Keep the calibrated robot and contact parameters; add real free bodies and an optionally resized / recoloured bowl."""
    bowl = normalize_bowl(bowl)
    source = Path(config.SCENE_XML)
    root = ET.parse(source).getroot()
    compiler = root.find("compiler")
    compiler.set("meshdir", str((source.parent / compiler.get("meshdir", ".")).resolve()))
    world = root.find("worldbody")
    original = world.find("body[@name='box']")
    world.remove(original)
    for obj in objects:
        body = copy.deepcopy(original)
        body.set("name", obj["body"])
        half_size = obj["size"] / 2
        body.set("pos", f"{obj['x']} {obj['y']} {0.42 + half_size}")
        angle = math.radians(obj["yaw"]) / 2
        body.set("quat", f"{math.cos(angle)} 0 0 {math.sin(angle)}")
        body.find("freejoint").set("name", "box_joint" if obj["body"] == "box" else obj["body"] + "_joint")
        geom = body.find("geom")
        geom.set("name", "box_geom" if obj["body"] == "box" else obj["body"] + "_geom")
        geom.set("type", obj["type"])
        geom.set("size", f"{half_size}" if obj["type"] == "sphere" else f"{half_size} {half_size} {half_size}")
        geom.attrib.pop("material", None)
        rgb = [int(obj["color"][k:k + 2], 16) / 255 for k in (1, 3, 5)]
        geom.set("rgba", " ".join(map(str, [*rgb, 1])))
        world.append(body)
    _resize_bowl(root, bowl)
    return mujoco.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))


def _resize_bowl(root, bowl, segments=24):
    """Dựng lại bát: đáy trụ bán kính radius và 24 tấm tường hẹp xếp vòng tròn cao `height`, đổi màu vật liệu bowl_mat."""
    body = root.find("worldbody").find("body[@name='bowl']")
    for geom in [g for g in body.findall("geom") if g.get("name", "").startswith("bowl_wall_")]:
        body.remove(geom)
    base = body.find("geom[@name='bowl_base']")
    if bowl_shape(bowl) == "box":
        _resize_tray(root, body, base, bowl)
        return
    r, h = bowl["radius"], bowl["height"]
    base.set("size", f"{r} 0.003")
    half_len = 1.34 * math.pi * r / segments                    # chồng nhẹ lên nhau như bát gốc để không hở khe
    for k in range(segments):
        a = 2 * math.pi * k / segments
        ET.SubElement(body, "geom", {
            "name": f"bowl_wall_{k:02d}", "type": "box", "size": f"{BOWL_WALL} {half_len:.5f} {h / 2:.5f}",
            "pos": f"{r * math.cos(a):.5f} {r * math.sin(a):.5f} {h / 2:.5f}", "euler": f"0 0 {a:.5f}",
            "material": "bowl_mat", "contype": "1", "conaffinity": "1"})
    rgb = [int(bowl["color"][i:i + 2], 16) / 255 for i in (1, 3, 5)]
    root.find("asset").find("material[@name='bowl_mat']").set("rgba", " ".join(f"{v:.4f}" for v in [*rgb, 1]))


def _resize_tray(root, body, base, bowl):
    """Dựng hộp chữ nhật: đáy phẳng và 4 tấm tường mỏng (dày 2 * BOX_WALL_HALF), đổi màu vật liệu bowl_mat."""
    length, width, h, t = bowl["length"], bowl["width"], bowl["height"], BOX_WALL_HALF
    base.set("type", "box")
    base.set("size", f"{length / 2} {width / 2} 0.003")
    walls = [("x+", (length / 2 - t, 0), (t, width / 2)), ("x-", (-(length / 2 - t), 0), (t, width / 2)),
             ("y+", (0, width / 2 - t), (length / 2, t)), ("y-", (0, -(width / 2 - t)), (length / 2, t))]
    for k, (_, (px, py), (sx, sy)) in enumerate(walls):
        ET.SubElement(body, "geom", {
            "name": f"bowl_wall_{k:02d}", "type": "box", "size": f"{sx:.5f} {sy:.5f} {h / 2:.5f}",
            "pos": f"{px:.5f} {py:.5f} {h / 2:.5f}", "material": "bowl_mat", "contype": "1", "conaffinity": "1"})
    rgb = [int(bowl["color"][i:i + 2], 16) / 255 for i in (1, 3, 5)]
    root.find("asset").find("material[@name='bowl_mat']").set("rgba", " ".join(f"{v:.4f}" for v in [*rgb, 1]))


def drop_slots(bowl, sizes):
    """Chia lòng bát / hộp thành các ô thả cho các vật cỡ `sizes` (m). Trả danh sách (dx, dy, cỡ ô) so với tâm bát, mỗi vật một ô, để
    vật sau không thả đè lên vật trước. Một vật: ô (0, 0), tức thả vào tâm như cũ.

    Hộp chữ nhật: xếp theo hàng như tray_packs (vật lớn trước, thử cả hai chiều), chia đều khoảng hở. Bát tròn: lưới nếu vừa,
    không thì đặt đĩa bao từng vật dọc mép trước (cùng cách ước lượng của check_bowl_capacity)."""
    sizes = sorted(sizes, reverse=True)
    if len(sizes) <= 1:
        return [(0.0, 0.0, s) for s in sizes]
    hx, hy = bowl_inner_half(bowl)
    if bowl_shape(bowl) == "box":
        for swap in (False, True):
            width, depth = (2 * hy, 2 * hx) if swap else (2 * hx, 2 * hy)
            shelves, x, shelf = [[]], 0.0, 0.0
            for s in sizes:
                if x + s > width + 1e-9 and shelves[-1]:
                    shelves.append([])
                    x = 0.0
                shelves[-1].append(s)
                x += s
            heights = [max(row) for row in shelves]
            if sum(heights) > depth + 1e-9 or any(sum(row) > width + 1e-9 for row in shelves):
                continue
            gap_y = (depth - sum(heights)) / (len(shelves) + 1)
            slots, y = [], -depth / 2
            for row, height in zip(shelves, heights):
                y += gap_y
                gap_x = (width - sum(row)) / (len(row) + 1)
                x = -width / 2
                for s in row:
                    x += gap_x
                    cx, cy = x + s / 2, y + height / 2
                    slots.append((cy, cx, s) if swap else (cx, cy, s))
                    x += s
                y += height
            return slots
        return [(0.0, 0.0, s) for s in sizes]
    inner = hx
    slots = []
    for s in sizes:
        radius = s * math.sqrt(2) / 2
        edge = inner - radius
        candidates = ((r * math.cos(a * math.tau / 24), r * math.sin(a * math.tau / 24))
                      for r in (edge, edge * .75, edge * .5, edge * .25, 0) for a in range(24))
        point = next(((x, y) for x, y in candidates
                      if all(math.hypot(x - px, y - py) + 1e-9 >= radius + pr for px, py, pr, _ in slots)), (0.0, 0.0))
        slots.append((*point, radius, s))
    return [(x, y, s) for x, y, _, s in slots]

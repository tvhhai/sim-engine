"""Đổi đơn vị tay SO-101 thật (LeRobot) <-> mô phỏng. Chỗ DUY NHẤT làm việc này; hằng số ở config.REAL_*.

Tay thật (LeRobot 0.7.0, use_degrees=True): dict {"shoulder_pan": độ, ..., "wrist_roll": độ, "gripper": 0-100}.
Sim: 5 góc khớp tay (radian) + góc hàm kẹp (radian, GRIPPER_CLOSED_RAD .. GRIPPER_OPEN_RAD).
Chiều / độ lệch từng khớp CHƯA ĐO trên tay thật (xem comment ở config.py).
"""

import json
import math
import time
from pathlib import Path

from . import config, paths

ARM_JOINTS = tuple(config.JOINT_NAMES[:5])   # shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll
GRIPPER = config.JOINT_NAMES[5]


def real_to_sim(real: dict, mapping: dict | None = None) -> tuple[list[float], float]:
    """{tên: độ / 0-100} của tay thật -> (5 góc khớp sim, radian; góc kẹp sim, radian).

    `mapping` (dạng get_mapping) tuỳ chọn: tính theo một bảng khác (xem lịch sử) thay vì bảng đang dùng."""
    mp = mapping or get_mapping()
    arm = [s * math.radians(float(real[name])) + math.radians(off)
           for name, s, off in zip(ARM_JOINTS, mp["sign"], mp["offset_deg"])]
    frac = (float(real[GRIPPER]) - mp["gripper_closed"]) / (mp["gripper_open"] - mp["gripper_closed"])
    # Không kẹp ở "mở hết cỡ của lệnh" (GRIPPER_OPEN_RAD): tay thật mở rộng hơn thì sim cũng mở theo, tới giới hạn cơ khí của hàm kẹp sim
    lo, hi = config.JOINT_LIMITS_RAD["gripper"]
    grip = min(hi, max(lo, config.GRIPPER_CLOSED_RAD + frac * (config.GRIPPER_OPEN_RAD - config.GRIPPER_CLOSED_RAD)))
    return arm, grip


def sim_to_real(arm_rad, grip_rad: float) -> dict:
    """Ngược của real_to_sim: 5 góc sim (radian) + góc kẹp sim (radian) -> {tên: độ / 0-100} cho tay thật."""
    out = {name: math.degrees((float(q) - math.radians(off)) / s)
           for name, q, s, off in zip(ARM_JOINTS, arm_rad, config.REAL_JOINT_SIGN, config.REAL_JOINT_OFFSET_DEG)}
    frac = (float(grip_rad) - config.GRIPPER_CLOSED_RAD) / (config.GRIPPER_OPEN_RAD - config.GRIPPER_CLOSED_RAD)
    out[GRIPPER] = min(100.0, max(0.0, config.REAL_GRIPPER_CLOSED + frac * (config.REAL_GRIPPER_OPEN - config.REAL_GRIPPER_CLOSED)))
    return out


# --- Bảng đối chiếu sim <-> thật do người dùng đo, lưu ở real_arm/<id>/mapping.json (có commit, dùng chung mọi máy; ghi đè config.REAL_* khi Studio chạy) ---
MAP_FILE = paths.REAL_ARM / config.REAL_ARM_ID / "mapping.json"
LEGACY_MAP_FILE = paths.STUDIO_DATA / "real_map.json"      # chỗ cũ (không commit): còn thì đọc một lần khi chưa có file mới


def get_mapping() -> dict:
    return {"sign": list(config.REAL_JOINT_SIGN), "offset_deg": list(config.REAL_JOINT_OFFSET_DEG),
            "gripper_closed": config.REAL_GRIPPER_CLOSED, "gripper_open": config.REAL_GRIPPER_OPEN}


def set_mapping(body: dict, save: bool = True) -> dict:
    """Đặt bảng đối chiếu (chỉ các khoá có trong body). Dấu chỉ nhận +1 / -1; độ lệch trong ±180°; kẹp trong -100..200."""
    cur = get_mapping()
    if "sign" in body:
        sign = body["sign"]
        if not (isinstance(sign, list) and len(sign) == 5 and all(v in (1, -1) for v in sign)):
            raise ValueError("sign phải là 5 số +1 / -1")
        cur["sign"] = [int(v) for v in sign]
    if "offset_deg" in body:
        off = body["offset_deg"]
        if not (isinstance(off, list) and len(off) == 5 and all(isinstance(v, (int, float)) and abs(v) <= 180 for v in off)):
            raise ValueError("offset_deg phải là 5 số trong ±180")
        cur["offset_deg"] = [round(float(v), 2) for v in off]
    for key in ("gripper_closed", "gripper_open"):
        if key in body:
            v = body[key]
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not -100 <= v <= 200:
                raise ValueError(f"{key} phải là số trong -100..200")
            cur[key] = round(float(v), 2)
    if abs(cur["gripper_open"] - cur["gripper_closed"]) < 5:
        raise ValueError("gripper_open và gripper_closed phải cách nhau ít nhất 5")
    config.REAL_JOINT_SIGN = tuple(cur["sign"])
    config.REAL_JOINT_OFFSET_DEG = tuple(cur["offset_deg"])
    config.REAL_GRIPPER_CLOSED, config.REAL_GRIPPER_OPEN = cur["gripper_closed"], cur["gripper_open"]
    if save:
        MAP_FILE.parent.mkdir(parents=True, exist_ok=True)
        MAP_FILE.write_text(json.dumps(cur, indent=2), encoding="utf-8")
        record_history(cur)
    return cur


def history_file() -> Path:
    return MAP_FILE.with_name("mapping_history.jsonl")


HISTORY_KEEP = 3   # chỉ giữ 3 bản mới nhất để bảng so sánh gọn


def record_history(mapping: dict) -> None:
    """Ghi bảng đã lưu vào mapping_history.jsonl để xem độ lệch có giảm dần không. Bản trùng nội dung được đưa lên cuối, chỉ giữ HISTORY_KEEP bản mới nhất."""
    rows = [r for r in read_history() if r.get("mapping") != mapping]
    rows.append({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "mapping": mapping})
    rows = rows[-HISTORY_KEEP:]
    history_file().write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def read_history() -> list[dict]:
    rows = []
    try:
        for line in history_file().read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    return rows


def load_mapping() -> None:
    """Nạp bảng đã lưu (nếu có và hợp lệ) khi Studio khởi động."""
    for path in (MAP_FILE, LEGACY_MAP_FILE):
        try:
            set_mapping(json.loads(path.read_text(encoding="utf-8")), save=False)
            return
        except (OSError, ValueError, TypeError):
            continue

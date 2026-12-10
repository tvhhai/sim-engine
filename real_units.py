"""Đổi đơn vị tay SO-101 thật (LeRobot) <-> mô phỏng. Chỗ DUY NHẤT làm việc này; hằng số ở config.REAL_*.

Tay thật (LeRobot 0.7.0, use_degrees=True): dict {"shoulder_pan": độ, ..., "wrist_roll": độ, "gripper": 0-100}.
Sim: 5 góc khớp tay (radian) + góc hàm kẹp (radian, GRIPPER_CLOSED_RAD .. GRIPPER_OPEN_RAD).
Chiều / độ lệch từng khớp CHƯA ĐO trên tay thật (xem comment ở config.py).
"""

import math

from . import config

ARM_JOINTS = tuple(config.JOINT_NAMES[:5])   # shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll
GRIPPER = config.JOINT_NAMES[5]


def real_to_sim(real: dict) -> tuple[list[float], float]:
    """{tên: độ / 0-100} của tay thật -> (5 góc khớp sim, radian; góc kẹp sim, radian)."""
    arm = [s * math.radians(float(real[name])) + math.radians(off)
           for name, s, off in zip(ARM_JOINTS, config.REAL_JOINT_SIGN, config.REAL_JOINT_OFFSET_DEG)]
    frac = (float(real[GRIPPER]) - config.REAL_GRIPPER_CLOSED) / (config.REAL_GRIPPER_OPEN - config.REAL_GRIPPER_CLOSED)
    frac = min(1.0, max(0.0, frac))
    grip = config.GRIPPER_CLOSED_RAD + frac * (config.GRIPPER_OPEN_RAD - config.GRIPPER_CLOSED_RAD)
    return arm, grip


def sim_to_real(arm_rad, grip_rad: float) -> dict:
    """Ngược của real_to_sim: 5 góc sim (radian) + góc kẹp sim (radian) -> {tên: độ / 0-100} cho tay thật."""
    out = {name: math.degrees((float(q) - math.radians(off)) / s)
           for name, q, s, off in zip(ARM_JOINTS, arm_rad, config.REAL_JOINT_SIGN, config.REAL_JOINT_OFFSET_DEG)}
    frac = (float(grip_rad) - config.GRIPPER_CLOSED_RAD) / (config.GRIPPER_OPEN_RAD - config.GRIPPER_CLOSED_RAD)
    frac = min(1.0, max(0.0, frac))
    out[GRIPPER] = config.REAL_GRIPPER_CLOSED + frac * (config.REAL_GRIPPER_OPEN - config.REAL_GRIPPER_CLOSED)
    return out

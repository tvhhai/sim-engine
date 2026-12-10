"""Đổi đơn vị tay thật <-> sim (real_units) với hằng số giả, không phụ thuộc giá trị chưa đo trong config."""

import math

import pytest

from sim_engine import config, real_units


@pytest.fixture
def measured(monkeypatch):
    monkeypatch.setattr(config, "REAL_JOINT_SIGN", (1, -1, 1, -1, 1))
    monkeypatch.setattr(config, "REAL_JOINT_OFFSET_DEG", (0.0, 90.0, -90.0, 10.0, 0.0))
    monkeypatch.setattr(config, "REAL_GRIPPER_CLOSED", 100.0)   # kẹp đảo chiều: 100 = khép
    monkeypatch.setattr(config, "REAL_GRIPPER_OPEN", 0.0)


def test_real_to_sim_applies_sign_offset_and_gripper(measured):
    real = {"shoulder_pan": 30.0, "shoulder_lift": 10.0, "elbow_flex": 0.0, "wrist_flex": -20.0, "wrist_roll": 5.0, "gripper": 100.0}
    arm, grip = real_units.real_to_sim(real)
    assert arm == pytest.approx([math.radians(30), math.radians(80), math.radians(-90), math.radians(30), math.radians(5)])
    assert grip == pytest.approx(config.GRIPPER_CLOSED_RAD)


def test_round_trip(measured):
    real = {"shoulder_pan": -45.0, "shoulder_lift": 12.5, "elbow_flex": 33.0, "wrist_flex": 70.0, "wrist_roll": -100.0, "gripper": 25.0}
    back = real_units.sim_to_real(*real_units.real_to_sim(real))
    assert back == pytest.approx(real)


def test_gripper_is_clamped():
    _, grip = real_units.real_to_sim({**{n: 0.0 for n in real_units.ARM_JOINTS}, "gripper": 150.0})
    assert grip == pytest.approx(config.GRIPPER_OPEN_RAD)
    assert real_units.sim_to_real([0] * 5, -5.0)["gripper"] == pytest.approx(config.REAL_GRIPPER_CLOSED)

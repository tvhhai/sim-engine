"""Hai góc rear: tên camera MJCF, bố cục thư mục, và hai camera thật sự nằm trong MJCF với tư thế đã khai báo."""
import mujoco
import numpy as np
import pytest

from sim_engine import config
from sim_engine.learning import camera_variants as cv


def test_default_is_a(monkeypatch):
    monkeypatch.delenv("SIM_REAR_CAM", raising=False)
    assert cv.rear_camera_name() == "rearcam"
    monkeypatch.setenv("SIM_REAR_CAM", "B")
    assert cv.rear_camera_name() == "rearcam_b"
    monkeypatch.setenv("SIM_REAR_CAM", "z")
    with pytest.raises(ValueError):
        cv.rear_variant()


def test_dirs_separate():
    a, b = cv.variant_dirs("/r", "a"), cv.variant_dirs("/r", "b")
    assert str(a["datasets"]).replace("\\", "/") == "/r/datasets"
    assert str(b["datasets"]).replace("\\", "/") == "/r/cam_b/datasets"
    assert all(a[k] != b[k] for k in a)


@pytest.mark.parametrize("variant", ["a", "b"])
def test_mjcf_camera_matches_variant(variant):
    spec = cv.VARIANTS[variant]
    model = mujoco.MjModel.from_xml_path(config.SCENE_XML)
    cam = model.camera(spec["mjcf"])
    assert np.allclose(cam.pos, spec["pos"], atol=1e-6)
    assert abs(float(cam.fovy[0]) - spec["fovy"]) < 1e-6

"""Chạy model trên tay thật (studio/rollout.py): kiểm yêu cầu, dựng lệnh, chạy / dừng bản giả."""
import json
import time

import pytest

from sim_engine import config, paths
from sim_engine.studio import api, rollout


@pytest.fixture
def checkpoints(tmp_path, monkeypatch):
    for name, kind in (("act_a", "act"), ("vla_b", "smolvla")):
        folder = tmp_path / name / "pretrained_model"
        folder.mkdir(parents=True)
        (folder / "config.json").write_text(json.dumps({"type": kind}), encoding="utf-8")
        (folder / "model.safetensors").write_bytes(b"x")
    monkeypatch.setattr(config, "REAL_CHECKPOINT_DIR", str(tmp_path))
    monkeypatch.setattr(paths, "STUDIO_DATA", tmp_path / "data")
    yield tmp_path
    rollout.kill()


REQUEST = {"checkpoint": "act_a", "confirm": True, "duration": 30, "port": "COM6", "cameras": {"wrist": "2", "front": "1"}}


def wait(condition, seconds=15.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.1)
    return False


def test_only_act_checkpoints_are_listed(checkpoints):
    assert list(rollout.checkpoints()) == ["act_a"]


def test_command_matches_recording_cameras(checkpoints):
    req = rollout.parse_request(REQUEST, fake=False)
    cmd = rollout.command(req["model"], req["port"], "my_follower", req["cameras"], req["duration"])
    assert "--robot.port=COM6" in cmd and "--duration=30" in cmd
    cameras = next(c for c in cmd if c.startswith("--robot.cameras="))
    assert "wrist: {type: opencv_crop, index_or_path: 2," in cameras and "front: {type: opencv, index_or_path: 1," in cameras


@pytest.mark.parametrize("change", [
    {"confirm": False}, {"checkpoint": "../act_a"}, {"checkpoint": "vla_b"}, {"duration": 0}, {"duration": 9999},
    {"port": "COM6 --x"}, {"cameras": {"wrist": "1", "front": "1"}}, {"cameras": {"wrist": "2"}},
])
def test_bad_request_is_refused(checkpoints, change):
    with pytest.raises(ValueError):
        rollout.parse_request({**REQUEST, **change}, fake=False)


def test_fake_run_stops_gracefully(checkpoints):
    rollout.start(rollout.parse_request(REQUEST, fake=True), "my_follower", fake=True)
    assert rollout.status()["running"]
    with pytest.raises(ValueError):
        rollout.start(rollout.parse_request(REQUEST, fake=True), "my_follower", fake=True)
    assert wait(lambda: any("đang chạy" in s for s in rollout.status()["log"]))
    rollout.stop()
    assert wait(lambda: not rollout.status()["running"])
    status = rollout.status()
    assert status["exit_code"] == 0 and any("Nhận lệnh dừng" in s for s in status["log"])


def test_fake_run_can_be_killed(checkpoints):
    rollout.start(rollout.parse_request(REQUEST, fake=True), "my_follower", fake=True)
    rollout.kill()
    status = rollout.status()
    assert not status["running"] and status["killed"]


@pytest.mark.parametrize("state", [{"connected": True, "torque": True, "mode": "real", "joints": None}])
def test_will_not_cut_torque_away_from_rest(checkpoints, monkeypatch, state):
    calls = []
    monkeypatch.setattr(api, "bridge_call", lambda path, body=None, timeout=2.0: calls.append(path) or state)
    with pytest.raises(ValueError):
        api.start_rollout(REQUEST)
    assert calls == ["/state"] and not rollout.running()

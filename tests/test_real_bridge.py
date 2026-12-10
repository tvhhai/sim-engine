"""Cầu nối tay thật (learning/real_bridge.py) ở chế độ giả, qua HTTP thật; và phần chuyển tiếp /studio/real của Studio."""

import json
import threading
import time
import urllib.error
import urllib.request

import numpy as np
import pytest

from sim_engine import config
from sim_engine.learning import real_bridge
from sim_engine.studio import api


@pytest.fixture
def bridge_url(monkeypatch):
    server, bridge = real_bridge.serve(0, fake=True, max_step=5.0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    monkeypatch.setattr(config, "REAL_BRIDGE_URL", url)
    yield url
    server.shutdown()
    bridge.close()
    server.server_close()


def post(url, path, body=None, headers=None):
    req = urllib.request.Request(url + path, data=json.dumps(body or {}).encode(),
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        raw = e.read()
        return e.code, (json.loads(raw) if raw.startswith(b"{") else {})


def get_state(url):
    with urllib.request.urlopen(url + "/state", timeout=3) as r:
        return json.loads(r.read())


def wait_until(url, check, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        state = get_state(url)
        if check(state):
            return state
        time.sleep(0.05)
    raise AssertionError(f"Hết giờ chờ, trạng thái cuối: {state}")


def test_limits_come_from_mjcf_and_calibration():
    lim = real_bridge.mjcf_limits(config.SCENE_XML)
    assert lim["shoulder_pan"] == (-107.0, 107.0)          # MJCF ±110° − 3° chừa an toàn
    assert lim["wrist_roll"][1] == pytest.approx(157.0, abs=0.1)   # MJCF -157..+163° = nửa dải 160°, − 3°
    cal = {n: {"range_min": 1000, "range_max": 3000} for n in real_bridge.JOINTS}
    half = 1000 * 360 / 4095 - 3
    assert real_bridge.calibration_limits(cal)["elbow_flex"] == (-round(half, 1), round(half, 1))
    assert real_bridge.calibration_limits(cal)["gripper"] == (0.0, 100.0)


def test_helpers_clamp_and_rate_limit():
    lim = real_bridge.mjcf_limits(config.SCENE_XML)
    assert real_bridge.clamp_joints({"shoulder_pan": 999, "gripper": -5}, lim) == {"shoulder_pan": 107.0, "gripper": 0.0}
    with pytest.raises(ValueError):
        real_bridge.clamp_joints({"elbow": 1}, lim)
    with pytest.raises(ValueError):
        real_bridge.clamp_joints({"shoulder_pan": float("nan")}, lim)
    assert real_bridge.step_toward({"a": 0.0, "b": 10.0}, {"a": 10.0, "b": 9.0}, 2.0) == {"a": 2.0, "b": 9.0}


def test_commands_need_connection(bridge_url):
    code, body = post(bridge_url, "/target", {"joints": {"shoulder_pan": 10}})
    assert code == 400 and "Chưa kết nối" in body["error"]
    assert get_state(bridge_url)["connected"] is False


def test_target_home_estop_enable(bridge_url):
    code, state = post(bridge_url, "/connect", {"port": "FAKE", "id": "t"})
    assert code == 200 and state["connected"] and state["torque"] and state["home"] == state["joints"]
    home_pan = state["home"]["shoulder_pan"]

    assert state["limits"]["shoulder_pan"] == [-107.0, 107.0]
    code, state = post(bridge_url, "/target", {"joints": {"shoulder_pan": 179}})       # sau lưng: bị kẹp ở giới hạn
    assert state["target"]["shoulder_pan"] == 107.0
    post(bridge_url, "/target", {"joints": {"shoulder_pan": home_pan + 30}})
    wait_until(bridge_url, lambda s: abs(s["joints"]["shoulder_pan"] - (home_pan + 30)) < 0.5)

    code, state = post(bridge_url, "/estop")
    assert code == 200 and state["estopped"] and not state["torque"]
    code, body = post(bridge_url, "/target", {"joints": {"shoulder_pan": home_pan}})
    assert code == 400                                   # đang dừng khẩn: không nhận đích
    frozen = get_state(bridge_url)["joints"]["shoulder_pan"]
    time.sleep(0.2)
    assert get_state(bridge_url)["joints"]["shoulder_pan"] == frozen

    code, state = post(bridge_url, "/enable")
    assert code == 200 and state["torque"] and not state["estopped"]
    assert state["target"]["shoulder_pan"] == pytest.approx(state["joints"]["shoulder_pan"])   # bật lực không giật

    post(bridge_url, "/home")
    wait_until(bridge_url, lambda s: abs(s["joints"]["shoulder_pan"] - home_pan) < 0.5)
    code, state = post(bridge_url, "/disconnect")
    assert code == 200 and not state["connected"] and state["joints"] is None and state["home"] is None


def test_rejects_foreign_origin_and_non_json(bridge_url):
    code, _ = post(bridge_url, "/estop", headers={"Origin": "http://evil.example"})
    assert code == 403
    req = urllib.request.Request(bridge_url + "/estop", data=b"x", headers={"Content-Type": "text/plain"})
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(req, timeout=3)
    assert err.value.code == 415


def test_studio_reports_missing_bridge(monkeypatch):
    monkeypatch.setattr(config, "REAL_BRIDGE_URL", "http://127.0.0.1:9")   # không ai nghe
    result = api.bridge_call("/state", timeout=0.5)
    assert result["bridge"] is False and "real_bridge" in result["error"]


def test_studio_state_adds_sim_pose(bridge_url):
    from sim_engine.studio.server import Lab

    lab = Lab()
    try:
        post(bridge_url, "/connect", {"port": "FAKE", "id": "t"})
        before = lab.d.qpos.copy()
        state = api.handle_real_state(lab)
        assert state["connected"] and len(state["sim"]["ee"]) == 3
        assert "gripper" in state["sim"]["pose"] and "base" in state["sim"]["pose"]
        assert np.array_equal(lab.d.qpos, before)        # tính FK trên bản sao, không đổi cảnh Lab
    finally:
        lab.env.close()


def test_tuning_validation_and_saved_file(tmp_path, monkeypatch):
    ok = real_bridge.clamp_tuning({"gripper": {"P_Coefficient": 20, "Max_Torque_Limit": 400}})
    assert ok == {"gripper": {"P_Coefficient": 20, "Max_Torque_Limit": 400}}
    for bad in ({"gripper": {"Goal_Position": 1}}, {"gripper": {"P_Coefficient": 300}}, {"tay": {"P_Coefficient": 1}},
                {"gripper": {"P_Coefficient": 1.5}}):
        with pytest.raises(ValueError):
            real_bridge.clamp_tuning(bad)
    with pytest.raises(ValueError):
        real_bridge.tuning_path("../x")                    # id thành đường dẫn: chặn
    monkeypatch.setattr(real_bridge, "TUNING_DIR", tmp_path)
    assert real_bridge.load_tuning("my_follower") == {}
    (tmp_path / "my_follower.json").write_text('{"max_step": 1.0, "motors": {"elbow_flex": {"D_Coefficient": 40}}}')
    assert real_bridge.load_tuning("my_follower") == {"max_step": 1.0, "motors": {"elbow_flex": {"D_Coefficient": 40}}}


def test_tuning_needs_torque_off_and_telemetry(bridge_url):
    _, state = post(bridge_url, "/connect", {"port": "FAKE", "id": "t"})
    assert state["tuning"]["gripper"]["Max_Torque_Limit"] == 500          # mặc định LeRobot cho kẹp
    assert set(state["telemetry"]["elbow_flex"]) == {"load", "voltage", "temperature", "status"}
    code, body = post(bridge_url, "/tuning", {"max_step": 1.0})            # tốc độ: đổi được khi đang giữ lực
    assert code == 200 and body["max_step"] == 1.0
    code, body = post(bridge_url, "/tuning", {"motors": {"elbow_flex": {"D_Coefficient": 40}}})
    assert code == 400 and "TẮT LỰC" in body["error"]                      # EEPROM: phải tắt lực trước
    code, body = post(bridge_url, "/tuning", {"max_step": 99})
    assert code == 400
    post(bridge_url, "/estop")
    code, body = post(bridge_url, "/tuning", {"motors": {"elbow_flex": {"D_Coefficient": 40}}})
    assert code == 200 and body["tuning"]["elbow_flex"]["D_Coefficient"] == 40
    code, body = post(bridge_url, "/tuning", {"reset": True})
    assert body["tuning"]["elbow_flex"]["D_Coefficient"] == 32


def test_ports_listed_through_studio(bridge_url, monkeypatch):
    monkeypatch.setattr(real_bridge, "list_ports", lambda: [{"device": "COM5", "description": "USB Single Serial",
                                                             "chip": "QinHeng CH34x", "likely": True}])
    with urllib.request.urlopen(bridge_url + "/ports", timeout=3) as r:
        body = json.loads(r.read())
    assert body == {"ports": [{"device": "COM5", "description": "USB Single Serial", "chip": "QinHeng CH34x",
                               "likely": True}], "mode": "fake"}
    assert api.bridge_call("/ports")["ports"][0]["device"] == "COM5"

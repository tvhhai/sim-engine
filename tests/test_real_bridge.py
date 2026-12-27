"""Cầu nối tay thật (learning/real_bridge.py) ở chế độ giả, qua HTTP thật; và phần chuyển tiếp /studio/real của Studio."""

import json
import math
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
def bridge_url(monkeypatch, tmp_path):
    monkeypatch.setattr(real_bridge, "MEASURE_DIR", tmp_path)      # số đo phát kịch bản ghi vào thư mục tạm, không vào results/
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
    monkeypatch.setattr(real_bridge, "LEGACY_TUNING_DIR", tmp_path / "cu")
    assert real_bridge.load_tuning("my_follower") == {}
    (tmp_path / "my_follower").mkdir()
    (tmp_path / "my_follower" / "tuning.json").write_text('{"max_step": 1.0, "motors": {"elbow_flex": {"D_Coefficient": 40}}}')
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


def _free_port():
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_studio_starts_and_stops_bridge_process(monkeypatch):
    """Nút "Bật cầu nối": Studio mở tiến trình con (--fake), trả lời /state, rồi tắt được."""
    import sys

    monkeypatch.setattr(config, "REAL_BRIDGE_URL", f"http://127.0.0.1:{_free_port()}")
    monkeypatch.setattr(config, "REAL_BRIDGE_PYTHON", sys.executable)   # test dùng Python đang chạy, không cần venv LeRobot
    try:
        first = api.start_bridge(fake=True, wait_s=30)
        assert first["started"] is True and first["managed"] is True and first["mode"] == "fake"
        assert api.bridge_managed() and api.bridge_alive()
        again = api.start_bridge(fake=True)                        # đã chạy thì không mở thêm
        assert again["started"] is False and again["managed"] is True
        with pytest.raises(ValueError, match="chế độ giả lập"):    # không đổi chế độ khi đang chạy
            api.start_bridge(fake=False)
        assert api.stop_bridge()["stopped"] is True
        assert not api.bridge_managed() and not api.bridge_alive()
        assert api.stop_bridge() == {"stopped": False, "running": False}
    finally:
        if api.bridge_managed():
            api.stop_bridge()


def test_start_bridge_needs_lerobot_python_and_refuses_unowned(monkeypatch, bridge_url):
    monkeypatch.setattr(config, "REAL_BRIDGE_PYTHON", "Z:/khong/co/python.exe")
    api._bridge_proc["proc"] = None
    with pytest.raises(ValueError, match="SIM_REAL_PYTHON") as info:
        monkeypatch.setattr(config, "REAL_BRIDGE_URL", f"http://127.0.0.1:{_free_port()}")   # cổng không ai nghe
        api.start_bridge()
    assert "Z:/khong/co/python.exe" in str(info.value)
    monkeypatch.setattr(config, "REAL_BRIDGE_URL", bridge_url)    # cầu nối do test mở ngoài Studio
    with pytest.raises(ValueError, match="cửa sổ khác"):
        api.stop_bridge()


# --- Chạy theo phím và kẹp chạm vật ---
@pytest.fixture
def fake_bridge():
    """Bridge giả, vòng nền đã dừng: test tự gọi từng nhịp nên không phụ thuộc đồng hồ máy."""
    b = real_bridge.Bridge(fake=True)
    b._stop.set()
    b._thread.join(timeout=2)
    b.connect("FAKE", "my_follower")
    yield b
    b.disconnect()


def tick(b, n=1, read=None):
    for _ in range(n):
        b.present = read(b) if read else b.arm.read()
        b._advance_jog(1 / real_bridge.CONTROL_HZ)
        b.command = real_bridge.step_toward(b.command, b.target, b.max_step)
        b._guard_grip()
        b.arm.write(b.command)


def test_jog_runs_evenly_faster_than_max_step_and_stops(fake_bridge, monkeypatch):
    b = fake_bridge
    clock = [100.0]
    monkeypatch.setattr(real_bridge.time, "monotonic", lambda: clock[0])
    x0 = b.command["shoulder_pan"]
    b.jog({"shoulder_pan": 100}, seq=10)
    steps = []
    for _ in range(15):
        before = b.command["shoulder_pan"]
        tick(b)
        steps.append(b.command["shoulder_pan"] - before)
    assert steps[0] < 1.0 and steps[-5:] == pytest.approx([100 / 30] * 5)      # tăng tốc dần rồi đều; 3,33 độ/nhịp > max_step 2
    b.jog({}, seq=12)
    b.jog({"shoulder_pan": 100}, seq=11)                                       # gói cũ tới muộn không được chạy lại
    tick(b, 3)
    end = b.command["shoulder_pan"]
    tick(b, 10)
    assert b.command["shoulder_pan"] == end and end > x0 + 20
    b.jog({"shoulder_pan": -40}, seq=13)
    tick(b, 5)
    clock[0] += real_bridge.JOG_TTL + 0.01                                     # trình duyệt im lặng: tự dừng
    tick(b, 2)
    end = b.command["shoulder_pan"]
    tick(b, 10)
    assert b.command["shoulder_pan"] == end


def test_jog_blocked_arm_limits_and_estop(fake_bridge):
    b = fake_bridge
    stuck = dict(b.present)
    b.jog({"shoulder_pan": 100})
    tick(b, 60, read=lambda _: dict(stuck))                                    # tay bị vướng, không nhúc nhích
    assert b.command["shoulder_pan"] - stuck["shoulder_pan"] <= 5 + 0.2 * 100 + 1e-6
    with pytest.raises(ValueError):
        b.jog({"khop_la": 1})
    b.estop()
    assert b.jog_want == {} and b.command == b.target == b.present
    with pytest.raises(ValueError, match="dừng khẩn"):
        b.jog({"shoulder_pan": 10})


def test_grip_holds_object_without_overload_then_closes_when_released(fake_bridge):
    b = fake_bridge
    b.set_target({"gripper": 58})
    tick(b, 60)
    assert b.present["gripper"] == pytest.approx(58)
    b.set_target({"gripper": 0})
    blocked = lambda br: {**br.arm.read(), "gripper": max(30.0, br.arm.pos["gripper"])}     # vật dày chặn ở 30 %
    tick(b, 60, read=blocked)
    assert b.gripping and b.command["gripper"] == pytest.approx(30 - real_bridge.GRIP_SQUEEZE)
    tick(b, 60)                                                                # vật tuột ra: khép nốt
    assert not b.gripping and b.present["gripper"] == pytest.approx(0, abs=0.01)


# --- Phát kịch bản từ mô phỏng ra tay thật ---
def _connect(url):
    code, _ = post(url, "/connect", {"port": "FAKE", "id": "my_follower"})
    assert code == 200
    return get_state(url)


def _pose(base, **changes):
    return {**base, **changes}


def test_bridge_plays_trajectory_approach_then_run(bridge_url):
    state = _connect(bridge_url)
    start = dict(state["joints"])
    first = _pose(start, shoulder_pan=start["shoulder_pan"] + 10)           # điểm đầu cách tay 10°: phải đi tới rồi mới phát
    last = _pose(start, shoulder_pan=start["shoulder_pan"] + 10, elbow_flex=start["elbow_flex"] - 15)
    code, body = post(bridge_url, "/play", {"points": [first, _pose(first, elbow_flex=start["elbow_flex"] - 7), last], "dt": 0.1, "speed": 1.0, "label": "thử"})
    assert code == 200 and body["play"]["active"] and body["play"]["label"] == "thử" and body["play"]["total"] == 3
    done = wait_until(bridge_url, lambda s: s["play"] is None and s["play_last"] == "done", timeout=6)
    assert done["joints"]["shoulder_pan"] == pytest.approx(start["shoulder_pan"] + 10, abs=0.5)
    assert done["joints"]["elbow_flex"] == pytest.approx(start["elbow_flex"] - 15, abs=0.5)


def test_play_is_cancelled_by_estop_hold_and_manual_target(bridge_url):
    state = _connect(bridge_url)
    start = dict(state["joints"])
    far = _pose(start, shoulder_pan=start["shoulder_pan"] + 40)
    slow = {"points": [start, far, start], "dt": 1.0, "speed": 0.1}        # 20 s: không tự kết thúc trong lúc thử
    for cancel, reason in (("/estop", "estop"), ("/hold", "stopped"), ("/play_stop", "stopped")):
        assert post(bridge_url, "/play", slow)[0] == 200
        assert get_state(bridge_url)["play"]["active"]
        post(bridge_url, cancel)
        assert wait_until(bridge_url, lambda s: s["play"] is None)["play_last"] == reason
        if cancel == "/estop":
            post(bridge_url, "/enable")                                      # bật lực lại để thử tiếp
    assert post(bridge_url, "/play", slow)[0] == 200
    post(bridge_url, "/target", {"joints": {"shoulder_pan": start["shoulder_pan"]}})   # kéo thanh trượt giữa chừng
    assert wait_until(bridge_url, lambda s: s["play"] is None)["play_last"] == "manual"


def test_play_validation_and_limit_clipping(bridge_url):
    state = _connect(bridge_url)
    start = dict(state["joints"])
    assert post(bridge_url, "/play", {"points": [start], "dt": 0.1})[0] == 400                                   # cần >= 2 điểm
    assert post(bridge_url, "/play", {"points": [start, start], "dt": 0.1, "speed": 5})[0] == 400              # tốc độ quá lớn
    assert post(bridge_url, "/play", {"points": [start, start], "dt": 0.0001})[0] == 400                        # dt quá nhỏ
    assert post(bridge_url, "/play", {"points": [start, {"shoulder_pan": 1}], "dt": 0.1})[0] == 400            # thiếu khớp
    assert post(bridge_url, "/play", {"points": [start, _pose(start, wrist_flex=float("nan"))], "dt": 0.1})[0] == 400
    over = _pose(start, shoulder_pan=900.0)                                                                      # vượt giới hạn: bị kẹp, không bị từ chối
    code, body = post(bridge_url, "/play", {"points": [start, over], "dt": 1.0, "speed": 0.1})
    assert code == 200 and body["play"]["clipped"] == 1
    wait_until(bridge_url, lambda s: s["target"]["shoulder_pan"] <= state["limits"]["shoulder_pan"][1] + 1e-6)
    post(bridge_url, "/estop")
    post(bridge_url, "/disconnect")
    assert post(bridge_url, "/play", {"points": [start, start], "dt": 0.1})[0] == 400                           # chưa kết nối


class _FakeStore:
    """Store tối thiểu: một ván 5 khung với jq (độ) và fo (rad), bước 0,05 giây."""
    def __init__(self, n=5):
        self.frames = [{"jq": [10.0 * i, -5.0 * i, 3.0 * i, 0.0, 20.0], "fo": 0.3 + 0.1 * i} for i in range(n)]

    def payload(self, source):
        return {"scene": {"step_dt": 0.05}}

    def episode(self, source, payload, index):
        return {"seed": 42, "name": "seed 42", "success": True, "frames": self.frames}


def test_seed_trajectory_uses_sim_to_real_and_step_dt():
    from sim_engine import real_units

    traj = api.seed_trajectory(_FakeStore(), "lab", 0)
    assert traj["dt"] == pytest.approx(0.05) and len(traj["points"]) == 5 and traj["seed"] == 42
    arm, grip = real_units.real_to_sim(traj["points"][2])
    assert [round(math.degrees(a), 2) for a in arm] == pytest.approx([20.0, -10.0, 6.0, 0.0, 20.0], abs=0.01)
    assert grip == pytest.approx(0.5, abs=0.01) or grip == pytest.approx(config.GRIPPER_CLOSED_RAD + 0.3 * (config.GRIPPER_OPEN_RAD - config.GRIPPER_CLOSED_RAD), abs=0.05)
    long = api.seed_trajectory(_FakeStore(n=9000), "lab", 0)                 # quá nhiều khung: lấy thưa, dt tăng theo
    assert len(long["points"]) <= api.PLAY_MAX_POINTS and long["dt"] == pytest.approx(0.05 * 3)


def test_studio_seed_plan_and_play_seed_through_bridge(bridge_url):
    _connect(bridge_url)
    plan = api.real_seed_plan(_FakeStore(), "lab", 0, 0.5)
    assert plan["have_limits"] and plan["points"] == 5 and plan["duration_s"] == pytest.approx(0.2 / 0.5, abs=0.05)
    assert set(plan["joints"]) == set(real_bridge.JOINTS) and "clipped" in plan["joints"]["shoulder_pan"]
    with pytest.raises(ValueError, match="Tốc độ"):
        api.real_seed_plan(_FakeStore(), "lab", 0, 3.0)
    state = api.play_seed(_FakeStore(n=400), {"source": "lab", "episode": 0, "speed": 0.1})
    assert state["play"]["active"] and state["play"]["label"] == "seed 42" and state["play"]["total"] == 400
    with pytest.raises(ValueError, match="episode"):
        api.play_seed(_FakeStore(), {"source": "lab", "episode": "0"})
    post(bridge_url, "/estop")


def test_play_accepts_long_trajectory_over_old_1mb_limit_and_rest_pose(bridge_url, monkeypatch):
    """Kịch bản dài tối đa 4000 điểm (~1 MB JSON) từng bị từ chối "Yêu cầu quá lớn"; "Vị trí nghỉ" đưa đích về tư thế Lab."""
    _connect(bridge_url)
    monkeypatch.setattr(api.config, "REAL_BRIDGE_URL", bridge_url)
    state = api.play_seed(_FakeStore(n=3999), {"source": "lab", "episode": 0, "speed": 0.1})
    assert state["play"]["total"] == 3999
    rest = api.real_rest()
    assert rest["play"] is None                       # đặt đích tay huỷ lần phát
    expected = api.real_units.sim_to_real(api.config.HOME_QPOS_RAD[:5], api.config.GRIPPER_REST_RAD)
    assert rest["target"]["shoulder_lift"] == pytest.approx(expected["shoulder_lift"], abs=3.5)   # có thể bị kẹp giới hạn
    post(bridge_url, "/estop")


def test_seed_steps_and_mapping_roundtrip(tmp_path, monkeypatch):
    from sim_engine import real_units

    monkeypatch.setattr(real_units, "MAP_FILE", tmp_path / "real_map.json")
    saved = real_units.get_mapping()
    try:
        steps = api.seed_steps(_FakeStore(), "lab", 0)
        assert len(steps["steps"]) == 5 and steps["steps"][2]["sim_deg"][0] == pytest.approx(20.0)
        assert steps["steps"][2]["real"]["shoulder_pan"] == pytest.approx(20.0)
        real_units.set_mapping({"sign": [-1, 1, 1, 1, 1], "offset_deg": [10, 0, 0, 0, 0], "gripper_open": 80})
        again = api.seed_steps(_FakeStore(), "lab", 0)
        assert again["steps"][2]["real"]["shoulder_pan"] == pytest.approx(-(20.0 - 10.0))   # (sim - offset) / sign
        assert (tmp_path / "real_map.json").is_file()
        for bad in ({"sign": [2, 1, 1, 1, 1]}, {"offset_deg": [999, 0, 0, 0, 0]}, {"gripper_open": 1, "gripper_closed": 0}):
            with pytest.raises(ValueError):
                real_units.set_mapping(bad)
    finally:
        real_units.set_mapping(saved, save=False)


def test_torque_off_only_near_rest_pose(bridge_url, monkeypatch):
    monkeypatch.setattr(api.config, "REAL_BRIDGE_URL", bridge_url)
    _connect(bridge_url)
    state = api.bridge_call("/state")
    assert api.safe_off_check(state)["ok"]                                  # vừa kết nối: đang ở Home
    far = dict(state["joints"], shoulder_lift=state["joints"]["shoulder_lift"] + 40)
    assert not api.safe_off_check({**state, "joints": far, "home": state["home"]})["ok"]
    assert api.real_torque_off()["torque"] is False
    monkeypatch.setattr(api, "bridge_call", lambda path, body=None, timeout=2.0: {**state, "joints": far})   # tay đang ở xa tư thế nghỉ
    with pytest.raises(ValueError, match="vị trí nghỉ"):
        api.real_torque_off()


def test_play_stats_measure_lag_offset_and_jitter():
    from sim_engine.learning import play_stats

    n, dt = 120, 1 / 30
    target = [20.0 * math.sin(2 * math.pi * k / 60) for k in range(n)]
    present = [target[max(0, k - 3)] + 2.0 for k in range(n)]               # trễ 3 nhịp + lệch hệ thống +2°
    st = play_stats.joint_stats(target, present, dt)
    assert st["lag_s"] == pytest.approx(3 * dt, abs=1e-6) and st["rms_lag"] == pytest.approx(2.0, abs=0.35)
    assert st["mean"] == pytest.approx(2.0, abs=1.5) and st["rms"] > st["rms_lag"]
    rough = [v + (1.5 if k % 2 else -1.5) for k, v in enumerate(target)]    # rung xen kẽ
    assert play_stats.joint_stats(target, rough, dt)["jitter"] > 5 * st["jitter"]
    with pytest.raises(ValueError):
        play_stats.play_report([(0, {}, {})] * 3, ["a"])


def test_finished_play_writes_report_csv_and_jsonl(bridge_url, tmp_path):
    _connect(bridge_url)
    start = get_state(bridge_url)["joints"]
    pts = [dict(start), dict(start, elbow_flex=start["elbow_flex"] - 12), dict(start)]
    post(bridge_url, "/play", {"points": pts, "dt": 0.5, "speed": 1.0, "label": "do thu", "meta": {"note": "ghi chu"}})
    deadline = time.time() + 8
    while time.time() < deadline and not get_state(bridge_url).get("play_report"):
        time.sleep(0.1)
    report = get_state(bridge_url)["play_report"]
    assert report and report["label"] == "do thu" and report["reason"] == "done" and report["meta"] == {"note": "ghi chu"}
    assert set(report["joints"]) == set(real_bridge.JOINTS) and "tuning" in report and report["max_step"] == 5.0
    assert (tmp_path / "play_logs" / report["csv"]).is_file()
    rows = [json.loads(line) for line in (tmp_path / "real_measure.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rows[-1]["id"] == report["id"]


def test_connect_reset_and_half_open_cleanup(bridge_url, monkeypatch):
    _connect(bridge_url)
    code, body = post(bridge_url, "/connect", {"port": "FAKE", "id": "x"})
    assert code == 400 and "Đặt lại kết nối" in body["error"]                 # đã giữ kết nối: chỉ dẫn rõ
    code, body = post(bridge_url, "/connect", {"port": "FAKE", "id": "x", "reset": True})
    assert code == 200 and body["connected"] is True
    post(bridge_url, "/disconnect")
    monkeypatch.setattr(real_bridge.FakeArm, "read_tuning", lambda self: (_ for _ in ()).throw(RuntimeError("hub lỏng")))
    code, _ = post(bridge_url, "/connect", {"port": "FAKE", "id": "x"})
    assert code == 400 and get_state(bridge_url)["connected"] is False       # thất bại giữa chừng: không để kết nối nửa vời


def test_link_loss_drops_connection_and_state_never_blocks(bridge_url, monkeypatch):
    monkeypatch.setattr(real_bridge, "LINK_LOST_TICKS", 3)
    _connect(bridge_url)
    arm_cls = real_bridge.FakeArm
    monkeypatch.setattr(arm_cls, "read", lambda self: (_ for _ in ()).throw(OSError("USB rút")))
    deadline = time.time() + 5
    while time.time() < deadline and get_state(bridge_url)["connected"]:
        time.sleep(0.1)
    st = get_state(bridge_url)
    assert st["connected"] is False and "Mất liên lạc" in st["notice"]
    assert post(bridge_url, "/connect", {"port": "FAKE", "id": "x", "reset": True})[0] in (200, 400)   # không kẹt "đã kết nối"


def test_state_does_not_wait_for_a_busy_control_loop():
    server, bridge = real_bridge.serve(0, fake=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        bridge.lock.acquire()                      # như vòng điều khiển đang kẹt đọc động cơ
        try:
            t0 = time.time()
            st = get_state(url)
            assert time.time() - t0 < 2 and st["busy"] is True and "Đặt lại kết nối" in st["error"]
        finally:
            bridge.lock.release()
    finally:
        server.shutdown()
        bridge.close()
        server.server_close()


def test_touch_mark_log_and_fit(bridge_url, monkeypatch, tmp_path):
    """Đánh dấu chạm bàn: ghi log kèm độ cao sim; gợi ý độ lệch làm độ cao còn lại gần 0."""
    from sim_engine.studio.server import Lab

    monkeypatch.setattr(api.config, "REAL_BRIDGE_URL", bridge_url)
    monkeypatch.setattr(api, "TOUCH_FILE", tmp_path / "touch_log.jsonl")
    lab = Lab()
    with pytest.raises(ValueError, match="Chưa kết nối"):
        api.touch_mark(lab)
    _connect(bridge_url)
    poses = {"poses": []}
    # đưa tay tới vài tư thế khác nhau rồi đánh dấu
    base = get_state(bridge_url)["joints"]
    for dl, de in ((0, 0), (15, -10), (30, -25)):
        post(bridge_url, "/target", {"joints": dict(base, shoulder_lift=base["shoulder_lift"] + dl, elbow_flex=base["elbow_flex"] + de)})
        wait_until(bridge_url, lambda s: abs(s["joints"]["shoulder_lift"] - (base["shoulder_lift"] + dl)) < 0.6)
        entry = api.touch_mark(lab, "thử")
        assert "ee_h_mm" in entry and entry["note"] == "thử" and entry["joints"]["shoulder_lift"] == pytest.approx(base["shoulder_lift"] + dl, abs=0.7)
    data = api.touches(lab)
    assert len(data["touches"]) == 3 and data["fit"]["n"] == 3
    fit = data["fit"]
    assert max(abs(x) for x in fit["resid_mm"]) <= max(abs(t["err_mm"]) for t in data["touches"]) + 1e-6   # gợi ý không làm tệ hơn
    from sim_engine import real_units
    saved = real_units.get_mapping()
    try:                                                   # áp gợi ý rồi tính lại theo bảng mới: độ cao thật sự giảm (xấp xỉ tuyến tính nên dung sai vài mm)
        before = sum(abs(x["err_mm"]) for x in data["touches"])
        real_units.set_mapping({"offset_deg": fit["offset_deg"]}, save=False)
        after = api.touches(lab)
        assert sum(abs(x["err_mm"]) for x in after["touches"]) < before + 5.0
    finally:
        real_units.set_mapping(saved, save=False)
    assert api.touch_clear()["touches"] == []


def test_real_arm_config_status_export_apply(tmp_path, monkeypatch):
    """real_arm_config: export chép hiệu chuẩn máy -> repo, apply chép repo -> máy (lưu bản cũ), status báo khớp / khác."""
    from sim_engine import paths
    from sim_engine.tools import real_arm_config as rac

    monkeypatch.setattr(paths, "REAL_ARM", tmp_path / "repo")
    monkeypatch.setenv("HF_LEROBOT_HOME", str(tmp_path / "hf"))
    robot = tmp_path / "hf" / "calibration" / "robots" / "so_follower" / "arm1.json"
    robot.parent.mkdir(parents=True)
    robot.write_text('{"shoulder_pan": {"id": 1, "range_min": 10}}')
    st = {r["name"]: r["state"] for r in rac.status("arm1", "ld")}
    assert "export" in st["calibration.json"] and "mặc định" in st["mapping.json"]
    assert "đã chép" in rac.sync("export", "arm1", "ld", dry=False)[0]
    assert {r["name"]: r["state"] for r in rac.status("arm1", "ld")}["calibration.json"] == "khớp"
    robot.write_text('{"shoulder_pan": {"id": 1, "range_min": 99}}')          # máy khác hiệu chuẩn khác
    assert {r["name"]: r["state"] for r in rac.status("arm1", "ld")}["calibration.json"] == "KHÁC NHAU"
    assert "SẼ chép" in rac.sync("apply", "arm1", "ld", dry=True)[0] and "99" in robot.read_text()
    assert "đã chép, bản cũ lưu" in rac.sync("apply", "arm1", "ld", dry=False)[0]
    assert "10" in robot.read_text() and list(robot.parent.glob("arm1.json.bak-*"))


def test_studio_arm_config_ui(tmp_path, monkeypatch):
    """Thẻ Kết nối: thiếu file thì tự nạp, có bản khác thì KHÔNG ghi đè, apply lưu bản cũ, export đưa về repo, id lạ và lúc đang nối bị từ chối."""
    from sim_engine import paths
    from sim_engine.tools import real_arm_config as rac

    monkeypatch.setattr(paths, "REAL_ARM", tmp_path / "repo")
    monkeypatch.setenv("HF_LEROBOT_HOME", str(tmp_path / "hf"))
    connected = {"connected": False}
    monkeypatch.setattr(api, "bridge_call", lambda *a, **k: dict(connected))
    repo = tmp_path / "repo" / "arm1" / "calibration.json"
    repo.parent.mkdir(parents=True)
    repo.write_text('{"a": 1}')
    local = tmp_path / "hf" / "calibration" / "robots" / "so_follower" / "arm1.json"
    code = lambda: {r["name"]: r["code"] for r in api.arm_config("arm1")["items"]}["calibration.json"]
    assert code() == "repo_only"
    assert rac.install_missing("arm1", "ld") == ["calibration.json"] and code() == "match"
    local.write_text('{"a": 2}')
    assert rac.install_missing("arm1", "ld") == [] and "2" in local.read_text() and code() == "differ"
    api.arm_config_sync({"action": "apply", "id": "arm1"})
    assert "1" in local.read_text() and list(local.parent.glob("arm1.json.bak-*"))
    local.write_text('{"a": 3}')
    api.arm_config_sync({"action": "export", "id": "arm1"})
    assert "3" in repo.read_text() and code() == "match"
    for bad in ("../x", "a/b", ".x"):
        with pytest.raises(ValueError):
            api.arm_config(bad)
    with pytest.raises(ValueError):
        api.arm_config_sync({"action": "rm", "id": "arm1"})
    connected["connected"] = True
    with pytest.raises(ValueError, match="Ngắt"):
        api.arm_config_sync({"action": "apply", "id": "arm1"})


def test_touch_link_contact_adds_constraint(bridge_url, monkeypatch, tmp_path):
    """Đánh dấu kẹp chạm thân khớp 2: sai số = khe hở sim; fit kéo khe về gần 0 mà không bỏ điểm chạm bàn."""
    from sim_engine.studio.server import Lab

    monkeypatch.setattr(api.config, "REAL_BRIDGE_URL", bridge_url)
    monkeypatch.setattr(api, "TOUCH_FILE", tmp_path / "touch_log.jsonl")
    lab = Lab()
    _connect(bridge_url)
    with pytest.raises(ValueError):
        api.touch_mark(lab, "", "link", "base")                       # thân không hợp lệ
    base = get_state(bridge_url)["joints"]
    # tư thế gấp gọn đầu ván (bước 4 của seed 2): vai -91.7, khuỷu 67, cổ tay 78.9 (sim); tay giả ở mapping mặc định nên đặt thẳng
    post(bridge_url, "/target", {"joints": dict(base, shoulder_lift=-91.7, elbow_flex=67.0, wrist_flex=78.9)})
    wait_until(bridge_url, lambda s: abs(s["joints"]["wrist_flex"] - 78.9) < 0.6 and abs(s["joints"]["elbow_flex"] - 67.0) < 0.6, timeout=8.0)
    api.touch_mark(lab, "bước 4", "link", "shoulder")
    data = api.touches(lab)
    link = [t for t in data["touches"] if t["kind"] == "link"][0]
    assert 3.0 < link["err_mm"] < 9.0                                   # sim còn hở ~6 mm tới thân khớp 2
    fit = data["fit"]
    assert fit["kinds"] == ["link"]
    assert abs(fit["resid_mm"][0]) < 1.0                                # một ràng buộc, ba ẩn: kéo khe hở về ~0


def test_touch_gap_history_and_delete(bridge_url, monkeypatch, tmp_path):
    """Khe thực đo trừ vào sai số; lịch sử bảng cho RMS trên cùng tập điểm; xoá điểm theo số dòng."""
    from sim_engine import real_units
    from sim_engine.studio.server import Lab

    monkeypatch.setattr(api.config, "REAL_BRIDGE_URL", bridge_url)
    monkeypatch.setattr(api, "TOUCH_FILE", tmp_path / "touch_log.jsonl")
    monkeypatch.setattr(real_units, "MAP_FILE", tmp_path / "mapping.json")
    saved = real_units.get_mapping()
    lab = Lab()
    _connect(bridge_url)
    try:
        api.touch_mark(lab, "chạm", "table")
        api.touch_mark(lab, "cách 5 mm", "table", None, 5.0)
        with pytest.raises(ValueError):
            api.touch_mark(lab, "", "table", None, 500)
        rows = api.touches(lab)["touches"]
        assert rows[1]["gap_mm"] == 5.0 and rows[1]["err_mm"] == pytest.approx(rows[0]["err_mm"] - 5.0, abs=0.2)   # cùng tư thế, đo khe 5 mm
        real_units.set_mapping({"offset_deg": [0, 0, 0, 0, 0]})
        real_units.set_mapping({"offset_deg": [0, 5, 0, 0, 0]})
        real_units.set_mapping({"offset_deg": [0, 5, 0, 0, 0]})            # trùng bản liền trước: không ghi thêm
        hist = api.touch_history(lab)["history"]
        assert len(hist) == 2 and all(h["n"] == 2 and h["rms_mm"] is not None for h in hist)
        assert hist[0]["rms_mm"] != hist[1]["rms_mm"]
        assert api.touch_delete([rows[0]["idx"]]) == {"deleted": 1}
        assert len(api.touches(lab)["touches"]) == 1
    finally:
        real_units.set_mapping(saved, save=False)


def test_arm_role_by_voltage():
    assert real_bridge.arm_role(5.5) == "leader"
    assert real_bridge.arm_role(12.2) == "follower"
    assert real_bridge.arm_role(7.4) == "unknown"          # bản follower 7,4 V: không đoán, để người dùng chọn


def test_follower_voltage_guard_rejects_leader():
    real_bridge.check_follower_voltage("COM6", [12.2, 12.3])                 # follower: qua
    with pytest.raises(RuntimeError, match="leader"):
        real_bridge.check_follower_voltage("COM5", [5.4, 5.5, 5.5])


def test_probe_ports_assigns_roles_and_survives_one_bad_port(monkeypatch):
    ports = [{"device": "COM3", "description": "Bluetooth", "chip": None, "likely": False},
             {"device": "COM5", "description": "CH340", "chip": "QinHeng CH34x", "likely": True},
             {"device": "COM6", "description": "CH340", "chip": "QinHeng CH34x", "likely": True},
             {"device": "COM7", "description": "CH340", "chip": "QinHeng CH34x", "likely": True}]
    monkeypatch.setattr(real_bridge, "list_ports", lambda: ports)

    def reader(port):
        if port == "COM7":
            raise OSError("cổng đang bị giữ")
        return [5.4, 5.5] if port == "COM5" else [12.2, 12.3]

    got = {p["device"]: p for p in real_bridge.probe_ports(reader=reader)}
    assert set(got) == {"COM5", "COM6", "COM7"}                              # COM3 (Bluetooth) bỏ qua
    assert got["COM5"]["role"] == "leader" and got["COM6"]["role"] == "follower"
    assert got["COM7"]["volts"] is None and "giữ" in got["COM7"]["error"]
    assert [p["device"] for p in real_bridge.probe_ports(skip=("COM6",), reader=reader)] == ["COM5", "COM7"]


def test_probe_endpoint_is_empty_in_fake_mode(bridge_url):
    assert api.bridge_call("/probe") == {"ports": [], "mode": "fake"}

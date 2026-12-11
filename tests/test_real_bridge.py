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

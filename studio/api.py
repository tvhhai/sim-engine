"""Studio screen APIs kept separate from the legacy Lab request handler."""

import atexit
import json
import math
import mimetypes
import os
from pathlib import Path
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

import mujoco

from .. import config, paths, real_units
from .store import render_full_replay


def scene_from_source(store, source, index=0):
    if source.startswith("run:"):
        return store.case(source[4:])
    if source == "lab":
        return json.loads((store.directory / "lab_case.json").read_text(encoding="utf-8"))
    payload = store.payload(source)
    episode = store.episode(source, payload, index)
    frame = episode["frames"][0]
    keys = ("pan", "lift", "elbow", "wflex", "wroll")
    q = frame.get("bq", [1, 0, 0, 0])
    yaw = math.degrees(math.atan2(2 * (q[0] * q[3] + q[1] * q[2]), 1 - 2 * (q[2] ** 2 + q[3] ** 2)))
    objects = frame.get("objects") or [{"id": "object-1", "type": "box", "color": "#ed8067",
                                        "x": frame["box"][0], "y": frame["box"][1], "yaw": yaw}]
    target = next((obj for obj in objects if obj.get("body") == "box"), objects[0])
    pose = dict(zip(keys, frame["jq"]), grip=frame["fo"], bx=target["x"], by=target["y"],
                byaw=target["yaw"], wx=episode["bowl"][0], wy=episode["bowl"][1],
                objects=objects, target_id=target["id"])
    return {"name": episode.get("name", f"seed {episode['seed']}"), "seed": episode["seed"], "pose": pose}


# Tài liệu lưu trữ, không hiện trong Studio: README gốc của repo upstream (ảnh và hướng dẫn của bản pygame cũ).
HIDDEN_DOCS = {"upstream_README", "chuan_bi_tay_that"}   # chuan_bi_tay_that: ghi chú tay thật, chưa hiện trong màn "Hướng dẫn"


def docs_list():
    """Tài liệu trong docs/: tên file (không đuôi), tiêu đề (dòng "# ..." đầu tiên) và loại.

    kind = "html": có bản đọc cho người ở docs/html/<tên>.html (báo cáo, sổ tay); Studio hiện bản HTML, file .md là bản gốc cho agent.
    kind = "md": hướng dẫn Markdown dựng thẳng trong Studio. Bỏ qua HIDDEN_DOCS.
    """
    out = []
    for path in sorted(paths.DOCS.glob("*.md")):
        if path.stem in HIDDEN_DOCS:
            continue
        text = path.read_text(encoding="utf-8")
        title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), path.stem)
        kind = "html" if (paths.DOCS / "html" / f"{path.stem}.html").is_file() else "md"
        out.append({"name": path.stem, "title": title, "kind": kind})
    return out


def handle_docs(handler, path):
    """GET /studio/docs (danh sách), /studio/docs/<tên>.md, /studio/docs/image/<file>, /studio/docs/html/<file> (báo cáo HTML + css/js)."""
    if path == "/studio/docs":
        handler._send(json.dumps({"docs": docs_list()}, ensure_ascii=False))
        return
    name = path[len("/studio/docs/"):]
    if re.fullmatch(r"[A-Za-z0-9_-]+\.md", name) and name[:-3] not in HIDDEN_DOCS and (paths.DOCS / name).is_file():
        handler._send((paths.DOCS / name).read_text(encoding="utf-8"), "text/markdown")
        return
    for folder in ("image", "html"):
        if name.startswith(folder + "/"):
            root = (paths.DOCS / folder).resolve()
            file = (root / name[len(folder) + 1:]).resolve()
            if file.is_relative_to(root) and file.is_file():
                handler._send(file.read_bytes(), mimetypes.guess_type(file.name)[0] or "application/octet-stream")
                return
    handler.send_error(404)


TRAIN_STATS = paths.RESULTS / "train_stats.json"


def handle_train_stats(handler):
    """GET /studio/train-stats: số liệu màn "Thống kê train" (điểm chấm 774 seed của các lần train), đọc từ results/train_stats.json."""
    try:
        data = json.loads(TRAIN_STATS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        handler.send_error(404)
        return
    handler._send(json.dumps(data, ensure_ascii=False))


# --- Tay thật: Studio chỉ chuyển tiếp tới cầu nối learning/real_bridge.py (chạy trong venv có LeRobot) ---
REAL_COMMANDS = {"connect", "disconnect", "target", "home", "hold", "estop", "enable", "tuning", "play_stop"}


def bridge_call(path, body=None, timeout=2.0):
    """Gọi cầu nối; trả dict. Cầu nối chưa chạy thì trả {"error", "bridge": False} thay vì ném lỗi."""
    data = None if body is None else json.dumps(body, separators=(",", ":")).encode("utf-8")   # gọn: quỹ đạo kịch bản dài hàng trăm KB
    req = urllib.request.Request(config.REAL_BRIDGE_URL + path, data=data,
                                 headers={"Content-Type": "application/json"} if data is not None else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:          # cầu nối trả 400 kèm {"error": ...}
        try:
            return json.loads(exc.read())
        except ValueError:
            return {"error": f"Cầu nối báo lỗi {exc.code}"}
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        return {"error": f"Chưa kết nối được cầu nối {config.REAL_BRIDGE_URL} ({getattr(exc, 'reason', exc)}). "
                         "Chạy: python -m sim_engine.learning.real_bridge [--fake]", "bridge": False}


# --- Bật / tắt cầu nối từ Studio ---
# Cầu nối chạy trong venv LeRobot (config.REAL_BRIDGE_PYTHON), Studio chỉ mở một tiến trình con với tham số cố định
# (không nhận lệnh tuỳ ý từ trình duyệt). Cầu nối do người dùng tự mở ngoài Studio thì Studio dùng được nhưng không tắt được.
_bridge_proc = {"proc": None, "fake": False}


def bridge_alive(timeout=0.8):
    return bridge_call("/state", timeout=timeout).get("bridge") is not False


def bridge_managed():
    """Cầu nối do Studio tự mở và còn chạy."""
    proc = _bridge_proc["proc"]
    return proc is not None and proc.poll() is None


def bridge_port():
    return urllib.parse.urlparse(config.REAL_BRIDGE_URL).port or 8781


def _log_tail(path, lines=6):
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace").strip().splitlines()
    except OSError:
        return ""
    return " | ".join(line.strip() for line in text[-lines:] if line.strip())


def start_bridge(fake=False, wait_s=15.0):
    """Mở cầu nối (tay thật hoặc --fake) và chờ tới khi nó trả lời."""
    if bridge_alive():
        state = bridge_call("/state", timeout=1.0)
        if state.get("connected"):
            raise ValueError("Cầu nối đang chạy và đang kết nối tay; ngắt kết nối rồi tắt cầu nối trước khi đổi chế độ")
        if bool(state.get("mode") == "fake") != bool(fake):
            raise ValueError(f"Cầu nối đang chạy ở chế độ {'giả lập' if state.get('mode') == 'fake' else 'tay thật'}; tắt rồi bật lại để đổi chế độ")
        return {"started": False, "managed": bridge_managed(), **state}
    python = config.REAL_BRIDGE_PYTHON
    if not Path(python).is_file():
        raise ValueError(f"Không thấy Python của LeRobot: {python}. Đặt biến môi trường SIM_REAL_PYTHON rồi mở lại Studio.")
    paths.STUDIO_DATA.mkdir(parents=True, exist_ok=True)
    log_path = paths.STUDIO_DATA / "real_bridge.log"
    cmd = [python, "-m", "sim_engine.learning.real_bridge", "--port", str(bridge_port())] + (["--fake"] if fake else [])
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    with open(log_path, "wb") as log:
        proc = subprocess.Popen(cmd, cwd=str(paths.ROOT), env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    _bridge_proc.update(proc=proc, fake=bool(fake))
    deadline = time.monotonic() + wait_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise ValueError(f"Cầu nối thoát ngay (mã {proc.returncode}). Nhật ký {log_path.name}: {_log_tail(log_path)}")
        if bridge_alive(timeout=0.5):
            return {"started": True, "managed": True, **bridge_call("/state", timeout=1.0)}
        time.sleep(0.3)
    stop_bridge()
    raise ValueError(f"Cầu nối không trả lời sau {wait_s:.0f} giây. Nhật ký {log_path.name}: {_log_tail(log_path)}")


def stop_bridge():
    """Tắt cầu nối do Studio mở: ngắt kết nối tay trước (tắt lực), rồi dừng tiến trình."""
    proc = _bridge_proc["proc"]
    if proc is None or proc.poll() is not None:
        _bridge_proc["proc"] = None
        if bridge_alive():
            raise ValueError("Cầu nối đang chạy ở cửa sổ khác (không phải do Studio mở). Bấm Ctrl+C trong cửa sổ đó để dừng.")
        return {"stopped": False, "running": False}
    bridge_call("/disconnect", {}, timeout=3.0)       # tay thật: ngắt kết nối = tắt lực, giải phóng cổng COM
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    _bridge_proc["proc"] = None
    return {"stopped": True, "running": False}


@atexit.register
def _stop_bridge_on_exit():
    if bridge_managed():
        try:
            stop_bridge()
        except (ValueError, OSError):
            pass


# --- Phát kịch bản từ mô phỏng ra tay thật ---
PLAY_MAX_POINTS = 4000          # trùng real_bridge.PLAY_MAX_POINTS
PLAY_SPEED_RANGE = (0.1, 1.0)   # trùng real_bridge.PLAY_SPEED_RANGE


def seed_trajectory(store, source, index):
    """Quỹ đạo của một ván replay đổi sang đơn vị tay thật: {"points": [{6 khớp}], "dt": giây gốc giữa hai điểm, ...}.

    Khung replay có "jq" (5 góc khớp, độ) và "fo" (độ mở hàm kẹp, rad). Đổi bằng real_units.sim_to_real: dấu và độ lệch từng khớp
    CHƯA ĐO (config.REAL_JOINT_SIGN / REAL_JOINT_OFFSET_DEG) nên góc tay thật có thể lệch, xem sổ tay."""
    payload = store.payload(source)
    episode = store.episode(source, payload, index)
    frames = episode.get("frames") or []
    if len(frames) < 2:
        raise ValueError("Ván này không có đủ khung hình để phát")
    step_dt = float((payload.get("scene") or {}).get("step_dt") or 1 / 30)
    stride = max(1, math.ceil(len(frames) / (PLAY_MAX_POINTS - 1)))
    points = []
    for frame in frames[::stride]:
        real = real_units.sim_to_real([math.radians(a) for a in frame["jq"]], frame["fo"])
        points.append({name: round(float(value), 3) for name, value in real.items()})
    return {"points": points, "dt": round(step_dt * stride, 5), "seed": episode.get("seed"),
            "name": episode.get("name", f"seed {episode.get('seed')}"), "success": episode.get("success")}


def real_seed_plan(store, source, index, speed):
    """Kế hoạch phát (để người dùng xem trước khi chạy): khoảng góc từng khớp, so với giới hạn của tay đang kết nối, thời lượng."""
    if not PLAY_SPEED_RANGE[0] <= speed <= PLAY_SPEED_RANGE[1]:
        raise ValueError(f"Tốc độ phát phải trong {PLAY_SPEED_RANGE[0]:g}-{PLAY_SPEED_RANGE[1]:g}")
    traj = seed_trajectory(store, source, index)
    pts = traj["points"]
    limits = (bridge_call("/state", timeout=1.0).get("limits")) or {}
    joints = {}
    for name in pts[0]:
        values = [p[name] for p in pts]
        lim = limits.get(name)
        outside = sum(1 for v in values if lim and (v < lim[0] - 1e-6 or v > lim[1] + 1e-6))
        joints[name] = {"min": min(values), "max": max(values), "limit": lim, "clipped": round(outside / len(values), 3)}
    return {"seed": traj["seed"], "name": traj["name"], "success": traj["success"], "points": len(pts),
            "duration_s": round((len(pts) - 1) * traj["dt"] / speed, 1), "sim_duration_s": round((len(pts) - 1) * traj["dt"], 1),
            "start": pts[0], "joints": joints, "have_limits": bool(limits)}


STEPS_MAX = 2000


def ee_heights(lab, steps):
    """Độ cao đầu kẹp (ee_site) so với mặt bàn, mm, cho từng bước: để đo bằng thước trên tay thật và đối chiếu với sim."""
    with lab.lock:
        m = lab.m
        d = mujoco.MjData(m)
        d.qpos[:] = lab.d.qpos
        gid = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, "table_top")
        table_z = float(lab.d.geom_xpos[gid][2] + m.geom_size[gid][2]) if gid >= 0 else 0.0
        out = []
        for st in steps:
            d.qpos[lab.qadr] = [math.radians(a) for a in st["sim_deg"]]
            d.qpos[lab.fl] = st["sim_grip_rad"]
            mujoco.mj_kinematics(m, d)
            out.append(round((float(d.site_xpos[lab.site][2]) - table_z) * 1000, 1))
    return out


def seed_steps(store, source, index, lab=None):
    """GET /studio/real/seed-steps: từng bước của ván (góc sim, độ mở kẹp sim, và giá trị tay thật tương ứng) để duyệt và đối chiếu."""
    payload = store.payload(source)
    episode = store.episode(source, payload, index)
    frames = episode.get("frames") or []
    if not frames:
        raise ValueError("Ván này không có khung hình")
    step_dt = float((payload.get("scene") or {}).get("step_dt") or 1 / 30)
    stride = max(1, math.ceil(len(frames) / STEPS_MAX))
    steps = []
    for i in range(0, len(frames), stride):
        f = frames[i]
        real = real_units.sim_to_real([math.radians(a) for a in f["jq"]], f["fo"])
        steps.append({"i": i, "t": round(i * step_dt, 3), "sim_deg": [round(float(a), 2) for a in f["jq"]],
                      "sim_grip_rad": round(float(f["fo"]), 4), "real": {k: round(float(v), 2) for k, v in real.items()}})
    if lab is not None:
        for st, h in zip(steps, ee_heights(lab, steps)):
            st["ee_h_mm"] = h
    return {"seed": episode.get("seed"), "name": episode.get("name"), "frames": len(frames), "stride": stride,
            "step_dt": step_dt, "steps": steps, "mapping": real_units.get_mapping(),
            "grip_rad": [config.GRIPPER_CLOSED_RAD, config.GRIPPER_OPEN_RAD]}


REST_TOL_DEG = 12.0   # sai lệch tối đa mỗi khớp tay (độ) để coi là "đang ở tư thế nghỉ" khi tắt lực


def rest_pose():
    """Tư thế nghỉ của Lab đổi sang đơn vị tay thật."""
    return real_units.sim_to_real(config.HOME_QPOS_RAD[:5], config.GRIPPER_REST_RAD)


def safe_off_check(state):
    """Tắt lực chỉ an toàn khi tay đang ở tư thế nghỉ (Lab) hoặc tư thế lúc kết nối (Home): tắt lực ở nơi khác tay sẽ rơi.
    Trả {ok, reason}. Dừng khẩn (Esc) vẫn luôn bấm được, không qua kiểm tra này."""
    joints = state.get("joints")
    if not state.get("connected") or not joints:
        return {"ok": False, "reason": "Chưa kết nối tay"}
    worst = {}
    for label, ref in (("tư thế nghỉ (Lab)", rest_pose()), ("Home (tư thế lúc kết nối)", state.get("home"))):
        if not ref:
            continue
        err = max(abs(joints[n] - ref[n]) for n in real_units.ARM_JOINTS)
        worst[label] = err
        if err <= REST_TOL_DEG:
            return {"ok": True, "reason": f"Đang gần {label} (lệch {err:.0f}°)"}
    near = min(worst.items(), key=lambda kv: kv[1]) if worst else None
    return {"ok": False, "reason": "Đưa tay về vị trí nghỉ trước" + (f" (gần nhất: {near[0]}, lệch {near[1]:.0f}° > {REST_TOL_DEG:.0f}°)" if near else "")}


def real_torque_off():
    """POST /studio/real/torque-off: tắt lực khi tay đã ở tư thế nghỉ; nếu không thì từ chối."""
    state = bridge_call("/state", timeout=1.0)
    check = safe_off_check(state)
    if not check["ok"]:
        raise ValueError(check["reason"] + ". Khẩn cấp thì dùng Dừng khẩn (Esc).")
    return bridge_call("/estop", {}, timeout=2.0)


def real_rest():
    """POST /studio/real/rest: đích = tư thế nghỉ của Lab (config.HOME_QPOS_RAD, kẹp khép) đổi sang đơn vị tay thật.
    Khác "Về Home" (tư thế lúc kết nối). Cầu nối vẫn kẹp giới hạn hiệu chuẩn và max_step; chiều / độ lệch sim→thật chưa đo."""
    pose = rest_pose()
    return bridge_call("/target", {"joints": {k: round(float(v), 2) for k, v in pose.items()}}, timeout=2.0)


def play_seed(store, body):
    """POST /studio/real/play-seed {source, episode, speed}: dựng quỹ đạo rồi giao cho cầu nối phát (cầu nối còn kẹp giới hạn và max_step)."""
    source, index, speed = str(body.get("source", "")), body.get("episode"), float(body.get("speed", 0.25))
    if not isinstance(index, int) or isinstance(index, bool):
        raise ValueError("episode phải là số nguyên")
    if not PLAY_SPEED_RANGE[0] <= speed <= PLAY_SPEED_RANGE[1]:
        raise ValueError(f"Tốc độ phát phải trong {PLAY_SPEED_RANGE[0]:g}-{PLAY_SPEED_RANGE[1]:g}")
    traj = seed_trajectory(store, source, index)
    label = f"seed {traj['seed']}" if traj["seed"] is not None else traj["name"]
    meta = {"source": source, "episode": index, "seed": traj["seed"], "mapping": real_units.get_mapping(),
            "note": str(body.get("note", ""))[:300], "stride_dt": traj["dt"]}
    return bridge_call("/play", {"points": traj["points"], "dt": traj["dt"], "speed": speed, "label": label, "meta": meta}, timeout=10.0)


def measurements(limit=30):
    """GET /studio/real/measurements: các lần đo gần nhất (mới trước), từ real_measure.jsonl do cầu nối ghi."""
    path = paths.STUDIO_DATA / "real_measure.jsonl"
    rows = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines()[-limit:]:
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    return {"measurements": rows[::-1]}


def real_fk(lab, joints):
    """Tư thế 3D của mô hình sim theo góc tay thật. Dùng MjData RIÊNG nên không đổi cảnh của Lab."""
    arm, grip = real_units.real_to_sim(joints)
    with lab.lock:
        m = lab.m
        d = mujoco.MjData(m)
        d.qpos[:] = lab.d.qpos
        d.qpos[lab.qadr] = arm
        d.qpos[lab.fl] = grip
        mujoco.mj_kinematics(m, d)
        pose = {lab.bname(b): {"p": d.xpos[b].round(5).tolist(), "R": d.xmat[b].round(5).tolist()} for b in lab.all_ids}
        ee = d.site_xpos[lab.site].round(5).tolist()
    return {"pose": pose, "ee": ee, "sim_deg": [round(math.degrees(a), 2) for a in arm], "sim_grip_rad": round(grip, 4)}


def handle_real_state(lab):
    """GET /studio/real/state: trạng thái cầu nối + tư thế 3D (nếu đã có góc khớp)."""
    state = bridge_call("/state", timeout=1.0)
    if state.get("joints"):
        state["sim"] = real_fk(lab, state["joints"])
    state["managed"] = bridge_managed()                       # cầu nối do Studio mở (Studio tắt được)
    state["can_start"] = Path(config.REAL_BRIDGE_PYTHON).is_file()   # có Python LeRobot để bật cầu nối
    if state.get("connected"):
        state["safe_off"] = safe_off_check(state)                    # tắt lực an toàn chỉ khi tay ở tư thế nghỉ
    return state


def handle_get(handler, lab, path, query):
    if not path.startswith("/studio/"):
        return False
    if path == "/studio/real/state":
        handler._send(json.dumps(handle_real_state(lab), ensure_ascii=False))
        return True
    if path == "/studio/real/ports":                 # cổng USB đang cắm (cầu nối liệt kê vì venv Studio không có pyserial)
        handler._send(json.dumps(bridge_call("/ports", timeout=1.5), ensure_ascii=False))
        return True
    if path == "/studio/docs" or path.startswith("/studio/docs/"):
        handle_docs(handler, path)
        return True
    if path == "/studio/train-stats":
        handle_train_stats(handler)
        return True
    store = lab.runner.store
    try:
        source = query.get("source", "lab")
        if path == "/studio/catalog":
            result = store.catalog()
        elif path == "/studio/runs":
            result = {"runs": store.list_runs()}
        elif path == "/studio/real/seed-steps":
            result = seed_steps(store, source, int(query.get("episode", "0")), lab)
        elif path == "/studio/real/measurements":
            result = measurements()
        elif path == "/studio/real/mapping":
            result = real_units.get_mapping()
        elif path == "/studio/real/seed-plan":
            result = real_seed_plan(store, source, int(query.get("episode", "0")), float(query.get("speed", "0.25")))
        elif path == "/studio/case":
            result = scene_from_source(store, source, int(query.get("episode", "0")))
        elif path in ("/studio/replay-data", "/studio/replay-view"):
            payload = store.payload(source)
            if path.endswith("replay-view"):
                if payload.get("episode_files"):
                    index = int(query.get("episode", "0"))
                    entries = list(payload["episodes"])
                    entries[index] = store.episode(source, payload, index)
                    payload = {**payload, "episodes": entries, "initial_episode": index}
                handler._send(render_full_replay(payload, paths.REPLAY_ASSETS), "text/html")
                return True
            if "episode" in query:
                index = int(query["episode"])
                result = {"scene": payload["scene"], "episodes": [store.episode(source, payload, index)]}
            else:
                result = payload
        elif path == "/studio/health":
            result = {"status": "ok", "mujoco": mujoco.__version__, "control_hz": config.CONTROL_FREQ,
                      "physics_dt": config.PHYSICS_TIMESTEP, "max_steps": config.MAX_EPISODE_STEPS,
                      "scene": Path(config.SCENE_XML).name, "run": lab.runner.snapshot(),
                      "workspace": dict(config.PICK_GREEN, pan=list(config.PICK_PAN_XY)),
                      "capabilities": ["lab", "full-replay", "multi-object", "run-history", "scene-import-export", "docs", "train-stats"]}
        else:
            handler.send_error(404)
            return True
        handler._send(json.dumps(result, ensure_ascii=False))
    except (OSError, ValueError, KeyError, IndexError) as exc:
        handler._send(json.dumps({"error": str(exc)}, ensure_ascii=False))
    return True


def handle_post(handler, lab):
    if not handler.path.startswith("/studio/"):
        return False
    if handler.headers.get("Content-Type", "").split(";")[0] != "application/json":
        handler.send_error(415)
        return True
    try:
        parts = handler.path.split("/")
        length = int(handler.headers.get("Content-Length", "0"))
        if not 0 < length <= 8192:
            raise ValueError("Invalid request size")
        body = json.loads(handler.rfile.read(length))
        store = lab.runner.store
        if len(parts) == 4 and parts[1:3] == ["studio", "real"] and parts[3] in REAL_COMMANDS:
            if not isinstance(body, dict):
                raise ValueError("Nội dung phải là object")
            # connect có thể chậm (mở cổng, ghi hiệu chuẩn); lệnh khác phải nhanh
            result = bridge_call("/" + parts[3], body, timeout=15.0 if parts[3] == "connect" else 2.0)
        elif len(parts) == 4 and parts[1:3] == ["studio", "real"] and parts[3] == "mapping":
            if not isinstance(body, dict):
                raise ValueError("Nội dung phải là object")
            result = real_units.set_mapping(body)
        elif len(parts) == 4 and parts[1:3] == ["studio", "real"] and parts[3] == "torque-off":
            result = real_torque_off()
        elif len(parts) == 4 and parts[1:3] == ["studio", "real"] and parts[3] == "rest":
            result = real_rest()
        elif len(parts) == 4 and parts[1:3] == ["studio", "real"] and parts[3] == "play-seed":
            if not isinstance(body, dict):
                raise ValueError("Nội dung phải là object")
            result = play_seed(store, body)
        elif len(parts) == 5 and parts[1:4] == ["studio", "real", "bridge"] and parts[4] in ("start", "stop"):
            if not isinstance(body, dict):
                raise ValueError("Nội dung phải là object")
            result = start_bridge(fake=bool(body.get("fake"))) if parts[4] == "start" else stop_bridge()
        elif handler.path == "/studio/lab/delete":                                   # xoá replay Lab gần nhất
            store.delete_lab()
            result = {"deleted": "lab"}
        elif len(parts) == 5 and parts[1:3] == ["studio", "runs"] and parts[4] == "delete":
            store.delete(parts[3])
            result = {"deleted": parts[3]}
        elif len(parts) == 5 and parts[1:3] == ["studio", "runs"] and parts[4] == "meta":
            if not isinstance(body, dict):
                raise ValueError("Metadata phải là object")
            result = store.update(parts[3], body)
        else:
            handler.send_error(404)
            return True
        handler._send(json.dumps(result, ensure_ascii=False))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        handler._send(json.dumps({"error": str(exc)}, ensure_ascii=False))
    return True

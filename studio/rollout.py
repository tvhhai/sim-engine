"""Chạy checkpoint ACT trên tay follower thật từ màn "Tay thật": Studio mở `lerobot-rollout` thành một tiến trình con.

Hai cách dừng:
  stop()  tạo file báo dừng -> lerobot coi như Ctrl+C: đưa tay về tư thế lúc bắt đầu (~3 giây) rồi ngắt, TẮT LỰC.
  kill()  giết tiến trình ngay: động cơ giữ đích cuối (vẫn có lực), tay đứng yên tại chỗ, không rơi.

Trình duyệt chỉ chọn tên checkpoint trong thư mục config.REAL_CHECKPOINT_DIR, cổng COM, id, số camera và thời lượng; lệnh do Studio dựng.
Chạy trực tiếp module này = bản giả cho chế độ giả lập: in vài dòng rồi chờ hết giờ hoặc bị dừng, không đụng phần cứng.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from .. import config, paths

DURATION_RANGE = (5.0, 120.0)   # giây; không cho chạy vô hạn
# Phải trùng camera lúc ghi demo (docs/so_tay_lerobot_tay_that.md mục 7), sai tên / cỡ thì model nhận ảnh lạ
CAMERA_TYPES = {"wrist": "opencv_crop", "front": "opencv"}
LOG_LINES = 14

_lock = threading.Lock()
_job = {"proc": None, "name": "", "fake": False, "started": 0.0, "duration": 0.0, "ended": 0.0, "stopping": False, "killed": False}


def log_path() -> Path:
    return paths.STUDIO_DATA / "rollout.log"


def stop_path() -> Path:
    return paths.STUDIO_DATA / "rollout.stop"


def checkpoints() -> dict:
    """{tên: thư mục chứa model} của các checkpoint ACT: <gốc>/<tên>/ hoặc <gốc>/<tên>/pretrained_model/."""
    root = Path(config.REAL_CHECKPOINT_DIR)
    out = {}
    for folder in sorted(root.iterdir()) if root.is_dir() else []:
        for model in (folder, folder / "pretrained_model"):
            try:
                kind = json.loads((model / "config.json").read_text(encoding="utf-8")).get("type")
            except (OSError, ValueError, AttributeError):
                continue
            if kind == "act" and (model / "model.safetensors").is_file():
                out[folder.name] = model
                break
    return out


def running() -> bool:
    proc = _job["proc"]
    return proc is not None and proc.poll() is None


def command(model: Path, port: str, robot_id: str, cameras: dict, duration: float) -> list:
    """Lệnh lerobot-rollout đầy đủ (chạy bằng Python của LeRobot, đứng ở thư mục sim-engine như cầu nối)."""
    spec = ", ".join(f"{slot}: {{type: {kind}, index_or_path: {cameras[slot]}, width: 640, height: 480, fps: 30}}"
                     for slot, kind in CAMERA_TYPES.items())
    return [config.REAL_BRIDGE_PYTHON, "-m", "sim_engine.learning.lerobot_cli", "rollout", "--strategy.type=base",
            f"--policy.path={model.as_posix()}", "--robot.type=so101_follower", f"--robot.port={port}", f"--robot.id={robot_id}",
            "--robot.cameras={ " + spec + " }", f"--duration={duration:g}", "--play_sounds=false"]


def parse_request(body: dict, fake: bool) -> dict:
    """Kiểm yêu cầu chạy từ trình duyệt. Sai thì ValueError kèm lý do."""
    if body.get("confirm") is not True:
        raise ValueError("Cần xác nhận đã dọn vùng làm việc trước khi tay tự chuyển động")
    found = checkpoints()
    name = str(body.get("checkpoint") or "")
    if name not in found:
        raise ValueError(f"Không thấy checkpoint ACT '{name}' trong {config.REAL_CHECKPOINT_DIR}")
    duration = float(body.get("duration", 30))
    if not DURATION_RANGE[0] <= duration <= DURATION_RANGE[1]:
        raise ValueError(f"Thời lượng phải trong {DURATION_RANGE[0]:g}-{DURATION_RANGE[1]:g} giây")
    out = {"name": name, "model": found[name], "duration": duration, "port": "FAKE", "cameras": {}}
    if fake:
        return out
    port = str(body.get("port") or "")
    if not re.fullmatch(r"COM\d{1,3}|/dev/tty[A-Za-z0-9.]{1,32}", port):
        raise ValueError("Chọn cổng follower trước khi chạy")
    cameras = body.get("cameras") or {}
    picked = {}
    for slot in CAMERA_TYPES:
        value = str(cameras.get(slot, ""))
        if not re.fullmatch(r"[0-4]", value):
            raise ValueError("Chọn đủ camera cổ tay và góc rộng ở khung Camera trước khi chạy")
        picked[slot] = int(value)
    if picked["wrist"] == picked["front"]:
        raise ValueError("Camera cổ tay và góc rộng phải khác nhau")
    return {**out, "port": port, "cameras": picked}


def start(request: dict, robot_id: str, fake: bool):
    with _lock:
        if running():
            raise ValueError("Model đang chạy, bấm Dừng trước")
        if fake:
            cmd = [sys.executable, "-m", "sim_engine.studio.rollout", str(request["duration"])]
        else:
            if not Path(config.REAL_BRIDGE_PYTHON).is_file():
                raise ValueError(f"Không thấy Python của LeRobot: {config.REAL_BRIDGE_PYTHON}")
            cmd = command(request["model"], request["port"], robot_id, request["cameras"], request["duration"])
        paths.STUDIO_DATA.mkdir(parents=True, exist_ok=True)
        stop_path().unlink(missing_ok=True)
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1",
               "SIM_STOP_FILE": str(stop_path())}
        with open(log_path(), "wb") as log:
            proc = subprocess.Popen(cmd, cwd=str(paths.ROOT), env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        _job.update(proc=proc, name=request["name"], fake=fake, started=time.monotonic(), duration=request["duration"],
                    ended=0.0, stopping=False, killed=False)


def stop():
    """Dừng êm (đưa tay về tư thế lúc bắt đầu rồi tắt lực). Không chạy thì thôi."""
    with _lock:
        if running():
            stop_path().touch()
            _job["stopping"] = True


def kill():
    """Dừng ngay, không đợi: cả cây tiến trình (python.exe của venv chỉ là vỏ mở python thật)."""
    with _lock:
        if not running():
            return
        proc = _job["proc"]
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=5)
        _job["killed"] = True


def status() -> dict:
    proc = _job["proc"]
    active = running()
    if proc is not None and not active and not _job["ended"]:
        _job["ended"] = time.monotonic()
    try:
        lines = [s.rstrip() for s in log_path().read_text(encoding="utf-8", errors="replace").splitlines() if s.strip()]
    except OSError:
        lines = []
    return {"running": active, "stopping": active and _job["stopping"], "killed": _job["killed"],
            "exit_code": None if proc is None or active else proc.returncode, "name": _job["name"], "fake": _job["fake"],
            "elapsed": round((_job["ended"] or time.monotonic()) - _job["started"], 1) if proc is not None else 0,
            "duration": _job["duration"], "log": lines[-LOG_LINES:] if proc is not None else [],
            "checkpoints": list(checkpoints()), "checkpoint_dir": str(config.REAL_CHECKPOINT_DIR)}


def _fake_main():
    from ..learning.stop_file import watch_stop_file

    duration = float(sys.argv[1])
    watch_stop_file(os.environ.get("SIM_STOP_FILE"))
    print("GIẢ LẬP: không nạp model, không đụng phần cứng", flush=True)
    start_at = time.monotonic()
    try:
        while time.monotonic() - start_at < duration:
            print(f"đang chạy {time.monotonic() - start_at:.0f}/{duration:.0f} giây", flush=True)
            time.sleep(1)
    except KeyboardInterrupt:
        print("Nhận lệnh dừng: đưa tay về tư thế lúc bắt đầu", flush=True)
    print("Rollout finished", flush=True)


if __name__ == "__main__":
    _fake_main()

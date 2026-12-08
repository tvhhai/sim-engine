"""Studio screen APIs kept separate from the legacy Lab request handler."""

import json
import math
import mimetypes
from pathlib import Path
import re

import mujoco

from .. import config, paths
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
HIDDEN_DOCS = {"upstream_README"} | {
    # Ẩn TẠM (08/12/2026) để màn "Hướng dẫn" gọn khi báo cáo: thông tin đã nằm trong bao_cao_tong_hop_2_goc_2026-12-08 hoặc chưa liên quan.
    # File vẫn còn trong docs/ và git; bỏ tên khỏi tập này để hiện lại.
    "bao_cao_ai_2026-12-01", "bao_cao_tom_tat", "bao_cao_act_goc_b_2026-12-07",
    "bao_cao_smolvla_10k_2026-12-06", "bao_cao_smolvla_pilot_15k_2026-12-06",
    "ke_hoach_vung_giua_2026-12-07", "giai_doan_lenh_chu", "chuan_bi_tay_that",
    "so_tay_ai", "so_tay_debug_ai",
}


def docs_list():
    """Các hướng dẫn Markdown trong docs/: tên file (không đuôi) và tiêu đề (dòng "# ..." đầu tiên). Bỏ qua HIDDEN_DOCS."""
    out = []
    for path in sorted(paths.DOCS.glob("*.md")):
        if path.stem in HIDDEN_DOCS:
            continue
        text = path.read_text(encoding="utf-8")
        title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), path.stem)
        out.append({"name": path.stem, "title": title})
    return out


def handle_docs(handler, path):
    """GET /studio/docs (danh sách), /studio/docs/<tên>.md (nội dung), /studio/docs/image/<file> (ảnh trong docs/image)."""
    if path == "/studio/docs":
        handler._send(json.dumps({"docs": docs_list()}, ensure_ascii=False))
        return
    name = path[len("/studio/docs/"):]
    if re.fullmatch(r"[A-Za-z0-9_-]+\.md", name) and name[:-3] not in HIDDEN_DOCS and (paths.DOCS / name).is_file():
        handler._send((paths.DOCS / name).read_text(encoding="utf-8"), "text/markdown")
        return
    if name.startswith("image/"):
        root = (paths.DOCS / "image").resolve()
        file = (root / name[len("image/"):]).resolve()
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


def handle_get(handler, lab, path, query):
    if not path.startswith("/studio/"):
        return False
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
        if handler.path == "/studio/lab/delete":                                   # xoá replay Lab gần nhất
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

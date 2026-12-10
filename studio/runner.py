"""Single-case asynchronous Joint Lab rollout, isolated from batch replays."""

import json
import math
import os
from pathlib import Path
import threading
import time

import numpy as np

from .. import paths
from ..env import SO101PickPlaceEnv
from .. import config
from ..policies import default_policy
from ..tools.make_replay import Recorder, bowl_geom_list, write_replay
from .scene import check_bowl_capacity, check_bowl_fits, drop_slots, in_workspace, normalize_bowl, normalize_objects
from .store import StudioStore

LAB_SEED = 2147483647


# Nhiều vật: mỗi lượt có thêm bước vì vật ở rìa vùng với tới (sau trục vai, ~103°) cần nhiều bước mang ngang gần 185° sang bát; 500 bước
# của cảnh một vật làm lượt gắp được bóng xa nhất hết giờ khi tay còn cách đích 20° (Lab 4 vật, lượt 7: bước 1987-2486).
MULTI_ATTEMPT_STEPS = 800
MAX_MISSES = 2   # vật hỏng 2 lượt mà tay chưa lần nào giữ được (rìa vùng với tới: IK lệch ~0,5 m) thì thôi, khỏi phí thêm lượt
MAX_TRIES = 3   # mỗi vật được thử tối đa 3 lần (lần đầu + 2 lần dọn lại khi bị chồng, trượt hoặc bị đẩy ra)


def run_all(env, options, target_ids=None):
    """Chạy lần lượt các vật trên một mô phỏng liên tục, mỗi vật thả vào ô riêng, và chấm lại mọi vật ở khung cuối.

    - Ô thả: lòng bát / hộp chia sẵn một ô cho mỗi vật (drop_slots), vật nào cũng thả vào ô còn trống xa trục tay nhất, nên vật sau
      không rơi đè lên vật trước. Một vật thì ô là tâm bát như trước.
    - Dọn bàn: sau mỗi lượt quét lại MỌI vật đã chọn; vật nào chưa nằm yên trong bát mà còn với tới được (chưa thử, bị chồng, trượt hoặc
      bị đẩy ra sau khi đã vào) thì được xếp lượt tiếp, tối đa MAX_TRIES lần mỗi vật. Chưa thử đi trước, rồi tới vật gần tay nhất.
    - Tay không về nghỉ giữa các lượt nếu còn vật để gắp (Recorder.run, has_next_pick)."""
    env.reset(seed=LAB_SEED, options=options)
    objects = [obj for obj in env.lab_objects if target_ids is None or obj["id"] in target_ids]
    frames, outcomes = [], {}
    tries = {obj["id"]: 0 for obj in objects}
    misses = {obj["id"]: 0 for obj in objects}   # số lượt hỏng mà chưa lần nào giữ được vật
    attempts = 0
    start_raised = False
    pan = config.PICK_PAN_XY
    bowl_xy = env.get_bowl_pos()[:2]
    slots = drop_slots(env.bowl_cfg, [obj["size"] for obj in objects]) if env.bowl_cfg else []
    slot_of = {}     # id vật -> ô (dx, dy, cỡ) đã giữ chỗ cho vật đó

    def candidates():
        hand = env.get_ee_pos()
        found = []
        for obj in objects:
            ident = obj["id"]
            if tries[ident] >= MAX_TRIES:
                continue
            env.select_lab_target(obj)
            info = env._get_info()
            if info["success"]:
                continue
            if in_workspace(info["box_pos"][:2]):
                found.append((tries[ident], math.dist(hand, info["box_pos"]), obj))
        return found

    def reserve_slot(obj):
        """Ô của vật này: giữ nguyên nếu đã có, không thì ô trống đủ lớn xa trục tay nhất (vật sau không đè vật trước)."""
        if obj["id"] in slot_of or not slots:
            return slot_of.get(obj["id"], (0.0, 0.0, obj["size"]))
        taken = set(slot_of.values())
        free = [slot for slot in slots if slot not in taken and slot[2] >= obj["size"] - 1e-9] or [slot for slot in slots if slot not in taken]
        slot_of[obj["id"]] = max(free, key=lambda s: math.dist((bowl_xy[0] + s[0], bowl_xy[1] + s[1]), pan)) if free else (0.0, 0.0, obj["size"])
        return slot_of[obj["id"]]

    try:
        while True:
            found = candidates()
            if not found:
                break
            _, _, obj = min(found, key=lambda candidate: candidate[:2])
            ident = obj["id"]
            env.select_lab_target(obj)
            tries[ident] += 1
            attempts += 1
            dx, dy, _ = reserve_slot(obj)
            env.drop_offset = np.array([dx, dy])

            def has_next_pick():
                try:
                    return bool(candidates())
                finally:
                    env.select_lab_target(obj)

            attempt = Recorder(env, default_policy(env)).run(
                LAB_SEED, continue_scene=True, start_raised=start_raised, has_next_pick=has_next_pick,
                max_steps=MULTI_ATTEMPT_STEPS,
            )
            start_raised = attempt["ready_for_next"]
            offset = len(frames) - 1 if frames else 0
            for frame in attempt["frames"][1 if frames else 0:]:
                frames.append(dict(frame, t=offset + frame["t"], target_id=ident, target_index=attempts))
            outcomes[ident] = "placed" if attempt["success"] else "failed"
            if not attempt["success"] and not any(frame["gr"] for frame in attempt["frames"]):
                misses[ident] += 1
                if misses[ident] >= MAX_MISSES:
                    tries[ident] = MAX_TRIES
            if env._grasped:
                # Dừng để lượt kế tiếp không mở hàm khi tay còn giữ vật của lượt trước.
                break
    finally:
        env.drop_offset = np.zeros(2)
    outcomes.update((ident, "unreachable") for ident, n in tries.items() if n == 0)
    placements = []
    for obj in objects:
        env.select_lab_target(obj)
        ident = obj["id"]
        status = outcomes.get(ident, "not_attempted")
        if env._get_info()["success"]:
            status = "placed"
        elif status == "placed":
            status = "displaced"
        placements.append({"id": ident, "status": status})
    if not frames:
        env.select_lab_target(objects[0])
        rec = Recorder(env, default_policy(env))
        frames = [rec.frame(0, 0, 0, 0, env._get_info(), 1.0)]
    return {"seed": LAB_SEED, "bowl": env.get_bowl_pos().tolist(), "bowl_geoms": bowl_geom_list(env), "frames": frames,
            "success": all(result["status"] == "placed" for result in placements),
            "steps": len(frames) - 1, "placements": placements, "mode": "all"}


class LabRun:
    def __init__(self, directory=None):
        self.directory = Path(directory) if directory else paths.STUDIO_DATA
        self.lock = threading.Lock()
        self.state = {"status": "idle"}
        self.store = StudioStore(self.directory)
        try:
            self.saved_pose = json.loads((self.directory / "lab_case.json").read_text(encoding="utf-8"))["pose"]
        except (OSError, ValueError, KeyError):
            self.saved_pose = None

    def snapshot(self):
        with self.lock:
            return dict(self.state)

    def start(self, pose):
        if not isinstance(pose, dict):
            raise ValueError("Cảnh phải là một JSON object")
        keys = ("pan", "lift", "elbow", "wflex", "wroll", "grip", "bx", "by", "byaw", "wx", "wy")
        objects = pose.get("objects")
        target_id = pose.get("target_id")
        target_ids = pose.get("target_ids")
        bowl = pose.get("bowl")
        mode = pose.get("mode", "single")
        if target_ids is not None:
            if (not isinstance(target_ids, list) or not 1 <= len(target_ids) <= 5
                    or any(not isinstance(ident, str) for ident in target_ids)
                    or len(set(target_ids)) != len(target_ids) or objects is None):
                raise ValueError("Chọn từ 1 đến 5 vật cần gắp")
            mode = "all" if len(target_ids) > 1 else "single"
            target_id = target_ids[0]
        if mode not in ("single", "all") or (mode == "all" and objects is None):
            raise ValueError("Chế độ gắp không hợp lệ")
        pose = {key: float(pose[key]) for key in keys}
        if not all(math.isfinite(value) for value in pose.values()):
            raise ValueError("Tọa độ và góc phải là số hữu hạn")
        if any(abs(pose[key]) > 0.45 for key in ("bx", "by", "wx", "wy")):
            raise ValueError("Hộp và bát phải nằm trong hệ tọa độ ±45 cm")
        if objects is not None:
            pose["objects"] = normalize_objects(objects, target_id)
            if target_ids is not None:
                if not set(target_ids).issubset(obj["id"] for obj in pose["objects"]):
                    raise ValueError("Có vật cần gắp không tồn tại")
                pose["target_ids"] = target_ids
            pose["bowl"] = normalize_bowl(bowl)
            check_bowl_fits(pose["objects"], pose["bowl"])
            if mode == "all":
                selected = [obj for obj in pose["objects"] if target_ids is None or obj["id"] in target_ids]
                check_bowl_capacity(selected, pose["bowl"])
            target = next(obj for obj in pose["objects"] if obj["body"] == "box")
            pose.update(target_id=target["id"], bx=target["x"], by=target["y"], byaw=target["yaw"])
        if mode == "all":
            pose["mode"] = mode
        with self.lock:
            if self.state["status"] == "running":
                return dict(self.state)
            self.state = {"status": "running", "run_id": str(time.time_ns())}
            self.saved_pose = pose
            threading.Thread(target=self._run, args=(pose,), daemon=True).start()
            return dict(self.state)

    def _run(self, pose):
        env = None
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            options = {
                "box_xy": [pose["bx"], pose["by"]],
                "bowl_xy": [pose["wx"], pose["wy"]],
                "box_yaw": math.radians(pose["byaw"]),
                "arm_qpos": [math.radians(pose[k]) for k in ("pan", "lift", "elbow", "wflex", "wroll")],
                "gripper_qpos": pose["grip"],
            }
            blocked = None
            if not in_workspace(options["bowl_xy"]):
                blocked = "Bát ngoài vùng thao tác: giữ nguyên cánh tay"
            elif pose.get("mode") != "all" and not in_workspace(options["box_xy"]):
                blocked = "Vật cần gắp ngoài vùng thao tác: giữ nguyên cánh tay"
            if blocked:
                options.update(blocked_reason=blocked, skip_settle=True)
            case = {"name": "lab", "seed": LAB_SEED, "pose": pose, "options": options}
            case_path = self.directory / "lab_case.json"
            case_tmp = case_path.with_suffix(".tmp")
            case_tmp.write_text(json.dumps(case, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(case_tmp, case_path)
            env = SO101PickPlaceEnv(render_images=False, end_on_success=False,
                                    lab_objects=pose.get("objects"), target_id=pose.get("target_id"),
                                    lab_bowl=pose.get("bowl"))
            all_objects = pose.get("mode") == "all"
            target_ids = pose.get("target_ids")
            episode = run_all(env, options, target_ids) if all_objects and not blocked else Recorder(env, default_policy(env)).run(LAB_SEED, options=options)
            episode.update(name="lab", group="mixed", tags=["LAB · lần chạy mới nhất"])
            totals = {}
            if all_objects:
                if blocked:
                    episode.update(mode="all", placements=[{"id": obj["id"], "status": "not_attempted"}
                                                           for obj in env.lab_objects if target_ids is None or obj["id"] in target_ids])
                placed = sum(result["status"] == "placed" for result in episode["placements"])
                total = len(episode["placements"])
                totals = {"placed": placed, "total": total}
                episode["tags"].append(f"Gắp nhiều vật · {placed}/{total} vật đã chọn trong bát")
            episode["initial_options"] = options
            out = self.directory / "replay_lab.html"
            temporary = out.with_suffix(".tmp")
            payload = write_replay(env, [episode], str(temporary), config.DEFAULT_POLICY)
            data_path = self.directory / "replay_lab.json"
            data_tmp = data_path.with_suffix(".json.tmp")
            data_tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            os.replace(data_tmp, data_path)
            os.replace(temporary, out)
            with self.lock:
                self.state.update(status="done", success=episode["success"], steps=episode["steps"],
                                  blocked_reason=blocked,
                                  replay="/replay-lab?run=" + self.state["run_id"], **totals)
        except Exception as exc:
            with self.lock:
                self.state.update(status="error", error=f"{type(exc).__name__}: {exc}")
        finally:
            if env is not None:
                env.close()

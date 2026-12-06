"""Ghi demo cảnh HAI vật cùng loại gây nhầm cho SmolVLA: cùng hình khác màu, hoặc khác hình cùng màu. Chỉ giữ ván thành công.

Mỗi bố cục (seed) ghi HAI ván từ cùng một cảnh (gắp từng vật theo lệnh chữ). Giữ ván khi đúng vật được yêu cầu được kẹp thật, nâng >= 2 cm,
rồi vào bát, và vật còn lại không vào bát (cùng luật với record_four_objects, chống ván kiểu 8047).
Vị trí hai vật lấy từ hai ô đầu của bố cục bốn vật (`four_objects.layout_for_seed`): trong 35 cm quanh trục khớp 1, cách nhau >= 12 cm.

    python -m sim_engine.learning.record_pair_objects --mode same_shape --layouts 12 --seed-start 9000 --seed-step 4 --root D:/vla/zone_pilot/sv_pair_same_shape_p0 --repo-id local/sv_pair_same_shape_p0

--mode same_shape: bố cục chẵn = hai hộp (đỏ + xanh), lẻ = hai bóng (đỏ + xanh).
--mode same_color: bố cục chẵn = hộp đỏ + bóng đỏ, lẻ = hộp xanh + bóng xanh.
"""

import argparse
import contextlib
import io
import json
import time
from pathlib import Path

from .. import config
from ..env import SO101PickPlaceEnv
from ..policies import default_policy
from ..renderer import OffscreenRenderer
from . import four_objects, sim_setup, two_objects
from .record_four_objects import MIN_LIFT_M


def pair_ids(mode, seed):
    odd = int(seed) % 2
    if mode == "same_shape":
        return ("red_box", "green_box") if not odd else ("red_ball", "green_ball")
    return ("red_box", "red_ball") if not odd else ("green_box", "green_ball")


def make_env(layout, ids, target, images=True):
    objects = [{"id": i, "type": "box" if i.endswith("box") else "sphere", "x": layout[i][0], "y": layout[i][1], "yaw": 0,
                "size": four_objects.SIZE, "color": four_objects.COLORS[i.split("_")[0]]} for i in ids]
    env = SO101PickPlaceEnv(render_images=False, end_on_success=False, lab_objects=objects, target_id=target)
    env._lr_renderer = OffscreenRenderer(env.model, sim_setup.IMAGE_W, sim_setup.IMAGE_H) if images else None
    env._renderer = env._lr_renderer
    return env, {"bowl_xy": layout["bowl"]}


def run_episode(layout, ids, target, cameras):
    task = four_objects.COMMANDS[target]
    env, options = make_env(layout, ids, target, images=bool(cameras))
    policy = default_policy(env)
    obs, _ = env.reset(seed=0, options=options)
    policy.reset()
    z0 = float(env.get_box_pos()[2])
    frames, info, grasp_steps, max_lift = [], {}, 0, 0.0
    for _ in range(config.MAX_EPISODE_STEPS):
        with contextlib.redirect_stdout(io.StringIO()):
            action = policy.select_action({"state": obs["state"], "images": {}, "task": task})
        frames.append(sim_setup.to_frame(env, obs, action, task, cameras))
        obs, _, _, truncated, info = env.step(action)
        if env._grasped:
            grasp_steps += 1
            max_lift = max(max_lift, float(env.get_box_pos()[2]) - z0)
        if truncated or policy._phase > 10:
            break
    _, info, _ = env.settle(action, info)
    inside = two_objects.in_bowl(env)
    env.close()
    wrong = [i for i, v in inside.items() if v and i != target]
    lifted = grasp_steps > 0 and max_lift >= MIN_LIFT_M
    detail = {"in_bowl": bool(info.get("success")), "wrong_in_bowl": wrong, "grasp_steps": grasp_steps, "max_lift_mm": round(max_lift * 1000, 1)}
    return bool(info.get("success")) and not wrong and lifted, frames, detail


def main():
    parser = argparse.ArgumentParser(description="Ghi LeRobotDataset cảnh hai vật dễ nhầm (cùng hình khác màu / khác hình cùng màu)")
    parser.add_argument("--mode", choices=["same_shape", "same_color"], required=True)
    parser.add_argument("--layouts", type=int, default=12)
    parser.add_argument("--seed-start", type=int, default=9000)
    parser.add_argument("--seed-step", type=int, default=1)
    parser.add_argument("--root", required=True)
    parser.add_argument("--repo-id", default="local/so101_pair")
    parser.add_argument("--cameras", default="rear,wrist")
    args = parser.parse_args()
    cameras = tuple(c for c in args.cameras.split(",") if c)

    from lerobot.datasets.lerobot_dataset import LeRobotDataset
    ds = LeRobotDataset.create(args.repo_id, sim_setup.FPS, sim_setup.features(cameras), root=args.root,
                               robot_type="so101_follower", use_videos=bool(cameras), streaming_encoding=bool(cameras),
                               encoder_queue_maxsize=sim_setup.ENCODER_QUEUE)
    log, t0 = {"kept": [], "failed": []}, time.time()
    try:
        for k in range(args.layouts):
            seed = args.seed_start + k * args.seed_step
            layout = four_objects.layout_for_seed(seed)
            ids = pair_ids(args.mode, seed)
            for target in ids:
                ok, frames, detail = run_episode(layout, ids, target, cameras)
                if ok:
                    for frame in frames:
                        ds.add_frame(frame)
                    ds.save_episode()
                    log["kept"].append({"seed": seed, "command": target, "others": [i for i in ids if i != target], "frames": len(frames), **detail})
                else:
                    log["failed"].append({"seed": seed, "command": target, **detail})
                print(f"bố cục {seed} · {'+'.join(ids)} · lệnh {target}: {'giữ' if ok else 'HỎNG, bỏ'} ({len(frames)} khung, kẹp {detail['grasp_steps']} bước, "
                      f"nâng {detail['max_lift_mm']} mm) | giữ {len(log['kept'])}, bỏ {len(log['failed'])}, {time.time() - t0:.0f} s", flush=True)
    finally:
        ds.finalize()
        log.update(mode=args.mode, cameras=list(cameras), seed_start=args.seed_start, seed_step=args.seed_step, seconds=round(time.time() - t0))
        (Path(args.root) / "record_log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
    print(f"Xong: {len(log['kept'])} ván, {sum(k['frames'] for k in log['kept'])} khung hình -> {args.root}")


if __name__ == "__main__":
    main()

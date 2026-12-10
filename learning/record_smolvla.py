"""Ghi demo SmolVLA: ba hộp vuông đỏ / xanh lá / cam (+ vật xám gây nhiễu ~30% bố cục), đích là hộp xám. Chỉ giữ ván thành công.

Mỗi bố cục (chỉ số) ghi BA ván từ cùng một cảnh, mỗi ván một màu đích. Giữ ván khi đúng hộp được yêu cầu được kẹp thật, nâng >= MIN_LIFT_M,
vào hộp xám, và không vật nào khác vào hộp xám. Cảnh theo `smolvla_scene.layout_for_index`.

    python -m sim_engine.learning.record_smolvla --start 0 --count 120 --root D:/vla/datasets/smolvla_tray_v1
Chạy song song: phần k/n dùng `--start k --step n`, mỗi phần một --root rồi gộp bằng merge_datasets.py (record_log.json của từng phần giữ nguyên).
"""

import argparse
import contextlib
import io
import json
import time
from pathlib import Path

from .. import config
from ..policies import default_policy
from . import sim_setup, smolvla_scene, two_objects
from .record_four_objects import MIN_LIFT_M


def run_episode(layout, target, cameras):
    """Thầy lái một ván có ảnh. Trả (giữ ván?, khung hình, chi tiết)."""
    task = smolvla_scene.COMMANDS[target]
    env, options = smolvla_scene.make_env(layout, target, images=bool(cameras))
    policy = default_policy(env)
    obs, _ = env.reset(seed=0, options=options)
    policy.reset()
    start = two_objects.positions(env)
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
    end = two_objects.positions(env)
    env.close()
    wrong = [i for i, v in inside.items() if v and i != target]
    moved = {i: round(float(((end[i][:2] - start[i][:2]) ** 2).sum() ** 0.5) * 100, 1) for i in end if i != target}   # cm, vật nhiễu bị đẩy
    lifted = grasp_steps > 0 and max_lift >= MIN_LIFT_M
    detail = {"in_tray": bool(info.get("success")), "wrong_in_tray": wrong, "grasp_steps": grasp_steps,
              "max_lift_mm": round(max_lift * 1000, 1), "distractor_moved_cm": moved}
    return bool(info.get("success")) and not wrong and lifted, frames, detail


def main():
    parser = argparse.ArgumentParser(description="Ghi LeRobotDataset SmolVLA (3 hộp màu, đích hộp xám), mỗi bố cục ba lệnh")
    parser.add_argument("--start", type=int, default=0, help="chỉ số bố cục đầu")
    parser.add_argument("--count", type=int, default=120, help="số bố cục của phần này")
    parser.add_argument("--step", type=int, default=1, help="bước giữa hai chỉ số (chạy song song: phần k dùng --start k --step n)")
    parser.add_argument("--root", required=True)
    parser.add_argument("--repo-id", default="local/smolvla_tray")
    parser.add_argument("--cameras", default="front,wrist")
    args = parser.parse_args()
    cameras = tuple(c for c in args.cameras.split(",") if c)

    from lerobot.datasets.lerobot_dataset import LeRobotDataset
    ds = LeRobotDataset.create(args.repo_id, sim_setup.FPS, sim_setup.features(cameras), root=args.root,
                               robot_type="so101_follower", use_videos=bool(cameras), streaming_encoding=bool(cameras),
                               encoder_queue_maxsize=sim_setup.ENCODER_QUEUE)
    log, t0 = {"kept": [], "failed": []}, time.time()
    try:
        for k in range(args.count):
            index = args.start + k * args.step
            layout = smolvla_scene.layout_for_index(index)
            for target in smolvla_scene.TARGETS:
                ok, frames, detail = run_episode(layout, target, cameras)
                entry = {"seed": layout["seed"], "index": index, "command": target, **detail}
                if ok:
                    for frame in frames:
                        ds.add_frame(frame)
                    ds.save_episode()
                    log["kept"].append({**entry, "frames": len(frames), "layout": layout["objects"]})
                else:
                    log["failed"].append({**entry, "layout": layout["objects"]})
                print(f"bố cục {index} · {target}: {'giữ' if ok else 'HỎNG, bỏ'} ({len(frames)} khung, kẹp {detail['grasp_steps']} bước, "
                      f"nâng {detail['max_lift_mm']} mm) | giữ {len(log['kept'])}, bỏ {len(log['failed'])}, {time.time() - t0:.0f} s", flush=True)
    finally:
        ds.finalize()
        log.update(cameras=list(cameras), start=args.start, count=args.count, step=args.step, seconds=round(time.time() - t0))
        (Path(args.root) / "record_log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
    print(f"Xong: {len(log['kept'])} ván, {sum(k['frames'] for k in log['kept'])} khung hình -> {args.root}")


if __name__ == "__main__":
    main()

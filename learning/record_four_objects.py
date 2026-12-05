"""Ghi demo cảnh BỐN vật (hộp đỏ, bóng đỏ, hộp xanh lá, bóng xanh lá) cho SmolVLA học phân biệt vật theo màu và hình trong lệnh chữ. Chỉ giữ ván thành công.

Mỗi bố cục (seed) ghi BỐN ván từ cùng một cảnh: gắp hộp đỏ, bóng đỏ, hộp xanh lá, bóng xanh lá. Thành công khi đúng vật được yêu cầu vào bát và không vật nào khác vào bát.
Bố cục theo `four_objects.layout_for_seed`. Cách chạy giống `record_two_objects.py` (seed bắt đầu từ 8000):

    python -m sim_engine.learning.record_four_objects --layouts 20 --seed-start 8000 --seed-step 10 --root D:/vla/cam_b/datasets_local/so101_four_p0 --repo-id local/so101_four_p0 --cameras rear,wrist
"""

import argparse
import contextlib
import io
import json
import time
from pathlib import Path

from .. import config
from ..policies import default_policy
from . import four_objects, sim_setup, two_objects

TRAIN_LAYOUT_SEED_START = 8000


def run_episode(layout, target, cameras):
    """Thầy lái một ván có ảnh. Trả (thành công đúng vật?, khung hình)."""
    task = four_objects.COMMANDS[target]
    env, options = four_objects.make_env(layout, target, images=bool(cameras))
    policy = default_policy(env)
    obs, _ = env.reset(seed=0, options=options)
    policy.reset()
    frames, info = [], {}
    for _ in range(config.MAX_EPISODE_STEPS):
        with contextlib.redirect_stdout(io.StringIO()):
            action = policy.select_action({"state": obs["state"], "images": {}, "task": task})
        frames.append(sim_setup.to_frame(env, obs, action, task, cameras))
        obs, _, _, truncated, info = env.step(action)
        if truncated or policy._phase > 10:
            break
    _, info, _ = env.settle(action, info)
    inside = two_objects.in_bowl(env)
    env.close()
    wrong = [i for i, v in inside.items() if v and i != target]
    return bool(info.get("success")) and not wrong, frames


def main():
    parser = argparse.ArgumentParser(description="Ghi LeRobotDataset cảnh bốn vật (hộp / bóng x đỏ / xanh lá), mỗi bố cục bốn lệnh")
    parser.add_argument("--layouts", type=int, default=25, help="số bố cục (mỗi bố cục tối đa 4 ván)")
    parser.add_argument("--seed-start", type=int, default=TRAIN_LAYOUT_SEED_START)
    parser.add_argument("--seed-step", type=int, default=1)
    parser.add_argument("--root", required=True)
    parser.add_argument("--repo-id", default="local/so101_four")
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
            for target in four_objects.IDS:
                ok, frames = run_episode(layout, target, cameras)
                if ok:
                    for frame in frames:
                        ds.add_frame(frame)
                    ds.save_episode()
                    log["kept"].append({"seed": seed, "command": target, "frames": len(frames)})
                else:
                    log["failed"].append({"seed": seed, "command": target})
                print(f"bố cục {seed} · lệnh {target}: {'giữ' if ok else 'HỎNG, bỏ'} ({len(frames)} khung) | "
                      f"giữ {len(log['kept'])}, bỏ {len(log['failed'])}, {time.time() - t0:.0f} s", flush=True)
    finally:
        ds.finalize()
        log.update(cameras=list(cameras), seed_start=args.seed_start, seed_step=args.seed_step, seconds=round(time.time() - t0))
        (Path(args.root) / "record_log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
    print(f"Xong: {len(log['kept'])} ván, {sum(k['frames'] for k in log['kept'])} khung hình -> {args.root}")


if __name__ == "__main__":
    main()

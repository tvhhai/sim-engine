"""Ghi demo cảnh hai vật (hộp + bóng) cho SmolVLA học làm theo lệnh chữ. Chỉ giữ ván thành công.

Mỗi bố cục (seed) ghi HAI ván từ cùng một cảnh: lệnh "gắp hộp" rồi lệnh "gắp bóng". Thầy viết tay lái; thành công khi đúng vật được yêu cầu
vào bát và vật kia không vào bát. Bố cục theo `two_objects.layout_for_seed` (hộp ở ô của seed, bóng cách hộp >= 12 cm, cả hai trong 35 cm).

    python -m sim_engine.learning.record_two_objects --layouts 25 --root D:/vla/datasets/so101_two_rearwrist \
        --repo-id local/so101_two_rearwrist --cameras rear,wrist

Seed bố cục bắt đầu từ 8000 (không trùng seed train một vật 3000+, DAgger 6000+, chấm 0-2999). Bố cục chấm sau này dùng seed riêng (xem
`two_objects --seeds`), không dùng lại seed ở đây.
"""

import argparse
import contextlib
import io
import json
import time
from pathlib import Path

from .. import config
from ..policies import default_policy
from . import sim_setup, two_objects

TRAIN_LAYOUT_SEED_START = 8000


def run_episode(layout, target, cameras):
    """Thầy lái một ván có ảnh. Trả (thành công đúng vật?, khung hình)."""
    task = two_objects.COMMANDS[target]
    env, options = two_objects.make_env(layout, target, images=bool(cameras))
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
    other = "ball" if target == "box" else "box"
    return bool(info.get("success")) and not inside[other], frames


def main():
    parser = argparse.ArgumentParser(description="Ghi LeRobotDataset cảnh hai vật (hộp + bóng), mỗi bố cục hai lệnh")
    parser.add_argument("--layouts", type=int, default=25, help="số bố cục (mỗi bố cục tối đa 2 ván)")
    parser.add_argument("--seed-start", type=int, default=TRAIN_LAYOUT_SEED_START)
    parser.add_argument("--seed-step", type=int, default=1)
    parser.add_argument("--root", required=True)
    parser.add_argument("--repo-id", default="local/so101_two")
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
            layout = two_objects.layout_for_seed(seed)
            for target in ("box", "ball"):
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

"""Thu thử các lần SmolVLA đẩy lệch vật, giữ đoạn thầy gắp tại vị trí mới."""
import argparse
import json
import time
from pathlib import Path

from . import dagger, sim_setup


def main():
    import torch
    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkpoint", required=True)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--extend", action="store_true", help="Thu thêm 8 hộp và 24 bóng trên hai dải seed riêng")
    args = p.parse_args()
    torch.set_num_threads(3)
    member = dagger.load_policy(args.checkpoint, "cuda", 10)
    cameras, state = dagger.camera_spec(member)
    if set(cameras) != {"rear", "wrist"}:
        raise ValueError(cameras)
    ds = LeRobotDataset.create("local/smol10k_recovery", sim_setup.FPS, sim_setup.features(cameras, state),
                               root=args.root, robot_type="so101_follower", use_videos=True,
                               streaming_encoding=True, encoder_queue_maxsize=sim_setup.ENCODER_QUEUE)
    rows, started = [], time.monotonic()
    kept = dict(box=0, sphere=0)
    tried = dict(box=0, sphere=0)
    try:
        stages = [({"box": 8, "sphere": 24}, 160)] if args.extend else [
            ({"box": 3, "sphere": 3}, 24), ({"box": 8, "sphere": 8}, 56)]
        for goals, limit in stages:
            for attempt in range(limit):
                for kind, base in [("box", 141000), ("sphere", 142000)]:
                    if kept[kind] >= goals[kind] or attempt < tried[kind]:
                        continue
                    seed = base + attempt + (10000 if args.extend else 0)
                    tried[kind] += 1
                    audit = dict(seed=seed, kind=kind)
                    result, step, frames = dagger.run_episode(seed, [member], "cuda", kind, .04,
                        sim_setup.TASKS[kind].format(color="red"), 0, "displaced", audit=audit)
                    if result == "teacher_ok" and audit["old_error_mm"] - audit["new_error_mm"] >= 3:
                        for frame in frames:
                            ds.add_frame(frame)
                        ds.save_episode()
                        audit["episode"] = sum(kept.values())
                        kept[kind] += 1
                    audit.update(result=result, ai_steps=step, frames=len(frames))
                    del frames
                    rows.append(audit)
                    tmp = args.root / "pilot_log.tmp"
                    tmp.write_text(json.dumps(rows, indent=1), encoding="utf8")
                    tmp.replace(args.root / "pilot_log.json")
                    print(seed, result, audit.get("shift_mm"), kept, f"{time.monotonic()-started:.0f}s", flush=True)
                if kept == goals:
                    break
            if kept != goals:
                break
    finally:
        ds.finalize()
    print("Đã thu", kept, "số seed thử", tried)


if __name__ == "__main__":
    main()

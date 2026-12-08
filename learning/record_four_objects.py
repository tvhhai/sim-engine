"""Ghi demo cảnh BỐN vật (hộp đỏ, bóng đỏ, hộp xanh lá, bóng xanh lá) cho SmolVLA học phân biệt vật theo màu và hình trong lệnh chữ. Chỉ giữ ván thành công.

Mỗi bố cục (seed) ghi BỐN ván từ cùng một cảnh: gắp hộp đỏ, bóng đỏ, hộp xanh lá, bóng xanh lá. Giữ ván khi đúng vật được yêu cầu
được kẹp thật, nâng >= 2 cm, rồi vào bát, và không vật nào khác vào bát (xem MIN_LIFT_M).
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
MIN_LIFT_M = 0.02   # vật mục tiêu phải được KẸP THẬT (hai má cùng chạm) và NÂNG ít nhất 2 cm khi đang kẹp thì ván mới được giữ.
                    # Lý do: "vật đúng trong bát" một mình bỏ lọt ván 8047 red_box (bộ so101_four_rearwrist, episode 576): hộp nằm sát
                    # bát, tự trượt vào ở bước 7, thầy không kẹp lần nào mà ván vẫn được giữ -> demo dạy sai. Đo thầy trên 17 bố cục
                    # train (8047 + 8000..8195 bước 13, 68 ván): 64 ván giữ còn lại đều kẹp thật, nâng tối thiểu 49,6 mm (trung vị
                    # 68,6 mm); ván 8047 red_box nâng 0 mm. Ngưỡng 20 mm cách xa cả hai phía, khớp mốc "nâng >= 2 cm" của bộ chấm.


def run_episode(layout, target, cameras, env_state=False):
    """Thầy lái một ván có ảnh. Trả (giữ ván?, khung hình, chi tiết).

    Giữ khi: đúng vật vào bát, không vật khác vào bát, VÀ vật đó đã được kẹp thật rồi nâng >= MIN_LIFT_M trong lúc kẹp
    (kẹp -> nâng -> vào bát). env._grasped và env.get_box_pos() theo vật mục tiêu vì make_env đặt target_id."""
    task = four_objects.COMMANDS[target]
    env, options = four_objects.make_env(layout, target, images=bool(cameras))
    policy = default_policy(env)
    obs, _ = env.reset(seed=0, options=options)
    policy.reset()
    z0 = float(env.get_box_pos()[2])
    frames, info, grasp_steps, max_lift = [], {}, 0, 0.0
    for _ in range(config.MAX_EPISODE_STEPS):
        with contextlib.redirect_stdout(io.StringIO()):
            action = policy.select_action({"state": obs["state"], "images": {}, "task": task})
        frames.append(sim_setup.to_frame(env, obs, action, task, cameras, env_state))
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
    parser = argparse.ArgumentParser(description="Ghi LeRobotDataset cảnh bốn vật (hộp / bóng x đỏ / xanh lá), mỗi bố cục bốn lệnh")
    parser.add_argument("--layouts", type=int, default=25, help="số bố cục (mỗi bố cục tối đa 4 ván)")
    parser.add_argument("--seed-start", type=int, default=TRAIN_LAYOUT_SEED_START)
    parser.add_argument("--seed-step", type=int, default=1)
    parser.add_argument("--root", required=True)
    parser.add_argument("--repo-id", default="local/so101_four")
    parser.add_argument("--cameras", default="rear,wrist")
    parser.add_argument("--env-state", action="store_true",
                        help="ghi thêm observation.environment_state = toạ độ thật của VẬT MỤC TIÊU và bát (thí nghiệm ACT có điều kiện theo mục tiêu)")
    args = parser.parse_args()
    cameras = tuple(c for c in args.cameras.split(",") if c)

    from lerobot.datasets.lerobot_dataset import LeRobotDataset
    ds = LeRobotDataset.create(args.repo_id, sim_setup.FPS, sim_setup.features(cameras, args.env_state), root=args.root,
                               robot_type="so101_follower", use_videos=bool(cameras), streaming_encoding=bool(cameras),
                               encoder_queue_maxsize=sim_setup.ENCODER_QUEUE)
    log, t0 = {"kept": [], "failed": []}, time.time()
    try:
        for k in range(args.layouts):
            seed = args.seed_start + k * args.seed_step
            layout = four_objects.layout_for_seed(seed)
            for target in four_objects.IDS:
                ok, frames, detail = run_episode(layout, target, cameras, args.env_state)
                if ok:
                    for frame in frames:
                        ds.add_frame(frame)
                    ds.save_episode()
                    log["kept"].append({"seed": seed, "command": target, "frames": len(frames), **detail})
                else:
                    log["failed"].append({"seed": seed, "command": target, **detail})
                print(f"bố cục {seed} · lệnh {target}: {'giữ' if ok else 'HỎNG, bỏ'} ({len(frames)} khung, kẹp {detail['grasp_steps']} bước, "
                      f"nâng {detail['max_lift_mm']} mm) | "
                      f"giữ {len(log['kept'])}, bỏ {len(log['failed'])}, {time.time() - t0:.0f} s", flush=True)
    finally:
        ds.finalize()
        log.update(cameras=list(cameras), env_state=args.env_state, seed_start=args.seed_start, seed_step=args.seed_step, seconds=round(time.time() - t0))
        (Path(args.root) / "record_log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
    print(f"Xong: {len(log['kept'])} ván, {sum(k['frames'] for k in log['kept'])} khung hình -> {args.root}")


if __name__ == "__main__":
    main()

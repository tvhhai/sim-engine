"""Chấm SmolVLA trên cảnh HAI vật dễ nhầm: cùng hình khác màu (same_shape) hoặc khác hình cùng màu (same_color).

Cùng bố cục với bộ demo `record_pair_objects` (hai ô đầu của `four_objects.layout_for_seed`), nhưng dùng seed khác bộ train (train 9000-9039):
cùng một ảnh đầu, chỉ đổi chữ trong lệnh là phải đổi mục tiêu. Mỗi bố cục chạy hai lượt (mỗi vật một lệnh), reset về cùng cảnh.
Đạt khi ĐÚNG vật được yêu cầu nằm trong bát và vật kia KHÔNG vào bát; ghi thêm vật tay chọn (gần đầu kẹp nhất lúc khép đầu tiên) và ván có nâng thật không.

    python -m sim_engine.learning.eval_pair_objects --policy <pretrained_model> --mode same_shape --seeds 12000,12001 --n-action-steps 10 --out kq.json
--mode same_shape: bố cục chẵn = hộp đỏ + hộp xanh, lẻ = bóng đỏ + bóng xanh. --mode same_color: chẵn = hộp đỏ + bóng đỏ, lẻ = hộp xanh + bóng xanh.
--shard k/N: chỉ chạy bố cục thứ k, k+N, ... để chia nhiều tiến trình rồi gộp bằng `merge_eval`-kiểu nối `rows`.
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np

from .. import config
from ..env import SO101PickPlaceEnv
from ..renderer import OffscreenRenderer
from . import four_objects, sim_setup, two_objects as T

MIN_LIFT_M = 0.02          # cùng ngưỡng nâng thật của lúc ghi demo (chống ván kiểu 8047: "thành công" mà không kẹp / nâng)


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


def run_episode(layout, ids, target, step_fn, max_steps):
    env, options = make_env(layout, ids, target, images=step_fn.needs_images)
    obs, info = env.reset(seed=0, options=options)
    z0, chosen, grasp_steps, max_lift = float(env.get_box_pos()[2]), None, 0, 0.0
    for t in range(max_steps):
        action = step_fn(env, obs)
        if chosen is None and action[5] < 0:
            ee, pos = info["ee_pos"], T.positions(env)
            chosen = min(pos, key=lambda i: float(np.linalg.norm(pos[i][:2] - ee[:2])))
        obs, _, _, truncated, info = env.step(action)
        if env._grasped:
            grasp_steps += 1
            max_lift = max(max_lift, float(env.get_box_pos()[2]) - z0)
        if info["success"] or truncated:
            break
    inside = T.in_bowl(env)
    env.close()
    wrong = [i for i, v in inside.items() if v and i != target]
    return {"command": target, "ok": bool(info["success"]) and not wrong, "steps": t + 1, "chosen": chosen,
            "correct_choice": None if chosen is None else chosen == target, "wrong_in_bowl": wrong, "target_in_bowl": inside[target],
            "grasp_steps": grasp_steps, "max_lift_mm": round(max_lift * 1000, 1), "lifted": grasp_steps > 0 and max_lift >= MIN_LIFT_M}


def main():
    parser = argparse.ArgumentParser(description="Chấm SmolVLA trên cảnh hai vật dễ nhầm (cùng hình khác màu / khác hình cùng màu)")
    parser.add_argument("--policy", required=True)
    parser.add_argument("--mode", choices=["same_shape", "same_color"], required=True)
    parser.add_argument("--seeds", required=True, help="seed bố cục, vd 12000,12001 (khác seed train 9000-9039)")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--n-action-steps", type=int, default=None)
    parser.add_argument("--max-steps", type=int, default=400)
    parser.add_argument("--shard", default=None, help="k/N")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    seeds = [int(s) for s in args.seeds.split(",")]
    if args.shard:
        k, n = (int(v) for v in args.shard.split("/"))
        seeds = seeds[k::n]
    fn = T.policy_step_fn(args.policy, args.device, args.n_action_steps)
    rows, t0 = [], time.time()
    for seed in seeds:
        layout, ids = four_objects.layout_for_seed(seed), pair_ids(args.mode, seed)
        for target in ids:
            fn.command = four_objects.COMMANDS[target]
            fn.reset(seed)
            row = dict(seed=seed, mode=args.mode, ids=list(ids), **run_episode(layout, ids, target, fn, args.max_steps))
            rows.append(row)
            print(f"bố cục {seed} · {'+'.join(ids)} · lệnh {target}: {'ĐẠT' if row['ok'] else 'HỎNG'} | tay chọn {row['chosen']} | "
                  f"vật kia vào bát: {row['wrong_in_bowl']} | nâng {row['max_lift_mm']} mm | {len(rows)} lượt, {time.time() - t0:.0f} s", flush=True)
    print(f"đạt {sum(r['ok'] for r in rows)}/{len(rows)}; chọn đúng vật {sum(bool(r['correct_choice']) for r in rows)}/{len(rows)}")
    if args.out:
        Path(args.out).write_text(json.dumps({"rows": rows}, ensure_ascii=False, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    main()

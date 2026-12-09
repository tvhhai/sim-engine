"""Cảnh BỐN vật (hộp đỏ, bóng đỏ, hộp xanh lá, bóng xanh lá) để kiểm robot phân biệt vật theo MÀU và HÌNH trong lệnh chữ.

Một bố cục = vị trí bốn vật và bát. Cùng một bố cục chạy bốn lượt, reset về cùng trạng thái đầu: "gắp hộp đỏ", "gắp bóng đỏ", "gắp hộp xanh lá", "gắp bóng xanh lá".
Cùng một ảnh đầu, chỉ đổi chữ (đỏ <-> xanh lá, hộp <-> bóng) là tay phải đổi mục tiêu. Bộ chấm theo ID vật: đạt khi ĐÚNG vật được yêu cầu nằm trong bát và
KHÔNG vật nào khác vào bát; ghi thêm vật tay chọn (gần đầu kẹp nhất lúc khép đầu tiên).

Màu thứ hai là XANH LÁ, không phải xanh dương: bát màu xanh dương (#3366d9), vật xanh dương vào bát sẽ khó thấy. Muốn đổi tên màu trong câu lệnh thì sửa `COLORS`.
Mở rộng của `two_objects.py` (giữ nguyên bản hai vật); dùng chung `positions`, `in_bowl`, `policy_step_fn`, `teacher_step_fn`.

    python -m sim_engine.learning.four_objects --teacher --seeds 8000,8001            # thầy viết tay: kiểm cảnh và bộ chấm
    python -m sim_engine.learning.four_objects --policy <pretrained_model> --seeds 9000,9001
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np

from .. import box_sampling, config
from ..env import SO101PickPlaceEnv
from ..renderer import OffscreenRenderer
from . import sim_setup, two_objects as T

SIZE = T.SIZE
MIN_SEPARATION = T.MIN_SEPARATION
COLORS = {"red": "#e5484d", "green": "#2ea043"}           # tên trong câu lệnh -> màu hiển thị
SHAPES = ("box", "ball")
IDS = tuple(f"{c}_{s}" for c in COLORS for s in SHAPES)   # red_box, red_ball, green_box, green_ball
COMMANDS = {i: f"Pick up the {i.split('_')[0]} {i.split('_')[1]} and place it in the bowl" for i in IDS}


def layout_for_seed(seed, max_r=0.35):
    """Bố cục theo seed: bốn vị trí trong max_r quanh trục khớp 1, cách nhau >= MIN_SEPARATION và cách bát >= BOX_BOWL_CLEARANCE;
    bốn ID được gán vào bốn vị trí theo hoán vị lấy từ chính seed. Cùng seed luôn ra cùng bố cục."""
    bowl = tuple(float(v) for v in config.BOWL_DEFAULT_POS[:2])
    r_of = lambda p: math.hypot(p[0] - config.PICK_PAN_XY[0], p[1] - config.PICK_PAN_XY[1])
    spots = []
    for k in range(600):
        p = box_sampling.box_xy_for_seed(int(seed) * 7 + 3000 + k)
        if r_of(p) > max_r or math.dist(p, bowl) < config.BOX_BOWL_CLEARANCE:
            continue
        if all(math.dist(p, q) >= MIN_SEPARATION for q in spots):
            spots.append(p)
        if len(spots) == 4:
            break
    if len(spots) < 4:
        raise ValueError(f"seed {seed}: không tìm đủ 4 vị trí hợp lệ")
    order = np.random.default_rng(int(seed)).permutation(4)
    return {"bowl": bowl, **{IDS[i]: spots[order[i]] for i in range(4)}}


def make_env(layout, target, images=True):
    """Env bốn vật; `target` là ID vật cần gắp. Trả (env, options cho reset)."""
    objects = [{"id": i, "type": "box" if i.endswith("box") else "sphere", "x": layout[i][0], "y": layout[i][1], "yaw": 0, "size": SIZE,
                "color": COLORS[i.split("_")[0]]} for i in IDS]
    env = SO101PickPlaceEnv(render_images=False, end_on_success=False, lab_objects=objects, target_id=target)
    env._lr_renderer = OffscreenRenderer(env.model, sim_setup.IMAGE_W, sim_setup.IMAGE_H) if images else None
    env._renderer = env._lr_renderer
    return env, {"bowl_xy": layout["bowl"]}


def run_episode(layout, target, step_fn, max_steps=config.MAX_EPISODE_STEPS):
    """Một lượt: step_fn(env, obs) -> action 7 số. Trả dict kết quả đã chấm theo ID vật."""
    env, options = make_env(layout, target, images=step_fn.needs_images)
    obs, info = env.reset(seed=0, options=options)
    chosen = None
    for t in range(max_steps):
        action = step_fn(env, obs)
        if chosen is None and action[5] < 0:
            ee, pos = info["ee_pos"], T.positions(env)
            chosen = min(pos, key=lambda i: float(np.linalg.norm(pos[i][:2] - ee[:2])))
        obs, _, _, truncated, info = env.step(action)
        if info["success"] or truncated:
            break
    inside = T.in_bowl(env)
    env.close()
    wrong = [i for i, v in inside.items() if v and i != target]
    return {"layout_target": target, "ok": bool(info["success"]) and not wrong, "steps": t + 1, "chosen": chosen,
            "correct_choice": None if chosen is None else chosen == target, "wrong_in_bowl": wrong, "target_in_bowl": inside[target]}


def main():
    parser = argparse.ArgumentParser(description="Kiểm robot làm theo lệnh (màu + hình) trên cảnh bốn vật")
    parser.add_argument("--teacher", action="store_true")
    parser.add_argument("--policy")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--n-action-steps", type=int, default=None)
    parser.add_argument("--seeds", required=True, help="seed bố cục, vd 8000,8001")
    parser.add_argument("--out", default=None)
    parser.add_argument("--env-state-source", choices=("true", "cam"), default="true",
                        help="ACT có environment_state: toạ độ thật của mô phỏng (true) hoặc toạ độ đo từ ảnh rear góc B bằng HSV (cam, quét một lần ở đầu ván)")
    parser.add_argument("--paired-noise", action="store_true", help="dùng cùng chuỗi nhiễu cho bốn lệnh của mỗi bố cục")
    args = parser.parse_args()
    if bool(args.teacher) == bool(args.policy):
        raise SystemExit("chọn đúng một trong --teacher hoặc --policy")
    policy_fn = None if args.teacher else T.policy_step_fn(args.policy, args.device, args.n_action_steps, args.env_state_source)
    rows, layouts = [], {}
    for s in args.seeds.split(","):
        layouts[s] = layout = layout_for_seed(int(s))
        for target in IDS:
            if args.teacher:
                fn = T.teacher_step_fn()
            else:
                fn = policy_fn
                fn.command = COMMANDS[target]
                fn.reset(int(s) if args.paired_noise else None)
            row = dict(layout=f"seed{s}", command=target, **run_episode(layout, target, fn))
            row["scan_failed"] = bool(getattr(fn, "scan_failed", False))
            rows.append(row)
            print(f"bố cục {s} · lệnh {target}: {'ĐẠT' if row['ok'] else 'HỎNG'} | tay chọn {row['chosen']} | vật khác vào bát: {row['wrong_in_bowl']} | {row['steps']} bước", flush=True)
    print(f"đạt {sum(r['ok'] for r in rows)}/{len(rows)}; chọn đúng vật {sum(bool(r['correct_choice']) for r in rows)}/{len(rows)}"
          + (f"; quét camera không ra vật {sum(r['scan_failed'] for r in rows)}" if args.env_state_source == "cam" else ""))
    if args.out:
        Path(args.out).write_text(json.dumps({"layouts": layouts, "rows": rows}, ensure_ascii=False, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    main()

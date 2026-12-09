"""Cảnh hai vật (hộp + bóng) để kiểm robot có làm theo LỆNH CHỮ hay không.

Một bố cục = vị trí hộp, bóng, bát. Cùng một bố cục chạy hai lượt: "gắp hộp" rồi "gắp bóng" (reset về đúng cảnh cũ giữa hai lượt).
Bộ chấm biết ID từng vật: thành công = ĐÚNG vật được yêu cầu nằm trong bát. Vật còn lại vào bát thì ghi riêng (`wrong_in_bowl`),
và vật mà tay định gắp (gần đầu kẹp nhất lúc khép lần đầu) ghi ở `chosen`: robot gắp nhầm vật hiện ra ở đây dù chưa vào bát.

Chạy thử (đứng ở thư mục cha của sim_engine/):
    python -m sim_engine.learning.two_objects --teacher                    # thầy viết tay: kiểm cảnh và bộ chấm, phải đạt cả hai lệnh
    python -m sim_engine.learning.two_objects --policy <pretrained_model>  # SmolVLA / ACT tự chạy, ghi JSON từng lượt
"""

import argparse
import contextlib
import io
import json
import math
from pathlib import Path

import mujoco
import numpy as np

from .. import box_sampling, config
from ..env import SO101PickPlaceEnv
from ..renderer import OffscreenRenderer
from . import sim_setup

SIZE = 0.04                                      # hộp cạnh 4 cm, bóng đường kính 4 cm (cỡ của hai bộ demo một vật)
COLOR = "#e5484d"                                # cả hai màu đỏ như dataset một vật: lệnh chỉ phân biệt hộp/bóng bằng hình dạng
MIN_SEPARATION = 0.12                            # hai vật cách nhau tối thiểu (m): không đè nhau, camera thấy rõ cả hai
COMMANDS = {"box": "Pick up the red box and place it in the bowl", "ball": "Pick up the red ball and place it in the bowl"}
# Bố cục cố định, toạ độ cực quanh trục khớp 1 (r mét, góc độ như box_sampling). A và B đổi chỗ hộp - bóng, bát giữ nguyên.
FIXED_LAYOUTS = {"A": {"box": (0.27, 35.0), "ball": (0.30, 5.0)}, "B": {"box": (0.30, 5.0), "ball": (0.27, 35.0)}}


def _xy(r, angle_deg):
    th = math.radians(angle_deg)
    return (config.PICK_PAN_XY[0] + r * math.sin(th), config.PICK_PAN_XY[1] + r * math.cos(th))


def _check(layout):
    bowl = layout["bowl"]
    for name in ("box", "ball"):
        if math.dist(layout[name], bowl) < config.BOX_BOWL_CLEARANCE:
            raise ValueError(f"{name} quá sát bát")
    if math.dist(layout["box"], layout["ball"]) < MIN_SEPARATION:
        raise ValueError("hộp và bóng quá sát nhau")
    return layout


def fixed_layout(name):
    """Bố cục A hoặc B: {"box": (x, y), "ball": (x, y), "bowl": (x, y)}."""
    polar = FIXED_LAYOUTS[name]
    bowl = tuple(float(v) for v in config.BOWL_DEFAULT_POS[:2])
    return _check({"box": _xy(*polar["box"]), "ball": _xy(*polar["ball"]), "bowl": bowl})


def layout_for_seed(seed, max_r=0.35):
    """Bố cục theo seed (cho tập demo và tập đánh giá): hộp ở ô của seed, bóng ở ô của seed + 5000 + k (k tăng tới khi đủ xa hộp).
    Cả hai phải trong max_r quanh trục khớp 1; hộp của seed nằm xa hơn thì thử seed + 20003 * j (j = 1, 2, ...). Cùng seed luôn ra cùng bố cục."""
    bowl = tuple(float(v) for v in config.BOWL_DEFAULT_POS[:2])
    r_of = lambda p: math.hypot(p[0] - config.PICK_PAN_XY[0], p[1] - config.PICK_PAN_XY[1])
    for j in range(50):
        box = box_sampling.box_xy_for_seed(int(seed) + 20003 * j)
        if r_of(box) > max_r or math.dist(box, bowl) < config.BOX_BOWL_CLEARANCE:
            continue
        for k in range(200):
            ball = box_sampling.box_xy_for_seed(int(seed) + 5000 + k)
            if r_of(ball) <= max_r and math.dist(box, ball) >= MIN_SEPARATION and math.dist(ball, bowl) >= config.BOX_BOWL_CLEARANCE:
                return _check({"box": box, "ball": ball, "bowl": bowl})
    raise ValueError(f"seed {seed}: không tìm được bố cục hợp lệ")


def make_env(layout, target, images=True):
    """Env hai vật; `target` ("box" | "ball") là vật cần gắp (thầy viết tay và bộ chấm của env theo vật này). Trả (env, options cho reset)."""
    objects = [{"id": "box", "type": "box", "x": layout["box"][0], "y": layout["box"][1], "yaw": 0, "size": SIZE, "color": COLOR},
               {"id": "ball", "type": "sphere", "x": layout["ball"][0], "y": layout["ball"][1], "yaw": 0, "size": SIZE, "color": COLOR}]
    env = SO101PickPlaceEnv(render_images=False, end_on_success=False, lab_objects=objects, target_id=target)
    env._lr_renderer = OffscreenRenderer(env.model, sim_setup.IMAGE_W, sim_setup.IMAGE_H) if images else None
    env._renderer = env._lr_renderer
    return env, {"bowl_xy": layout["bowl"]}


def positions(env):
    """{id vật: vị trí 3 số} của mọi vật trong cảnh."""
    return {o["id"]: env.data.xpos[mujoco.mj_name2id(env.model, mujoco.mjtObj.mjOBJ_BODY, o["body"])].copy() for o in env.lab_objects}


def in_bowl(env):
    """{id vật: có nằm trong bát không}, cùng tiêu chí ngang + cao như env._get_info (bỏ điều kiện thả / nằm yên, xét ở cuối ván)."""
    bowl = env.data.xpos[env._bowl_body]
    rim = bowl[2] + env.bowl_height
    return {i: bool(np.linalg.norm(p[:2] - bowl[:2]) < env.bowl_inner and bowl[2] < p[2] < rim - config.BOX_IN_BOWL_MARGIN)
            for i, p in positions(env).items()}


def run_episode(layout, target, step_fn, max_steps=config.MAX_EPISODE_STEPS):
    """Một lượt: step_fn(env, obs) -> action 7 số. Trả dict kết quả đã chấm theo ID vật."""
    env, options = make_env(layout, target, images=step_fn.needs_images)
    obs, info = env.reset(seed=0, options=options)
    other = "ball" if target == "box" else "box"
    chosen = None
    for t in range(max_steps):
        action = step_fn(env, obs)
        if chosen is None and action[5] < 0:                       # lần đầu ra lệnh khép: tay đang ở gần vật nào nhất
            ee, pos = info["ee_pos"], positions(env)
            chosen = min(pos, key=lambda i: float(np.linalg.norm(pos[i][:2] - ee[:2])))
        obs, _, _, truncated, info = env.step(action)
        if info["success"] or truncated:
            break
    inside = in_bowl(env)
    env.close()
    return {"layout_target": target, "ok": bool(info["success"]), "steps": t + 1, "chosen": chosen,
            "correct_choice": None if chosen is None else chosen == target,
            "wrong_in_bowl": inside[other], "target_in_bowl": inside[target]}


def teacher_step_fn():
    """Thầy viết tay làm step_fn; mỗi lượt gọi lại hàm để có thầy mới (reset)."""
    from ..policies import default_policy
    state = {}

    def step(env, obs):
        if "pol" not in state or state["env"] is not env:
            state.update(env=env, pol=default_policy(env))
            state["pol"].reset()
        with contextlib.redirect_stdout(io.StringIO()):
            return state["pol"].select_action({"state": obs["state"], "images": {}, "task": ""})
    step.needs_images = False
    return step


def policy_step_fn(path, device, n_action_steps=None, env_state_source="true"):
    """Mạng LeRobot (SmolVLA / ACT) làm step_fn; nạp một lần. Đặt `step.command` (câu lệnh chữ) và gọi `step.reset()` trước mỗi lượt.

    env_state_source (chỉ ACT có observation.environment_state):
      "true": toạ độ thật từ mô phỏng, cập nhật mỗi bước (thí nghiệm 09/12).
      "cam":  toạ độ đo từ ẢNH rear góc B bằng HSV (`cam_state.py`): quét MỘT lần ở khung đầu của ván rồi giữ nguyên, khớp cách
              `add_cam_state.py` gắn nhãn cho dataset. Quét không ra vật (bị che / sai hình) thì tay đứng yên, ván tính là hỏng (`step.scan_failed`).
    """
    from . import cam_state
    from . import eval_policy as ev
    member = ev.load_policy(path, device, n_action_steps)
    cameras, env_state = ev.camera_spec(member)
    use_cam = env_state and env_state_source == "cam"
    if use_cam and "rear" not in cameras:
        raise SystemExit("env_state_source=cam cần camera rear trong đầu vào của mạng")

    def step(env, obs):
        frame = sim_setup.to_frame(env, obs, np.zeros(7), step.command, cameras, env_state)
        if use_cam:
            if step.scan is None:                  # quét một lần ở khung đầu, giữ cho cả ván
                words = step.command.lower().split()
                color = next(c for c in ("red", "green") if c in words)
                shape = next(sh for sh in ("box", "ball") if sh in words)
                step.scan = cam_state.env_state_from_image(frame["observation.images.rear"], color, shape)
                step.scan_failed = step.scan is None
            if step.scan is None:
                return np.zeros(7, dtype=np.float32)
            frame["observation.environment_state"] = step.scan
        observation = {k: v for k, v in frame.items() if k.startswith("observation.")}
        return sim_setup.to_env_action(ev.act([member], observation, device, step.command).cpu().numpy())

    def reset(noise_seed=None):
        step.scan, step.scan_failed = None, False
        if noise_seed is not None:
            ev.seed_everything(noise_seed)
            ev.install_noise([member], "fixed", noise_seed)
        for part in member:
            part.reset()
    step.reset, step.needs_images, step.command = reset, bool(cameras), ""
    step.scan, step.scan_failed = None, False
    return step


def main():
    parser = argparse.ArgumentParser(description="Kiểm robot làm theo lệnh trên cảnh hai vật")
    parser.add_argument("--teacher", action="store_true", help="dùng thầy viết tay (kiểm cảnh và bộ chấm)")
    parser.add_argument("--policy", help="thư mục pretrained_model của SmolVLA / ACT")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--n-action-steps", type=int, default=None, help="SmolVLA 30k được chấm với 10")
    parser.add_argument("--layouts", default="A,B", help="tên bố cục cố định, cách nhau dấu phẩy")
    parser.add_argument("--seeds", default=None, help="thay bố cục cố định bằng bố cục theo seed, vd 7000,7001")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    if bool(args.teacher) == bool(args.policy):
        raise SystemExit("chọn đúng một trong --teacher hoặc --policy")
    layouts = {f"seed{s}": layout_for_seed(int(s)) for s in args.seeds.split(",")} if args.seeds else {n: fixed_layout(n) for n in args.layouts.split(",")}
    rows = []
    policy_fn = None if args.teacher else policy_step_fn(args.policy, args.device, args.n_action_steps)
    for name, layout in layouts.items():
        for target in ("box", "ball"):
            if args.teacher:
                fn = teacher_step_fn()
            else:
                fn = policy_fn
                fn.command = COMMANDS[target]
                fn.reset()
            row = dict(layout=name, command=target, **run_episode(layout, target, fn))
            rows.append(row)
            print(f"bố cục {name} · lệnh {target}: {'ĐẠT' if row['ok'] else 'HỎNG'} | tay chọn {row['chosen']} | "
                  f"vật kia vào bát: {row['wrong_in_bowl']} | {row['steps']} bước", flush=True)
    print(f"đạt {sum(r['ok'] for r in rows)}/{len(rows)}; chọn đúng vật {sum(bool(r['correct_choice']) for r in rows)}/{len(rows)}")
    if args.out:
        Path(args.out).write_text(json.dumps({"layouts": layouts, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

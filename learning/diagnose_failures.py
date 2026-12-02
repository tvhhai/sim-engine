"""Chẩn đoán TỪNG ván hỏng của mạng: chạy lại mạng trên các seed hỏng, ghi vết quỹ đạo từng bước rồi xếp mỗi ván vào một nhóm lỗi.

Cách dùng (Colab hoặc máy có LeRobot, đứng ở thư mục cha của sim_engine):
    python -m sim_engine.learning.diagnose_failures --policy <pretrained_model> --kind sphere \
        --from-json <eval/full_xxx_ball.json> --out <diag_ball.json>
    python -m sim_engine.learning.diagnose_failures --teacher --kind sphere --seeds 2545,2626 --out /tmp/t.json   # thử logic bằng thầy, không cần mạng

Ván được xếp theo thứ tự (mỗi ván một nhóm, nhóm đầu tiên khớp thắng):
    chua_toi_gan     tay chưa bao giờ tới trong 4 cm (theo x, y) quanh vật: lạc đường / tiếp cận kém
    treo_khong_khep  tay tới gần nhưng không bao giờ ra lệnh khép kẹp
    day_vat          vật bị dời > 10 mm TRƯỚC lệnh khép đầu tiên: tay chạm và đẩy vật khi hạ / tiếp cận
    khep_lech_ngang  khép lần đầu, đầu kẹp lệch mốc của thầy > 20 mm theo x, y (hệ bán kính / tiếp tuyến)
    khep_lech_cao    như trên nhưng lệch độ cao > 10 mm
    hut_lap          ra lệnh khép từ 3 lần trở lên mà không lần nào kẹp được
    cham_thoang      hai hàm từng cùng chạm vật nhưng nâng < 5 mm
    roi_giua_duong   nâng được >= 5 mm rồi rơi, vật không vào bát
    tha_truot_bat    đã mang tới gần bát (vật ở trong 12 cm quanh bát) nhưng không nằm yên trong bát
    khac             còn lại
Mốc 'khép đúng' của thầy trong hệ bán kính / tiếp tuyến quanh trục khớp 1 (44 seed bóng 4 cm): hướng kính -25,1 mm, tiếp tuyến 4,4 mm, z -7,5 mm.
"""

import argparse
import contextlib
import io
import json
import math
import time
from collections import Counter, defaultdict

import numpy as np

from .. import config
from . import sim_setup

TEACHER_REF = (-25.1, 4.4, -7.5)     # (hướng kính, tiếp tuyến, z) mm: đầu kẹp - vật lúc thầy khép kẹp (bóng 4 cm)
NEAR_XY = 0.04                       # m: "tay tới gần vật" theo x, y
PUSH_MM = 10.0                       # mm: vật dời bao nhiêu trước lệnh khép thì tính là bị đẩy
LATERAL_MM = 20.0
HEIGHT_MM = 10.0
LIFT_MM = 5.0
BOWL_NEAR = 0.12                     # m


def classify(f):
    """f: dict đặc trưng của một ván hỏng (xem trace_episode). Trả tên nhóm lỗi."""
    if f["grasped"]:
        if f["max_lift_mm"] < LIFT_MM:
            return "cham_thoang"
        if f["end_to_bowl_m"] is not None and f["end_to_bowl_m"] < BOWL_NEAR:
            return "tha_truot_bat"
        return "roi_giua_duong"
    if f["min_xy_dist_mm"] > NEAR_XY * 1000:
        return "chua_toi_gan"
    if f["n_close"] == 0:
        return "treo_khong_khep"
    if f["push_before_close_mm"] is not None and f["push_before_close_mm"] > PUSH_MM:
        return "day_vat"
    d = f["close_dev"]
    if d is not None and math.hypot(d[0], d[1]) > LATERAL_MM:
        return "khep_lech_ngang"
    if d is not None and abs(d[2]) > HEIGHT_MM:
        return "khep_lech_cao"
    if f["n_close"] >= 3:
        return "hut_lap"
    return "khac"


def trace_episode(seed, kind, size, step_fn, max_steps, reset_fn=None, keep_trace=False):
    """Chạy một ván với step_fn(env, obs) -> action 7 số; trả dict đặc trưng. env.step cho từng bước."""
    env, options = sim_setup.make_env(seed, kind, size, "#e5484d", images=False)
    obs, info = env.reset(seed=seed, options=options)
    ctx = reset_fn(env) if reset_fn else None
    ball0 = np.asarray(info["box_pos"], float)
    base = np.asarray(config.PICK_PAN_XY, float)
    u = ball0[:2] - base
    r = float(np.linalg.norm(u))
    u = u / r
    v = np.array([-u[1], u[0]])
    bowl = np.asarray(env.get_bowl_pos(), float)
    n_close, closing, first_close, close_dev, push_before = 0, False, None, None, None
    min_xy, min_t, grasp_steps, max_lift, last_grasp, ball_off = 1e9, None, 0, 0.0, None, False
    trace = []
    ball_hist = []                                          # vị trí x, y của vật sau mỗi bước (đo vật dời SAU lệnh khép đầu)
    for t in range(max_steps):
        action = step_fn(env, obs, ctx)
        obs, _, _, truncated, info = env.step(action)
        ee, ball = np.asarray(info["ee_pos"], float), np.asarray(info["box_pos"], float)
        d_xy = float(np.linalg.norm(ee[:2] - ball[:2]))
        ball_hist.append(ball[:2].copy())
        if keep_trace:                                    # [lệnh kẹp, trạng thái kẹp, cách xy mm, cách z mm, hai hàm chạm vật?]
            trace.append([round(float(action[5]), 3), round(float(obs["state"][5]), 3), round(d_xy * 1000, 1), round(float(ee[2] - ball[2]) * 1000, 1), int(bool(env._grasped))])
        if d_xy < min_xy:
            min_xy, min_t = d_xy, t + 1
        if env._grasped:
            grasp_steps += 1
            last_grasp = t + 1
            max_lift = max(max_lift, float(ball[2] - ball0[2]))
        is_close = action[5] < 0
        if is_close and not closing:
            n_close += 1
            if first_close is None:
                first_close = t + 1
                e = (ee - ball) * 1000
                close_dev = [float(e[:2] @ u) - TEACHER_REF[0], float(e[:2] @ v) - TEACHER_REF[1], float(e[2]) - TEACHER_REF[2]]
                push_before = float(np.linalg.norm(ball[:2] - ball0[:2]) * 1000)
        closing = bool(is_close)
        if ball[2] < ball0[2] - 0.05:
            ball_off = True                                   # vật rơi khỏi bàn
        if info.get("success") or truncated:
            break
    ball_end = np.asarray(info["box_pos"], float)
    push_after = {}
    if first_close is not None and first_close >= 2:       # vật dời so với ngay TRƯỚC bước ra lệnh khép: 10 và 30 bước sau (lớn nhất trong 30 bước)
        b0 = ball_hist[first_close - 2]
        for n in (10, 30):
            seg = ball_hist[first_close - 1:first_close - 1 + n]
            push_after[n] = round(float(max(np.linalg.norm(x - b0) for x in seg) * 1000), 1) if seg else None
    ok = bool(info.get("success"))
    row = {
        "seed": seed, "ok": ok, "steps": t + 1, "r": round(r, 3), "grasped": grasp_steps > 0,
        "grasp_steps": grasp_steps, "max_lift_mm": round(max_lift * 1000), "last_grasp_step": last_grasp,
        "n_close": n_close, "first_close_step": first_close,
        "close_dev": None if close_dev is None else [round(x, 1) for x in close_dev],     # lệch so với mốc thầy (hướng kính, tiếp tuyến, z) mm
        "push_before_close_mm": None if push_before is None else round(push_before, 1),
        "push_after_close10_mm": push_after.get(10), "push_after_close30_mm": push_after.get(30),   # vật dời lớn nhất 10 / 30 bước sau lệnh khép đầu
        "min_xy_dist_mm": round(min_xy * 1000, 1), "min_xy_step": min_t,
        "end_xy": [round(float(x), 3) for x in ball_end[:2]],
        "end_to_bowl_m": round(float(np.linalg.norm(ball_end[:2] - bowl[:2])), 3),
        "ball_off_table": ball_off,
    }
    if keep_trace:
        row["trace"] = trace
    env.close()
    return row


def summarize(rows):
    failed = [r for r in rows if not r["ok"]]
    print(f"\nChẩn đoán {len(failed)} ván hỏng / {len(rows)} ván chạy")
    by = defaultdict(list)
    for r in failed:
        by[r["category"]].append(r)
    zones = (("r<22", lambda r: r["r"] < 0.22), ("22-37", lambda r: 0.22 <= r["r"] < 0.37), ("r>=37", lambda r: r["r"] >= 0.37))
    print(f"{'nhóm':16s} {'số ván':>6s} {'%':>5s} | " + " ".join(f"{z:>6s}" for z, _ in zones) + " | seed ví dụ")
    for cat, rs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        zc = [sum(1 for r in rs if fn(r)) for _, fn in zones]
        ex = ", ".join(str(r["seed"]) for r in rs[:4])
        print(f"{cat:16s} {len(rs):6d} {100 * len(rs) / max(1, len(failed)):4.0f}% | " + " ".join(f"{c:6d}" for c in zc) + f" | {ex}")
    print("\nĐặc trưng trung vị theo nhóm (mm; bước):")
    for cat, rs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        def med(key, sub=None):
            vals = [(r[key] if sub is None else r[key][sub]) for r in rs if r[key] is not None]
            return f"{float(np.median(vals)):7.1f}" if vals else "      -"
        print(f"  {cat:16s} min|xy| {med('min_xy_dist_mm')} | đẩy trước khép {med('push_before_close_mm')} | lệch ngang(hk) {med('close_dev', 0)} (tt) {med('close_dev', 1)} | lệch cao {med('close_dev', 2)} | khép lần đầu bước {med('first_close_step')} | số lần khép {med('n_close')}")


def main():
    parser = argparse.ArgumentParser(description="Chẩn đoán từng ván hỏng của mạng bằng vết quỹ đạo")
    parser.add_argument("--policy", nargs="+", help="thư mục pretrained_model (bỏ khi dùng --teacher)")
    parser.add_argument("--teacher", action="store_true", help="dùng thầy viết tay thay mạng (chỉ để thử logic)")
    parser.add_argument("--kind", choices=["box", "sphere"], default="sphere")
    parser.add_argument("--size", type=float, default=0.04)
    parser.add_argument("--color-name", default="red")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--n-action-steps", type=int, default=None)
    parser.add_argument("--from-json", default=None, help="file chấm 774 seed: chỉ chạy lại các seed hỏng trong đó")
    parser.add_argument("--seeds", default=None, help="danh sách seed, vd 2545,2626 hoặc 2500-2519")
    parser.add_argument("--limit", type=int, default=None, help="chỉ chạy N seed đầu (thử nhanh)")
    parser.add_argument("--max-steps", type=int, default=config.MAX_EPISODE_STEPS)
    parser.add_argument("--out", default=None)
    parser.add_argument("--trace", action="store_true", help="lưu vết từng bước (lệnh kẹp, trạng thái kẹp, khoảng cách tay-vật, hai hàm chạm) vào từng dòng kết quả")
    args = parser.parse_args()

    if args.from_json:
        rows0 = json.load(open(args.from_json, encoding="utf-8"))["rows"]
        seeds = [r["seed"] for r in rows0 if not r["ok"]]
    elif args.seeds:
        seeds = []
        for part in args.seeds.split(","):
            a, _, b = part.partition("-")
            seeds += list(range(int(a), int(b) + 1)) if b else [int(a)]
    else:
        raise SystemExit("cần --from-json hoặc --seeds")
    if args.limit:
        seeds = seeds[:args.limit]
    task = sim_setup.TASKS[args.kind].format(color=args.color_name)

    if args.teacher:
        from ..policies import default_policy

        def reset_fn(env):
            pol = default_policy(env)
            pol.reset()
            return pol

        def step_fn(env, obs, pol):
            with contextlib.redirect_stdout(io.StringIO()):
                return pol.select_action({"state": obs["state"], "images": {}, "task": task})
    else:
        from . import eval_policy as ev
        members = [ev.load_policy(p, args.device, args.n_action_steps) for p in args.policy]
        cameras, env_state = ev.camera_spec(members[0])

        def reset_fn(env):
            for policy, pre, post in members:
                policy.reset(); pre.reset(); post.reset()
            return None

        def step_fn(env, obs, _):
            frame = sim_setup.to_frame(env, obs, np.zeros(7), task, cameras, env_state)
            observation = {k: v for k, v in frame.items() if k.startswith("observation.")}
            return sim_setup.to_env_action(ev.act(members, observation, args.device, task).cpu().numpy())

    rows, t0 = [], time.time()
    # Mạng cần camera: dựng env có ảnh. Thầy không cần ảnh.
    orig_make = sim_setup.make_env
    if not args.teacher:
        sim_setup.make_env = lambda seed, kind, size, color, images=False: orig_make(seed, kind, size, color, images=bool(cameras))
    try:
        for k, seed in enumerate(seeds):
            if not args.teacher:
                ev.seed_everything(seed)
            row = trace_episode(seed, args.kind, args.size, step_fn, args.max_steps, reset_fn, keep_trace=args.trace)
            row["category"] = "ok" if row["ok"] else classify(row)
            rows.append(row)
            print(f"[{k + 1}/{len(seeds)}] seed {seed}: {'OK' if row['ok'] else 'HỎNG ' + row['category']} | {row['steps']} bước | {time.time() - t0:.0f} s", flush=True)
    finally:
        sim_setup.make_env = orig_make
    summarize(rows)
    if args.out:
        json.dump({"policy": args.policy, "kind": args.kind, "rows": rows}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("đã ghi", args.out)


if __name__ == "__main__":
    main()

"""DAgger (kiểu "thầy tiếp quản"): cho AI tự lái, tới một lúc thì thầy giáo cầm lái làm nốt ván, ghi lại đoạn thầy làm.

Cách dùng (môi trường có LeRobot):
    python -m sim_engine.learning.dagger --policy D:/vla/outputs/train/act_box4_topwrist/checkpoints/last/pretrained_model \
        --episodes 200 --root D:/vla/datasets/so101_box4_topwrist_dagger1 --repo-id local/so101_box4_topwrist_dagger1

Vì sao cần: dataset gốc chỉ có cảnh THẦY gặp (tay luôn đúng đường). Khi AI tự chạy, mỗi bước lệch một chút, tay tới những chỗ thầy
chưa từng đi qua, AI chưa thấy cảnh đó bao giờ nên đoán sai thêm (lỗi cộng dồn). DAgger lấp lỗ hổng đó: đưa AI vào đúng những cảnh
NÓ tự gây ra, rồi hỏi thầy "ở cảnh này thì làm gì", ghi lại câu trả lời để train thêm.

DAgger gốc hỏi thầy MỖI bước, nhưng vẫn để AI lái. Thầy của ta là policy viết tay có trạng thái (phase, kế hoạch kẹp), không trả lời
được "một bước lẻ" giữa chừng, nên ta làm biến thể hay dùng với thầy kiểu này (gần HG-DAgger / "expert takeover"):
    1. reset ván (seed mới, không trùng seed đánh giá), AI tự chạy t_b bước, t_b ngẫu nhiên trong [--branch-min, --branch-max]
    2. ở bước t_b: thầy mới (policy mặc định bản minimum-jerk) reset TỪ TƯ THẾ HIỆN TẠI và làm nốt ván
    3. ghi các khung của đoạn thầy làm (ảnh + góc khớp + lệnh thầy). Thầy làm hỏng thì bỏ ván.
Không tách nhánh khi AI đang kẹp vật (thầy mới reset sẽ mở kẹp làm rơi vật): chờ tới khi không kẹp nữa, quá 60 bước thì bỏ ván.
Ván AI tự thành công trước t_b thì không có gì để sửa: bỏ (vẫn đếm để biết AI đang giỏi cỡ nào).

--takeover after-miss (2026-12-01): thay vì tách nhánh ở bước ngẫu nhiên, thầy tiếp quản NGAY SAU LẦN KHÉP HỤT ĐẦU TIÊN: AI ra lệnh khép lần đầu, sau
--miss-wait bước mà hai hàm chưa lần nào cùng chạm vật thì thầy cầm lái từ đúng tư thế đó. Lý do: vết từng bước của ACT bóng (báo cáo mục 7.3)
cho thấy AI tới đúng chỗ nhưng khép hụt, rồi mở-khép lặp ở nơi ngày càng xa vật; demo chỉ có ván thành công nên AI chưa học "vừa hụt thì làm gì".
Ván AI tự kẹp được (có hai hàm chạm vật) thì không phải "hụt": bỏ ("no_miss"); AI không bao giờ khép tới hết giờ cũng "no_miss".

--takeover before-close (2026-12-02): thầy tiếp quản NGAY TRƯỚC lệnh khép đầu của AI (lệnh khép đó không được áp dụng). Khác after-miss: phủ cả ván mà AI chạm thoáng
rồi không nâng được (after-miss bỏ các ván hai hàm từng chạm vật), và là đúng lúc thầy dạy "khép thế nào, nhấc thế nào". Cùng cơ chế với
eval_policy --teacher-before-close (báo cáo mục 7.9).

--takeover miss-or-drop (2026-12-05): như after-miss nhưng thầy cũng tiếp quản khi AI kẹp thoáng rồi rơi (after-miss bỏ mọi ván từng kẹp).
Dạy "gắp hụt thì tìm lại" cho SmolVLA góc B 5k: replay 2513 cho thấy tay đẩy lệch hộp rồi khép lại ở chỗ cũ.
Mọi kiểu tiếp quản: đoạn thầy chỉ được giữ khi thầy kẹp thật và nhấc >= MIN_LIFT_M rồi mới vào bát ("teacher_nolift" / "teacher_in_bowl" bị bỏ,
vòng thu chạy tiếp tới đủ --episodes ván đạt chuẩn, tức tự thu bù số bị loại).

Kết quả là một dataset LeRobot RIÊNG. Gộp với dataset gốc bằng learning/merge_datasets.py rồi train tiếp
(learning/configs/act_finetune.yaml). Có thể lặp nhiều vòng: train -> dagger -> gộp -> train ... (notebook Colab mục 6).
"""

import argparse
import contextlib
import io
import json
import time
from pathlib import Path

import numpy as np

from .. import config
from . import sim_setup
from .eval_policy import act, camera_spec, load_policy, seed_everything
from .record_four_objects import MIN_LIFT_M

GRASP_WAIT_MAX = 60      # AI đang kẹp vật ở bước t_b: chờ tối đa chừng này bước cho tới lúc không kẹp nữa rồi mới tách nhánh
TEACHER_FRAMES_MAX = 400 # thầy mất nhiều bước hơn thế (lòng vòng, thử lại nhiều lần) thì bỏ ván: dạy AI lòng vòng chẳng ích gì
                         # (chạy thử: 1/3 ván thầy dùng tròn 500 khung)


OBJECT_REACH_MAX = 0.40  # vật xa trục khớp 1 hơn chừng này (m) lúc bàn giao thì tay không với tới: vùng gắp xa nhất 0,37 m + dư 3 cm.
                         # Đo seed 7211 (bóng, ACT 30k, miss-or-drop): AI đẩy bóng lệch 219 mm tới r = 0,55 m rồi lăn khỏi bàn, thầy chạy 18 bước
                         # không kẹp được gì -> trước đây bị tính "teacher_fail" dù thầy không lỗi (chấm thầy 722+722 ván vùng rộng: 100 % đạt).


def object_lost(env, size, z0):
    """Vật đã văng ngoài tầm với của tay (xa trục khớp 1 quá OBJECT_REACH_MAX), ra khỏi mặt bàn hoặc rơi thấp hơn mặt bàn: không ai gắp lại
    được, ván này không nói gì về chất lượng thầy nên không tính "teacher_fail"."""
    pos = env.get_box_pos()
    reach = float(np.hypot(pos[0] - config.PICK_PAN_XY[0], pos[1] - config.PICK_PAN_XY[1]))
    off_table = bool(np.any(np.abs(pos[:2]) + size / 2 > config.TABLE_HALF))
    return reach > OBJECT_REACH_MAX or off_table or float(pos[2]) < z0 - 0.01


def in_bowl_now(env):
    """Vật không bị kẹp và đã nằm trong lòng bát (theo chiều ngang), có thể chưa nằm yên."""
    box, bowl = env.get_box_pos(), env.get_bowl_pos()
    return not env._grasped and float(np.linalg.norm(box[:2] - bowl[:2])) < env.bowl_inner


def make_teacher(env):
    """Thầy giáo tiếp quản giữa ván: bản minimum-jerk + V2 dự phòng. reset() lấy tư thế HIỆN TẠI làm điểm xuất phát (phase 0 nhấc
    thẳng lên từ chỗ đang đứng rồi đi tới vật), nên dùng được ở bất kỳ lúc nào tay không kẹp vật.

    Hộp đã nằm trong lòng bát (theo chiều ngang) mà chưa tính thành công (AI vừa thả, hộp đang rơi / gác nghiêng trên thành): thầy bắt đầu
    từ phase 8 (mở kẹp, rút lên khỏi bát, chờ hộp nằm yên, rồi về home; hộp rơi ra ngoài thì tự gắp lại). Trước đây thầy bắt đầu từ phase 0
    và cố gắp hộp RA KHỎI bát: kẹp hụt 3 lần rồi kẹt 200 bước ở phase 5. Đo 93 điểm tách nhánh (AI act_box4_topwrist, seed 6000-6119):
    10/10 ván "thầy lòng vòng" đều là ca này. Ca này lại dạy đúng việc ACT hay quên: thả xong thì rút tay về home.

    Thầy = config.DEFAULT_POLICY, cùng lớp với record_dataset (demo). Trước đây cố định ScriptedPolicyHybridMinJerk: khi đổi thầy mặc
    định sang ScriptedPolicyFinal (f10a585), ván DAgger sẽ theo thầy cũ còn demo theo thầy mới."""
    from ..policies import default_policy
    teacher = default_policy(env)
    in_bowl = in_bowl_now(env)
    if in_bowl:
        # Vật đã trong bát: bỏ lượt thử trước (chọn cách gắp) của thầy mặc định, vì ngay sau đó thầy bị ép sang phase 8. Đo seed DAgger
        # 6022 (tiếp quản ở bước 122, vật trong bát): lượt thử mất ~400-480 s cho một ván thầy chỉ chạy 20 bước.
        teacher._plan_box = teacher._plan_sphere = False
    teacher.reset()
    if in_bowl:
        teacher.v1._phase, teacher.v1._phase_step = 8, 0
    return teacher


def run_episode(seed, members, device, kind, size, task, t_branch, trigger="random", miss_wait=25, record=True, audit=None):
    """Một ván DAgger. members = [(mạng, pre, post), ...]: một mạng, hoặc nhiều checkpoint lái chung (trung bình action, xem
    eval_policy.act). Trả (kết quả: "ai_ok" / "no_branch" / "no_miss" / "teacher_ok" / "teacher_slow" / "teacher_fail" / "object_lost", số bước AI đã lái, danh sách khung).
    trigger "random": tách nhánh ở bước t_branch. trigger "after-miss": tách nhánh sau lần khép hụt đầu (xem docstring đầu file).
    record=False: không dựng ảnh cho đoạn thầy (khung = None, chỉ để đếm): dùng khi chỉ muốn thăm dò tỉ lệ, rẻ hơn nhiều trên CPU."""
    seed_everything(seed)                                        # mạng lái có nhiễu (SmolVLA / Diffusion): cố định theo seed
    cameras, env_state = camera_spec(members[0])
    env, options = sim_setup.make_env(seed, kind, size, images=bool(cameras))
    obs, info = env.reset(seed=seed, options=options)
    z0 = float(env.get_box_pos()[2])                             # vật nằm trên bàn lúc đầu ván: mốc đo độ nâng
    initial = np.asarray(env.get_box_pos()).copy()
    xy0 = initial[:2]
    for policy, pre, post in members:
        policy.reset(); pre.reset(); post.reset()
    try:
        # 1) AI lái tới t_b (kéo dài thêm tối đa GRASP_WAIT_MAX bước nếu lúc đó đang kẹp vật), hoặc tới lần khép hụt đầu (after-miss)
        t, first_close, ever_grasped = 0, None, False
        while True:
            if trigger == "displaced":
                pos = env.get_box_pos()
                if np.any(np.abs(pos[:2]) + size / 2 > config.TABLE_HALF) or pos[2] < z0 - .01:
                    return "off_table", t, []
                shift = float(np.linalg.norm(pos[:2] - xy0))
                if not ever_grasped and sim_setup.displaced_on_table(pos, initial, size, env.get_bowl_pos(), env.bowl_inner):
                    if audit is not None:
                        audit.update(shift_mm=round(1000*shift, 1), branch_xy=pos[:2].tolist(), initial_xy=xy0.tolist())
                    break
                if t >= 300:
                    return "no_displacement", t, []
            elif trigger == "before-close":
                if t >= config.MAX_EPISODE_STEPS:
                    return "no_close", t, []                     # AI không bao giờ ra lệnh khép: không có chỗ để tiếp quản
            elif trigger == "after-miss":
                if first_close is not None and t >= first_close + miss_wait:
                    if ever_grasped or env._grasped:
                        return "no_miss", t, []                  # hai hàm đã chạm vật: không phải khép hụt
                    break                                        # khép hụt: thầy tiếp quản
                if t >= config.MAX_EPISODE_STEPS:
                    return "no_miss", t, []
            elif trigger == "miss-or-drop":
                # Như after-miss nhưng phủ thêm ca "kẹp thoáng rồi rơi" (after-miss bỏ mọi ván từng kẹp). Sau miss_wait bước kể từ lệnh khép
                # đầu: AI đang kẹp thì chưa phải hụt, cứ để nó lái (mang đi được thì thành ai_ok); AI không kẹp (hụt, hoặc kẹp rồi rơi) thì
                # thầy tiếp quản ngay, từ đúng tư thế đó. Không tiếp quản khi đang kẹp vì thầy reset sẽ mở kẹp.
                # Vật đã nằm trong bát (AI vừa mang tới và thả, đang lăn / chờ nằm yên) thì KHÔNG phải hụt: để AI lái tiếp tới khi `success`
                # (ai_ok). Trước đây ca này kích hoạt tiếp quản, thầy chỉ rút tay -> "teacher_in_bowl" bị bỏ (zone_pilot dg_sphere_md: 57/67 ván bỏ).
                if first_close is not None and t >= first_close + miss_wait and not env._grasped and not in_bowl_now(env):
                    break
                if t >= config.MAX_EPISODE_STEPS:
                    return "no_miss", t, []
            else:
                if not (t < t_branch or env._grasped):
                    break
                if t >= t_branch + GRASP_WAIT_MAX or t >= config.MAX_EPISODE_STEPS:
                    return "no_branch", t, []
            frame = sim_setup.to_frame(env, obs, np.zeros(7), task, cameras, env_state)
            observation = {k: v for k, v in frame.items() if k.startswith("observation.")}
            action = act(members, observation, device, task)
            env_action = sim_setup.to_env_action(action.cpu().numpy())
            if trigger == "before-close" and env_action[5] < 0:
                break                                            # thầy tiếp quản NGAY TRƯỚC lệnh khép đầu của AI (lệnh đó không được áp dụng)
            obs, _, _, _, info = env.step(env_action)
            t += 1
            ever_grasped = ever_grasped or bool(env._grasped)
            if first_close is None and env_action[5] < 0:
                first_close = t
            if info.get("success"):
                return "ai_ok", t, []
        # 2) thầy tiếp quản, có đủ MAX_EPISODE_STEPS bước của riêng mình
        if object_lost(env, size, z0) and not in_bowl_now(env):
            return "object_lost", t, []                          # vật văng ngoài tầm / khỏi bàn: bỏ, không tính thầy hỏng
        env._step_count = 0
        was_in_bowl = in_bowl_now(env)
        teacher = make_teacher(env)
        frames, grasp_steps, max_lift = [], 0, 0.0
        for _ in range(config.MAX_EPISODE_STEPS):
            with contextlib.redirect_stdout(io.StringIO()):       # thầy in nhiều dòng debug
                action = teacher.select_action({"state": obs["state"], "images": {}, "task": task})
            # 3) ghi (quan sát TRƯỚC khi làm, lệnh thầy) như record_dataset
            frames.append(sim_setup.to_frame(env, obs, action, task, cameras, env_state) if record else None)
            obs, _, _, truncated, info = env.step(action)
            if env._grasped:
                if not grasp_steps and audit is not None:
                    ee = np.asarray(info["ee_pos"])[:2]
                    current = env.get_box_pos()[:2]
                    audit.update(grasp_xy=current.tolist(), first_grasp_step=len(frames),
                                 old_error_mm=round(1000*float(np.linalg.norm(ee-xy0)), 1),
                                 new_error_mm=round(1000*float(np.linalg.norm(ee-current)), 1))
                grasp_steps += 1
                max_lift = max(max_lift, float(env.get_box_pos()[2]) - z0)
            if truncated or teacher._phase > 10:
                break
        _, info, _ = env.settle(action, info)
        if audit is not None:
            audit.update(grasp_steps=grasp_steps, lift_mm=round(1000*max_lift, 1), in_bowl=bool(info.get("success")))
        if not info.get("success"):
            return "teacher_fail", t, frames
        # Như record_four_objects (học từ so101-vla-pickplace: duyệt demo theo kẹp thật -> nâng thật -> vào bát): vật lăn / bị đẩy vào bát
        # mà thầy không kẹp và nhấc thì không phải đoạn "gắp lại" đáng học. Kể cả ca vật đã nằm trong bát lúc tiếp quản (AI tự thả vào,
        # thầy chỉ rút tay về): không có cú gắp lại nào nên cũng bỏ.
        if grasp_steps == 0 or max_lift < MIN_LIFT_M:
            return ("teacher_in_bowl" if was_in_bowl else "teacher_nolift"), t, frames
        return ("teacher_ok" if len(frames) <= TEACHER_FRAMES_MAX else "teacher_slow"), t, frames
    finally:
        env.close()


def main():
    parser = argparse.ArgumentParser(description="DAgger: AI lái, thầy tiếp quản, ghi đoạn thầy sửa thành dataset LeRobot")
    parser.add_argument("--policy", required=True, nargs="+",
                        help="thư mục pretrained_model của checkpoint AI lái; nhiều thư mục = gộp (trung bình action). Vòng 4 cho "
                             "mạng gộp 3 checkpoint (84,8 %) lái: mạng giỏi hơn thì lệch ở chỗ khó hơn, thầy sửa đúng chỗ còn yếu")
    parser.add_argument("--episodes", type=int, default=200, help="số ván THẦY SỬA THÀNH CÔNG cần ghi")
    parser.add_argument("--kind", choices=["box", "sphere"], default="box")
    parser.add_argument("--size", type=float, default=0.04)
    parser.add_argument("--color", default="#e5484d")
    parser.add_argument("--color-name", default="red")
    parser.add_argument("--seed-start", type=int, default=6000, help="seed riêng cho DAgger (dataset gốc dùng 3000+, đánh giá dưới 3000)")
    parser.add_argument("--seed-step", type=int, default=1,
                        help="bước nhảy seed: chạy song song K phần thì phần k dùng --seed-start S+k --seed-step K, các phần không bao giờ trùng seed (dải liền nhau thì phần có ván hỏng lấn sang dải phần sau)")
    parser.add_argument("--branch-min", type=int, default=15, help="AI lái ít nhất chừng này bước rồi thầy mới tiếp quản")
    parser.add_argument("--branch-max", type=int, default=250)
    parser.add_argument("--seed-file", default=None,
                        help="file text/JSON danh sách seed: chỉ dùng đúng các seed này theo thứ tự (bỏ qua --seed-start/--seed-step), dừng khi hết danh sách; "
                             "dùng để thu DAgger đúng vùng cần sửa (vd vùng giữa của chuỗi zone_pilot)")
    parser.add_argument("--takeover", choices=["random", "after-miss", "miss-or-drop", "before-close"], default="random",
                        help="random: thầy tiếp quản ở bước ngẫu nhiên (như cũ); after-miss: ngay sau lần khép hụt đầu của AI; "
                             "miss-or-drop: như after-miss nhưng phủ cả ca kẹp thoáng rồi rơi; "
                             "before-close: ngay trước lệnh khép đầu của AI (phủ cả ca chạm thoáng mà after-miss bỏ), như eval_policy --teacher-before-close")
    parser.add_argument("--miss-wait", type=int, default=25, help="after-miss: chờ chừng này bước sau lệnh khép đầu mà hai hàm chưa chạm vật thì coi là hụt")
    parser.add_argument("--n-action-steps", type=int, default=None,
                        help="ghi đè số action làm trước khi đoán lại, giống eval_policy (SmolVLA góc B chấm với 10): AI phải lái như lúc chấm "
                             "thì thầy mới sửa đúng những lỗi AI gây ra lúc chấm")
    parser.add_argument("--root", required=True, help="thư mục dataset mới (chưa tồn tại)")
    parser.add_argument("--repo-id", default="local/so101_dagger")
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()

    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    members = [load_policy(path, args.device, args.n_action_steps) for path in args.policy]
    cameras, env_state = camera_spec(members[0])
    task = sim_setup.TASKS[args.kind].format(color=args.color_name)
    ds = LeRobotDataset.create(args.repo_id, sim_setup.FPS, sim_setup.features(cameras, env_state), root=args.root,
                               robot_type="so101_follower", use_videos=bool(cameras), streaming_encoding=bool(cameras),
                               encoder_queue_maxsize=sim_setup.ENCODER_QUEUE)
    rng = np.random.default_rng(0)
    seed_list = None
    if args.seed_file:
        seed_list = [int(v) for v in Path(args.seed_file).read_text(encoding="utf-8").replace(",", " ").replace("[", " ").replace("]", " ").split()]
    log, seed, t0 = {"kept": [], "skipped": []}, args.seed_start, time.time()
    try:
        while len(log["kept"]) < args.episodes:
            if seed_list is not None:
                idx = len(log["kept"]) + len(log["skipped"])
                if idx >= len(seed_list):
                    break                                         # hết danh sách seed
                seed = seed_list[idx]
            t_branch = int(rng.integers(args.branch_min, args.branch_max + 1))
            result, t_ai, frames = run_episode(seed, members, args.device, args.kind, args.size, task, t_branch, args.takeover, args.miss_wait)
            if result == "teacher_ok":
                for frame in frames:
                    ds.add_frame(frame)
                ds.save_episode()
                log["kept"].append({"seed": seed, "ai_steps": t_ai, "frames": len(frames)})
            else:
                log["skipped"].append({"seed": seed, "result": result, "ai_steps": t_ai})
            n = {k: sum(1 for s in log["skipped"] if s["result"] == k)
                 for k in ("ai_ok", "no_branch", "no_miss", "no_close", "teacher_fail", "teacher_slow", "teacher_nolift", "teacher_in_bowl", "object_lost")}
            print(f"seed {seed}: {result} (AI lái {t_ai} bước, thầy {len(frames)} khung) | đã ghi {len(log['kept'])}/{args.episodes}, "
                  f"AI tự xong {n['ai_ok']}, không tách được {n['no_branch']}, không hụt {n['no_miss']}, không khép {n['no_close']}, thầy hỏng {n['teacher_fail']}, thầy lòng vòng "
                  f"{n['teacher_slow']}, thầy không kẹp-nâng {n['teacher_nolift']}, vật đã trong bát {n['teacher_in_bowl']}, vật văng ngoài tầm {n['object_lost']}, {time.time() - t0:.0f} s",
                  flush=True)
            seed += args.seed_step
    finally:
        ds.finalize()
        log.update(policy=args.policy, takeover=args.takeover, n_action_steps=args.n_action_steps, seed_start=args.seed_start, seed_step=args.seed_step, seed_file=args.seed_file, kind=args.kind, size=args.size, task=task, cameras=list(cameras), env_state=env_state,
                   branch=[args.branch_min, args.branch_max], seconds=round(time.time() - t0))
        (Path(args.root) / "dagger_log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
    print(f"Xong: {len(log['kept'])} ván -> {args.root}")


if __name__ == "__main__":
    main()

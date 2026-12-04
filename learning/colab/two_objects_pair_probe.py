"""So sánh thầy và model trên MỘT bố cục hai vật, theo từng lệnh, để tìm chỗ model lệch thầy đầu tiên.

Mỗi (bố cục, lệnh) chạy ba chế độ, cùng seed nhiễu của model:
    teacher   thầy viết tay lái cả ván (mốc so sánh)
    model     SmolVLA tự lái (giới hạn 500 bước)
    takeover  SmolVLA lái, thầy tiếp quản đúng lúc model ra lệnh khép đầu (như `eval_policy --teacher-before-close`)
Mỗi dòng in: ok, số bước, số bước hai hàm cùng chạm vật, độ nâng tối đa của vật (mm), lệch đầu kẹp - vật lúc khép đầu (x, y, z, mm),
bước cuối còn kẹp, bước thầy tiếp quản. `takeover` ok mà `model` hỏng nghĩa là lỗi nằm ở đoạn tiếp cận trước lúc khép.

    cd /content && python sim_engine/learning/colab/two_objects_pair_probe.py <thư mục pretrained_model> 8000,8001
(đứng ở thư mục cha của sim_engine/ và đặt PYTHONPATH=. nếu cần; seed 8000+ là bố cục train, 9000+ là bố cục chấm)
"""
import sys, numpy as np, torch
from sim_engine.learning import two_objects as T
from sim_engine.learning.dagger import make_teacher
ck, seeds = sys.argv[1], [int(s) for s in sys.argv[2].split(',')]
fn = T.policy_step_fn(ck, 'cuda', 10)
def run(lay, tg, mode):
    torch.manual_seed(0); np.random.seed(0)
    fn.command = T.COMMANDS[tg]; fn.reset()
    env, opt = T.make_env(lay, tg, images=(mode != 'teacher'))
    obs, info = env.reset(seed=0, options=opt)
    z0 = float(info['box_pos'][2]); gs = 0; ml = 0.0; lg = None; ce = None; tk = None
    teacher = make_teacher(env) if mode == 'teacher' else None
    for t in range(500):
        if teacher is None:
            a = fn(env, obs)
            if mode == 'takeover' and a[5] < 0: teacher = make_teacher(env); tk = t + 1
        if teacher is not None: a = teacher.select_action({'state': obs['state'], 'images': {}, 'task': ''})
        obs, _, _, tr, info = env.step(a)
        if env._grasped: gs += 1; lg = t + 1; ml = max(ml, float(info['box_pos'][2]) - z0)
        if ce is None and a[5] < 0: ce = [round(float(v) * 1000) for v in np.asarray(info['ee_pos']) - np.asarray(info['box_pos'])]
        if info.get('success') or tr: break
    env.close()
    return dict(ok=bool(info.get('success')), steps=t + 1, grasp_steps=gs, max_lift_mm=round(ml * 1000), close_err_mm=ce, last_grasp=lg, takeover=tk)
for s in seeds:
    lay = T.layout_for_seed(s)
    for tg in ('box', 'ball'):
        for mode in ('teacher', 'model', 'takeover'):
            print('P2', s, tg, mode, run(lay, tg, mode), flush=True)

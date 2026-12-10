"""Kiểm góc B trước khi thuê GPU: cặp cùng bố cục khác lệnh, ảnh rear (rearcam_b) + wrist, vật thầy thực sự gắp, bố cục biên.

Chạy ở thư mục cha của sim_engine/: python -m sim_engine.learning.cam_demo_check [thư mục ra]. Ra layout<seed>.png (rear trên, wrist dưới, hai lệnh), layout<seed>_<lệnh>.mp4, report.json."""
import os
os.environ.setdefault('SIM_REAR_CAM', 'b')
import contextlib, io, json, math, sys
import cv2, numpy as np
from sim_engine import config
from sim_engine.learning import sim_setup, two_objects as T
from sim_engine.learning.camera_variants import VARIANTS
from sim_engine.policies import default_policy

OUT = sys.argv[1] if len(sys.argv) > 1 else 'D:/vla/cam_b/report/demo_check'; os.makedirs(OUT, exist_ok=True)
cam = VARIANTS['b']
pos = np.array(cam['pos']); x = np.array(cam['xyaxes'][:3]); y = np.array(cam['xyaxes'][3:]); z = np.cross(x, y)
def proj(p, W=sim_setup.IMAGE_W, H=sim_setup.IMAGE_H):
    d = np.array(p) - pos; xc, yc, zc = d @ x, d @ y, -(d @ z)
    f = (H / 2) / math.tan(math.radians(cam['fovy']) / 2)
    return W / 2 + f * xc / zc, H / 2 - f * yc / zc

def margin(layout):
    m = []
    for k in ('box', 'ball'):
        u, v = proj([layout[k][0], layout[k][1], 0.44]); m.append(min(u, sim_setup.IMAGE_W - u, v, sim_setup.IMAGE_H - v))
    return min(m)

seeds = list(range(8000, 8200))
mg = {s: margin(T.layout_for_seed(s)) for s in seeds}
edge = sorted(seeds, key=lambda s: mg[s])[:4]                    # 4 bố cục có vật gần mép ảnh nhất
normal = [8000, 8001, 8002]
picked = normal + [s for s in edge if s not in normal]
print('bố cục chọn:', picked, '| lề (px) nhỏ nhất của từng bố cục:', {s: round(mg[s]) for s in picked})

def run(layout, target):
    task = T.COMMANDS[target]
    env, opt = T.make_env(layout, target, images=True)
    pol = default_policy(env); obs, _ = env.reset(seed=0, options=opt); pol.reset()
    rear, wrist, info = [], [], {}
    start = {k: env.data.xpos[env._box_body].copy() for k in ()}
    pos0 = T.positions(env)
    for t in range(config.MAX_EPISODE_STEPS):
        with contextlib.redirect_stdout(io.StringIO()):
            a = pol.select_action({'state': obs['state'], 'images': {}, 'task': task})
        fr = sim_setup.to_frame(env, obs, a, task, ('rear', 'wrist'))
        rear.append(fr['observation.images.rear'][..., ::-1]); wrist.append(fr['observation.images.wrist'][..., ::-1])
        obs, _, _, tr, info = env.step(a)
        if tr or pol._phase > 10: break
    pos1 = T.positions(env); inb = T.in_bowl(env)
    moved = {k: round(float(np.linalg.norm((pos1[k] - pos0[k])[:2])) * 100, 1) for k in pos0}     # cm vật dịch ngang
    ok = bool(info.get('success'))
    env.close()
    return dict(ok=ok, steps=t + 1, moved_cm=moved, in_bowl={k: bool(v) for k, v in inb.items()}), rear, wrist

def sheet(rear, wrist, label, n=6):
    idx = np.linspace(0, len(rear) - 1, n).round().astype(int)
    top = np.hstack([cv2.putText(rear[i].copy(), f't={i}', (4, 14), 0, 0.45, (255, 255, 255), 1) for i in idx])
    bot = np.hstack([wrist[i] for i in idx])
    img = np.vstack([top, bot]); img = cv2.copyMakeBorder(img, 22, 0, 0, 0, cv2.BORDER_CONSTANT, value=(30, 30, 30))
    return cv2.putText(img, label, (6, 16), 0, 0.55, (255, 255, 255), 1)

report = {}
for s in picked:
    lay = T.layout_for_seed(s)
    rows, rec = [], {}
    for tg in ('box', 'ball'):
        res, rear, wrist = run(lay, tg)
        rec[tg] = res
        rows.append(sheet(rear, wrist, f'bo cuc {s} | lenh: {T.COMMANDS[tg]} | ok={res["ok"]} {res["steps"]} buoc | vat dich ngang cm {res["moved_cm"]} | trong bat {res["in_bowl"]}'))
        h, w = rear[0].shape[:2]
        vw = cv2.VideoWriter(f'{OUT}/layout{s}_{tg}.mp4', cv2.VideoWriter_fourcc(*'mp4v'), 30, (w * 2, h))
        for a, b in zip(rear, wrist): vw.write(np.hstack([a, b]))
        vw.release()
    cv2.imwrite(f'{OUT}/layout{s}.png', np.vstack(rows))
    report[s] = {'margin_px': round(mg[s]), 'box_xy': lay['box'], 'ball_xy': lay['ball'], **rec}
    print(s, 'lề', round(mg[s]), {tg: (rec[tg]['ok'], rec[tg]['moved_cm']) for tg in rec})
json.dump(report, open(f'{OUT}/report.json', 'w'), indent=1, default=float)

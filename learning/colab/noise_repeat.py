"""Đo nhiễu giữa các lần train (2026-12-03): train LẠI am360 thêm hai lần (seed 3000, 4000) + chấm hộp cho am360r.

Chạy trong kernel Colab đã có hàm của mục 1c (bg, wait_for, unzip, merge, train; biến T, D, VLA):
    exec(open('/content/sim_engine/learning/colab/noise_repeat.py', encoding='utf-8').read())
Cùng dữ liệu và cấu hình với am360 / am360r (demo v2 + 180 ván cũ + 180 ván mới "after-miss"); chỉ khác `--seed`.
Kết quả: eval/full_am360{s3,s4}_{ball,box}.json, eval/full_am360r_box.json. Việc nào xong rồi thì được bỏ qua (chạy lại an toàn).
"""
import os
BASE, OLD, AM = 'so101_bbv2_rearwrist', 'so101_ballrecover_v2', 'so101_ballrec3am'
START = f'{T}/act_rearwrist_bbv2_colab/checkpoints/020000/pretrained_model'
SEEDS = {'am360s3': 3000, 'am360s4': 4000}
parts = lambda n: [f'{n}_p{k}' for k in range(6)]
prep = [f'[ -d {D}/{BASE} ] || {{ {unzip(BASE)}; }}', unzip(f'{OLD}_p[0-5]'), unzip(f'{AM}_p[0-5]'),
        merge('so101_bbv2_recover_am360', [BASE] + parts(OLD) + parts(AM))]
ev = lambda tag, kind, nm: (f'[ -f {VLA}/eval/full_{tag}_{nm}.json ] || python -m sim_engine.learning.eval_policy '
                            f'--policy {T}/act_bbv2_recover_{tag}_colab/checkpoints/020000/pretrained_model --kind {kind} '
                            f'--name {tag}_{nm} --out {VLA}/eval/full_{tag}_{nm}.json > /content/full_{tag}_{nm}.log 2>&1')
done = lambda tag: os.path.exists(f'{T}/act_bbv2_recover_{tag}_colab/checkpoints/020000/pretrained_model/model.safetensors')
bg('ev_am360r_box', [ev('am360r', 'box', 'box')])                       # chấm hộp am360r: chỉ cần CPU, chạy ngay
prev = None
for tag, seed in SEEDS.items():
    out = f'{T}/act_bbv2_recover_{tag}_colab'
    bg(f'tr_{tag}', ['echo đã train xong, bỏ qua'] if done(tag) else [*([wait_for(prev)] if prev else []), *prep,
        *train('act_finetune', out, 'so101_bbv2_recover_am360', f'--policy.path={START} --steps=20000 --save_freq=10000 --seed={seed}')])
    bg(f'ev_{tag}_ball', [wait_for(f'tr_{tag}'), ev(tag, 'sphere', 'ball')])
    bg(f'ev_{tag}_box', [wait_for(f'tr_{tag}'), ev(tag, 'box', 'box')])
    prev = f'tr_{tag}'                                                  # lần train sau chờ lần trước (cùng một GPU)

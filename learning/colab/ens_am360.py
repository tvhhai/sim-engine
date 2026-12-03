"""Gộp 4 checkpoint am360 (trung bình action) để giảm phương sai giữa các lần train (2026-12-03), bóng và hộp, 774 seed.

Chạy trong kernel Colab đã có hàm của mục 1b-1c (bg, wait_for; biến T, VLA):
    exec(open('/content/sim_engine/learning/colab/ens_am360.py', encoding='utf-8').read())
Bốn checkpoint cùng dữ liệu, cùng cấu hình, chỉ khác seed train (am360 1000, am360r 2000, am360s3 3000, am360s4 4000); `eval_policy --policy a b c d`
chạy cả bốn mạng trên cùng quan sát rồi lấy trung bình action. Chia N phần song song (`--shard`), gộp bằng `merge_eval`.
Kết quả: eval/full_am360ens4_{ball,box}.json. Việc nào có file kết quả rồi thì bỏ qua (chạy lại an toàn).
So sánh: bóng bốn lần riêng lẻ 515 / 478 / 477 / 493 (trung bình 491), hộp 678 / 640 / 646 / 632 (trung bình 649).
"""
import os
N = 4
TAGS = ['am360', 'am360r', 'am360s3', 'am360s4']
CKS = ' '.join(f'{T}/act_bbv2_recover_{t}_colab/checkpoints/020000/pretrained_model' for t in TAGS)
for kind, nm in (('sphere', 'ball'), ('box', 'box')):
    name = f'am360ens4_{nm}'
    for k in range(N):
        bg(f'ev_{name}_s{k}', [f'[ -f {VLA}/eval/full_{name}_s{k}.json ] || python -m sim_engine.learning.eval_policy --policy {CKS} --kind {kind} '
                               f'--name {name} --shard {k}/{N} --out {VLA}/eval/full_{name}_s{k}.json > /content/full_{name}_s{k}.log 2>&1'])
    bg(f'ev_{name}', [*(wait_for(f'ev_{name}_s{k}') for k in range(N)),
                      f'[ -f {VLA}/eval/full_{name}.json ] || python -m sim_engine.learning.merge_eval --out {VLA}/eval/full_{name}.json '
                      + ' '.join(f'{VLA}/eval/full_{name}_s{k}.json' for k in range(N))])
print('CPU:', os.cpu_count(), '| 8 tiến trình chạy song song (4 bóng + 4 hộp)')

"""Chấm SmolVLA 30k trên đủ 774 seed HỘP, chia 4 phần chạy song song (mốc công bằng với ACT; trước đây chỉ có 100 seed validation, sai số ±4,9 điểm).

Chạy trong kernel Colab đã có hàm của mục 1c (bg, wait_for; biến T, VLA):
    exec(open('/content/sim_engine/learning/colab/smolvla_774.py', encoding='utf-8').read())
Checkpoint: SmolVLA 30k mở khoá phần nhìn, camera rear + cổ tay, train trên hộp (so101_box4_rearwrist), `--n-action-steps 10` như lần chấm 73/100.
Vì sao chia phần: chấm là vòng lặp CPU (MuJoCo) + GPU (mạng) chạy một ván một lúc; một tiến trình chỉ dùng ~1 nhân và GPU ~12 %, ~3 giờ.
Chia 4 phần (`eval_policy --shard k/4`, seed thứ k, k+4, ...) chạy song song rồi gộp bằng `learning/merge_eval.py`; mỗi ván có torch seed riêng nên
kết quả giống chạy một mạch. Việc `ev_sv30_box` cũ (một tiến trình) bị dừng trước khi chạy lại.
Chỉ hộp: checkpoint này chưa train trên bóng. Kết quả: eval/full_sv30_box.json (gộp) và eval/full_sv30_box_s{0..3}.json (các phần). Mốc 774: ACT v2 ck 20k hộp 652, bốn lần am360 trung bình 649.
"""
import os, subprocess
N = 4
SV30 = f'{T}/smolvla_rear_unfrozen_colab/checkpoints/030000/pretrained_model'
subprocess.run("pkill -f 'ev_sv30_box.sh'; pkill -f 'name sv30_box --out'", shell=True)       # dừng lần chấm một tiến trình
shard = lambda k: (f'[ -f {VLA}/eval/full_sv30_box_s{k}.json ] || python -m sim_engine.learning.eval_policy --policy {SV30} --kind box '
                   f'--n-action-steps 10 --name sv30_box --shard {k}/{N} --out {VLA}/eval/full_sv30_box_s{k}.json > /content/full_sv30_box_s{k}.log 2>&1')
for k in range(N):
    bg(f'ev_sv30_box_s{k}', [f'[ -f {SV30}/model.safetensors ]', shard(k)])
bg('ev_sv30_box', [*(wait_for(f'ev_sv30_box_s{k}') for k in range(N)),
                   f'[ -f {VLA}/eval/full_sv30_box.json ] || python -m sim_engine.learning.merge_eval --out {VLA}/eval/full_sv30_box.json '
                   + ' '.join(f'{VLA}/eval/full_sv30_box_s{k}.json' for k in range(N))])

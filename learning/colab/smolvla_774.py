"""Chấm SmolVLA 30k trên đủ 774 seed HỘP (mốc công bằng với ACT; trước đây chỉ có 100 seed validation, sai số ±4,9 điểm).

Chạy trong kernel Colab đã có hàm của mục 1c (bg, wait_for; biến T, VLA):
    exec(open('/content/sim_engine/learning/colab/smolvla_774.py', encoding='utf-8').read())
Checkpoint: SmolVLA 30k mở khoá phần nhìn, camera rear + cổ tay, train trên hộp (so101_box4_rearwrist), `--n-action-steps 10` như lần chấm 73/100.
Chờ `tr_am360s4` xong (cùng một GPU với các lần train ACT); nếu không có việc đó trong kernel thì bỏ dòng wait_for.
Chỉ hộp: checkpoint này chưa train trên bóng (bóng 30-38/100 là của nhánh v2 khác). Kết quả: eval/full_sv30_box.json. Mốc 774: ACT v2 ck 20k hộp 652, am360 678.
"""
import os
SV30 = f'{T}/smolvla_rear_unfrozen_colab/checkpoints/030000/pretrained_model'
bg('ev_sv30_box', [*([wait_for('tr_am360s4')] if os.path.exists('/content/tr_am360s4.sh') else []),
                   f'[ -f {SV30}/model.safetensors ]',
                   f'[ -f {VLA}/eval/full_sv30_box.json ] || python -m sim_engine.learning.eval_policy --policy {SV30} --kind box '
                   f'--n-action-steps 10 --name sv30_box --out {VLA}/eval/full_sv30_box.json > /content/full_sv30_box.log 2>&1'])

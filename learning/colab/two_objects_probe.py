"""Thăm dò SmolVLA 30k trên cảnh hai vật: 2 bố cục (A, B) x 2 lệnh (hộp, bóng) = 4 lượt, chưa thu demo mới.

Chạy trong kernel Colab đã có `bg` và biến T, VLA (ô chuẩn bị của so101_lenh_colab.ipynb):
    exec(open('/content/sim_engine/learning/colab/two_objects_probe.py', encoding='utf-8').read())
Checkpoint SmolVLA 30k chỉ học hộp (lệnh "red box"), nên lệnh bóng là phép thử ngoài phân phối: kết quả cho biết model có đổi hành vi theo lệnh không.
Kết quả: eval/two_sv30_probe.json (từng lượt: đạt, tay chọn vật nào, vật kia có vào bát không), xem bằng ô đọc kết quả trong notebook.
"""
SV30 = f'{T}/smolvla_rear_unfrozen_colab/checkpoints/030000/pretrained_model'
bg('two_probe', [f'[ -f {SV30}/model.safetensors ]',
                 f'python -m sim_engine.learning.two_objects --policy {SV30} --n-action-steps 10 --layouts A,B '
                 f'--out {VLA}/eval/two_sv30_probe.json'])

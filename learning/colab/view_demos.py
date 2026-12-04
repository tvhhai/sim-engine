"""Xem trực quan bộ demo hai vật: mỗi HÀNG là một bố cục (seed), nửa trái = ván "gắp hộp", nửa phải = ván "gắp bóng";
mỗi ván lấy 5 khung đều nhau theo thời gian của camera rear (từ lúc bắt đầu tới lúc xong). Chạy trong kernel Colab đã có TWO, D:
    exec(open('/content/sim_engine/learning/colab/view_demos.py', encoding='utf-8').read())
Dataset LeRobot lưu mỗi ván là một đoạn trong file video chung; `ds[chỉ_số_khung]` giải mã đúng khung đó.
Thứ tự ván trong dataset = thứ tự trong record_log.json (seed, lệnh) nên gắn nhãn được.
"""
import json
import numpy as np
import matplotlib.pyplot as plt
from lerobot.datasets.lerobot_dataset import LeRobotDataset

CAMERA = 'observation.images.rear'          # đổi thành observation.images.wrist để xem camera cổ tay
N_FRAMES = 5                                # số khung mỗi ván
root = f'{D}/{TWO}'
ds = LeRobotDataset(f'local/{TWO}', root=root, video_backend='pyav')
log = json.load(open(f'{root}/record_log.json'))['kept']      # [{seed, command, frames}, ...] theo đúng thứ tự ván
assert len(log) == ds.meta.total_episodes, (len(log), ds.meta.total_episodes)

def episode_frames(i):
    """N_FRAMES khung đều nhau của ván số i (ảnh HxWx3)."""
    ep = ds.meta.episodes[i]
    lo, hi = ep['dataset_from_index'], ep['dataset_to_index'] - 1
    picks = np.linspace(lo, hi, N_FRAMES).round().astype(int)
    return [ds[int(k)][CAMERA].permute(1, 2, 0).numpy().clip(0, 1) for k in picks]

by_layout = {}                               # seed -> {'box': số_thứ_tự_ván, 'ball': số_thứ_tự_ván}
for i, row in enumerate(log):
    by_layout.setdefault(row['seed'], {})[row['command']] = i
seeds = sorted(by_layout)
fig, axes = plt.subplots(len(seeds), 2 * N_FRAMES, figsize=(2 * N_FRAMES * 1.6, len(seeds) * 1.25))
for r, seed in enumerate(seeds):
    for half, cmd in enumerate(('box', 'ball')):
        i = by_layout[seed].get(cmd)
        frames = episode_frames(i) if i is not None else [np.zeros((10, 10, 3))] * N_FRAMES
        for c, img in enumerate(frames):
            ax = axes[r, half * N_FRAMES + c]
            ax.imshow(img); ax.axis('off')
        axes[r, half * N_FRAMES].set_title(f'{seed} · gắp {"hộp" if cmd == "box" else "bóng"}', fontsize=7, loc='left', pad=1)
plt.subplots_adjust(wspace=0.02, hspace=0.25, left=0.01, right=0.99, top=0.995, bottom=0.005)
plt.show()
print(f'{ds.meta.total_episodes} ván, {len(seeds)} bố cục; mỗi ván {N_FRAMES} khung (đầu → cuối), camera {CAMERA.split(".")[-1]}')

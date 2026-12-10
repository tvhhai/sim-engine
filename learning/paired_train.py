"""Fine-tune riêng cho vòng 10k: mỗi batch 16 gồm một bộ bốn lệnh ở đoạn rẽ."""
import json
import os
from functools import partial
from pathlib import Path

import numpy as np
import torch
from lerobot.datasets.sampler import EpisodeAwareSampler

from . import sim_setup
from .turn_manifest import actions_by_episode, signature


def prepare(dataset, manifest, recovery):
    """Đối chiếu toàn chuỗi action trước khi đổi ID episode thành chỉ số khung."""
    import pandas as pd

    actions = actions_by_episode(dataset)
    meta = pd.concat(pd.read_parquet(f) for f in (dataset/"meta/episodes").rglob("*.parquet")).set_index("episode_index")
    signatures = {i: (str(meta.loc[i, "tasks"][0]), signature(a)) for i, a in actions.items()}
    layouts = json.loads(manifest.read_text())
    source = sorted((ep for group in layouts for ep in group["episodes"]), key=lambda e: e["source_episode"])
    expected = [(e["task"], e["sha256"]) for e in source]
    # Hai bố cục có thể trùng cả nhãn lẫn action nhưng ảnh khác. Khớp cả dãy
    # theo thứ tự nguồn, cho phép ván 8047 đã được cắt trong bộ gộp.
    candidates = []
    for start, key in signatures.items():
        if key != expected[0]:
            continue
        for offsets in ([e["source_episode"] for e in source], range(len(source))):
            ids = [start + delta for delta in offsets]
            if all(signatures.get(i) == ref for i, ref in zip(ids, expected)):
                candidates.append(ids)
    if len(candidates) != 1:
        raise ValueError(f"Cần xác định duy nhất dãy 796 demo theo thứ tự nguồn, tìm thấy {len(candidates)}")
    by_source = {e["source_episode"]: i for e, i in zip(source, candidates[0])}
    groups = []
    for group in layouts:
        centers = []
        for ep in group["episodes"]:
            i = by_source[ep["source_episode"]]
            t = group["turn"]
            if t < 4 or t + 4 + 50 > len(actions[i]):
                raise ValueError(f"Đoạn rẽ ngoài biên episode {i}")
            centers.append(int(meta.loc[i, "dataset_from_index"]) + t)
        groups.append(centers)
    total = len(actions)
    recovery_actions = actions_by_episode(recovery)
    starts = []
    for j, a in recovery_actions.items():
        i = total-len(recovery_actions)+j
        if not np.array_equal(a, actions[i]):
            raise ValueError(f"Đoạn sửa {j} không khớp cuối bộ train")
        starts.append([int(meta.loc[i, "dataset_from_index"]), int(meta.loc[i, "dataset_to_index"])])
    idx = dict(groups=groups, recovery=starts, frames=int(meta.length.sum()))
    if len(groups) != 199 or len(set(np.ravel(groups))) != 796 or not starts:
        raise ValueError("Thiếu bố cục hoặc demo sửa lỗi")
    (dataset/"turn_index.json").write_text(json.dumps(idx))
    return idx


class PairedSampler(EpisodeAwareSampler):
    def __init__(self, *args, index, **kwargs):
        super().__init__(*args, **kwargs)
        if len(self) != index["frames"] or self._absolute_to_relative is not None:
            raise ValueError("Sampler cần toàn bộ dataset, giữ nguyên chỉ số khung")
        self.groups = np.asarray(index["groups"])
        self.recovery = np.asarray(index["recovery"])

    def _iter_epoch(self, epoch, start):
        # Dựng cùng lịch cho cả epoch để nối từ checkpoint tại đúng vị trí.
        order = torch.randperm(len(self), generator=self._epoch_generator(epoch)).numpy()
        rng = np.random.default_rng([self.seed, epoch, 15000])
        batches = len(order)//16
        layout_ids = np.concatenate([rng.permutation(len(self.groups)) for _ in range(batches//len(self.groups)+1)])[:batches]
        blocks = order[:batches*16].reshape(-1, 16)
        blocks[:, :4] = self.groups[layout_ids] + rng.integers(-4, 5, size=(batches, 1))
        intervals = self.recovery[rng.integers(len(self.recovery), size=batches)]
        blocks[:, 4] = rng.integers(intervals[:, 0], intervals[:, 1])
        return map(int, order[start:])


def check_batch(root, index):
    """Đọc thử đúng bốn lệnh, một đoạn sửa và cả hai camera trước khi cấp GPU train."""
    from itertools import islice
    from lerobot.datasets.lerobot_dataset import LeRobotDataset
    from .four_objects import COMMANDS, IDS

    ds = LeRobotDataset(f"local/{root.name}", root=root, video_backend="pyav",
                        delta_timestamps={"action": [j/30 for j in range(50)]})
    sampler = PairedSampler(ds.meta.episodes["dataset_from_index"], ds.meta.episodes["dataset_to_index"],
                            index=index, episode_indices_to_use=ds.episodes, shuffle=True, seed=1000,
                            absolute_to_relative_idx=ds.absolute_to_relative_idx)
    indices = list(islice(sampler, 16))
    batch = [ds[i] for i in indices]
    if [f["task"] for f in batch[:4]] != [COMMANDS[k] for k in IDS]:
        raise ValueError("Bốn khung ở đoạn rẽ sai nhãn lệnh")
    if not any(lo <= indices[4] < hi for lo, hi in index["recovery"]):
        raise ValueError("Khung thứ năm nằm ngoài demo sửa")
    for frame in batch:
        if frame["action"].shape != (50, 6) or not torch.isfinite(frame["action"]).all():
            raise ValueError("Chuỗi action sai kích thước hoặc chứa giá trị lỗi")
        for cam in ("rear", "wrist"):
            view = frame["observation.images."+cam]
            if view.shape != (3, sim_setup.IMAGE_H, sim_setup.IMAGE_W) or not view.std() > 0.01:
                raise ValueError(f"Khung hình lỗi ở camera {cam}")
    print("Đã đọc batch 16 mẫu, đúng bốn lệnh, hai camera và chuỗi 50 action", flush=True)


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["prepare"]:
        root, manifest, recovery = map(Path, sys.argv[2:])
        check_batch(root, prepare(root, manifest, recovery))
    else:
        from lerobot.scripts import lerobot_train
        class StepTracker(lerobot_train.MetricsTracker):
            def __str__(self):
                return f"paired_step={self.steps} {super().__str__()}"

        root = Path(os.environ["PAIRED_DATASET"])
        if f"--dataset.root={root}" not in sys.argv:
            raise ValueError("Sai đường dẫn dataset đã kiểm tra")
        index = json.loads((root/"turn_index.json").read_text())
        lerobot_train.EpisodeAwareSampler = partial(PairedSampler, index=index)
        lerobot_train.MetricsTracker = StepTracker
        print(f"Sampler 4 lệnh + 1 sửa lỗi + 11 khung thường; {len(index['groups'])} bố cục", flush=True)
        lerobot_train.main()

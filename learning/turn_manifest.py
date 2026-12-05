"""Xác định thời điểm lệnh xoay của thầy bắt đầu khác nhau trong từng bộ bốn."""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from .four_objects import COMMANDS, IDS


def actions_by_episode(root):
    parts = [pd.read_parquet(p, columns=["episode_index", "frame_index", "action"])
             for p in sorted((root / "data").rglob("*.parquet"))]
    return {int(i): np.stack(g.sort_values("frame_index").action).astype("<f4")
            for i, g in pd.concat(parts).groupby("episode_index")}


def signature(actions):
    return hashlib.sha256(actions.tobytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", type=Path)
    p.add_argument("shards", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    actions = actions_by_episode(args.dataset)
    logs = [r for j in range(10) for r in json.loads(
        (args.shards / f"so101_four_rearwrist_p{j}" / "record_log.json").read_text())["kept"]]
    meta = pd.concat(pd.read_parquet(f) for f in (args.dataset/"meta/episodes").rglob("*.parquet")).set_index("episode_index")
    groups = defaultdict(dict)
    for i, row in enumerate(logs):
        seed, target = row["seed"], row["command"]
        if list(meta.loc[i, "tasks"]) != [COMMANDS[target]] or len(actions[i]) != row["frames"]:
            raise ValueError(f"Sai thứ tự episode {i}")
        if (seed, target) != (8047, "red_box"):
            groups[seed][target] = i
    manifest = []
    for seed, group in sorted(groups.items()):
        seq = [actions[group[t]] for t in IDS]
        close = min(int(np.flatnonzero(a[:, 5] < 0)[0]) for a in seq)
        # So bốn action khớp xoay ở cùng bước; bỏ chuyển động chung khi tay mới nâng.
        turn = int(np.flatnonzero(np.ptp([a[:close, 0] for a in seq], axis=0) > .06)[0])
        manifest.append(dict(seed=seed, turn=turn, episodes=[dict(source_episode=group[t], task=COMMANDS[t], sha256=signature(a))
                                                            for t, a in zip(IDS, seq)]))
    if len(manifest) != 199 or sum(len(g) for g in groups.values()) != 796:
        raise ValueError("Bộ nguồn không khớp 199 bố cục chuẩn")
    args.output.write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()

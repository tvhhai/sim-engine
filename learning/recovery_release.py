"""Gộp lô sửa 16 + 32, kiểm từng ván và từng khung video trước khi đóng ZIP."""
import argparse
import hashlib
import json
import shutil
import tempfile
import zipfile
import sys
from collections import Counter
from pathlib import Path

import av
import numpy as np
import pandas as pd

from . import sim_setup


def read_tables(root):
    def read(folder):
        return pd.concat(pd.read_parquet(p) for p in sorted(folder.rglob("*.parquet")))
    return (read(root/"meta/episodes").set_index("episode_index").sort_index(),
            read(root/"data").sort_values("index"), pd.read_parquet(root/"meta/tasks.parquet"))


def camera_frames(root, meta, camera):
    """Băm ảnh đã giải mã, kiểm timestamp ở cả đầu và cuối từng ván."""
    key = "videos/observation.images." + camera
    result = {}
    for (chunk, file), episodes in meta.groupby([key+"/chunk_index", key+"/file_index"]):
        path = root/key/f"chunk-{chunk:03}"/f"file-{file:03}.mp4"
        with av.open(str(path)) as stream:
            frames = iter(stream.decode(video=0))
            count = 0
            for i, e in episodes.sort_values(key+"/from_timestamp").iterrows():
                assert round(e[key+"/from_timestamp"]*30) == count
                digest = hashlib.sha256()
                for _ in range(int(e.length)):
                    fr = next(frames)
                    assert abs(fr.time*30-count) < 0.5 and (fr.width, fr.height) == (sim_setup.IMAGE_W, sim_setup.IMAGE_H)
                    digest.update(fr.to_ndarray(format="rgb24").tobytes())
                    count += 1
                assert round(e[key+"/to_timestamp"]*30) == count
                result[i] = digest.digest()
            assert next(frames, None) is None
    return [result[i] for i in range(len(meta))]


def inspect(root, rows):
    meta, data, tasks = read_tables(root)
    kept = sorted((r for r in rows if "episode" in r), key=lambda r: r["episode"])
    info = json.loads((root/"meta/info.json").read_text())
    assert info["fps"] == 30 and info["total_frames"] == len(data)
    assert len(meta) == len(kept) == info["total_episodes"]
    assert np.array_equal(data["index"], np.arange(len(data)))
    fingerprints = []
    for i, r in enumerate(kept):
        e = meta.loc[i]
        frames = data.iloc[int(e.dataset_from_index):int(e.dataset_to_index)]
        task = "Pick up the red " + ("box" if r["kind"] == "box" else "ball") + " and place it in the bowl"
        assert r["episode"] == i and list(e.tasks) == [task]
        assert len(frames) == r["frames"] == e.length and len(frames) <= 400
        assert (frames.episode_index == i).all() and (frames.task_index == tasks.loc[task, "task_index"]).all()
        assert np.array_equal(frames.frame_index, np.arange(len(frames)))
        assert np.allclose(frames.timestamp, frames.frame_index / 30, atol=1e-5)
        assert r["result"] == "teacher_ok" and r["in_bowl"] and r["grasp_steps"] > 0 and r["lift_mm"] >= 20
        assert r["old_error_mm"]-r["new_error_mm"] >= 2.999 and r["shift_mm"] >= 10
        digest = hashlib.sha256(task.encode())
        for field in ("observation.state", "action"):
            values = np.stack(frames[field])
            assert values.shape == (len(frames), 6) and np.isfinite(values).all()
            digest.update(values.tobytes())
        fingerprints.append(digest.digest())
    rear, wrist = (camera_frames(root, meta, cam) for cam in ("rear", "wrist"))
    assert all(a != b for a,b in zip(rear, wrist))
    return list(zip(fingerprints, rear, wrist))


def check_tail(dataset, recovery):
    """Đối chiếu toàn bộ 48 ván sau khi gộp và cắt ván 8047 ở bộ dùng để train."""
    source_meta, source_data, _ = read_tables(recovery)
    meta = pd.concat(pd.read_parquet(p) for p in (dataset/"meta/episodes").rglob("*.parquet"))
    tail = meta.sort_values("episode_index").tail(len(source_meta)).reset_index(drop=True)
    assert len(source_meta) == 48 and list(tail.length) == list(source_meta.length)
    assert [list(x) for x in tail.tasks] == [list(x) for x in source_meta.tasks]
    start = int(tail.episode_index.min())
    columns = ["episode_index", "frame_index", "action", "observation.state", "index"]
    data = pd.concat(pd.read_parquet(p, columns=columns, filters=[("episode_index", ">=", start)])
                     for p in (dataset/"data").rglob("*.parquet")).sort_values("index")
    assert np.array_equal(data.episode_index.to_numpy()-start, source_data.episode_index)
    assert np.array_equal(data.frame_index, source_data.frame_index)
    for field in ("action", "observation.state"):
        assert np.array_equal(np.stack(data[field]), np.stack(source_data[field]))
    for cam in ("rear", "wrist"):
        key = "videos/observation.images."+cam
        for suffix in ("/from_timestamp", "/to_timestamp"):
            assert np.allclose(tail[key+suffix], source_meta[key+suffix], atol=0.00001, rtol=0)
        def paths(root, rows):
            return [root/key/f"chunk-{int(c):03}"/f"file-{int(f):03}.mp4"
                    for c,f in zip(rows[key+"/chunk_index"],rows[key+"/file_index"])]
        for left,right in set(zip(paths(dataset,tail), paths(recovery,source_meta))):
            assert hashlib.sha256(left.read_bytes()).digest() == hashlib.sha256(right.read_bytes()).digest()
    print("Đủ 48 ván, khớp toàn bộ state, action, nhãn và video hai camera trong bộ train")


def main():
    from lerobot.datasets.aggregate import aggregate_datasets
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("pilot", "extra", "manifest", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    dest = args.out.resolve()
    archive = dest.with_suffix(".zip")
    if dest.exists() or archive.exists():
        raise FileExistsError(dest)
    rows, expected = [], []
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        root = Path(tmp)/dest.name
        for src, counts in [(args.pilot, (8,8)), (args.extra, (8,24))]:
            log = json.loads((src/"pilot_log.json").read_text())
            kept = [r for r in log if "episode" in r]
            assert Counter(r["kind"] for r in kept) == {"box":counts[0], "sphere":counts[1]}
            checked = inspect(src, log)
            for r in kept:
                r["episode"] += len(expected)
            rows.extend(log)
            expected.extend(checked)
        assert len({r["seed"] for r in rows}) == len(rows)
        assert len(set(expected)) == 48, "Có ván trùng toàn bộ action, state và ảnh"
        aggregate_datasets(["local/pilot","local/extra"], "local/"+dest.name,
                           roots=[args.pilot,args.extra], aggr_root=root, concatenate_videos=False)
        assert inspect(root, rows) == expected
        (root/"pilot_log.json").write_text(json.dumps(rows, indent=1))
        shutil.copyfile(args.manifest, root/"turn_groups.json")
        packed = Path(tmp)/archive.name
        with zipfile.ZipFile(packed, "w") as z:
            for p in sorted(root.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(root))
        with zipfile.ZipFile(packed) as z:
            assert z.testzip() is None
        packed.rename(archive)
        root.rename(dest)
    print("Đã kiểm đủ 48 ván và hai camera, SHA256", hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == "__main__":
    if sys.argv[1:2] == ["check-tail"]:
        check_tail(*(Path(v) for v in sys.argv[2:]))
    else:
        main()

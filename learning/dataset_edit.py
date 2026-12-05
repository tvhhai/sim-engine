"""Sửa dataset LeRobot cho bản train kế tiếp mà không ghi lại demo.

    python -m sim_engine.learning.dataset_edit drop <src> <dst> <episode> --task "<câu lệnh>" --length <số khung>
    python -m sim_engine.learning.dataset_edit pin-stats <dataset> <pretrained_model>

drop: chép <src> sang <dst> bỏ một ván (LeRobot dataset_tools.delete_episodes: đánh số lại ván, cắt lại video). Chỉ xoá khi ván đó đúng
là ván cần xoá (câu lệnh và số khung khớp), vì chỉ số ván đổi khi gộp dataset theo thứ tự khác. Dùng để bỏ ván đạt nhầm 8047 red_box
(episode 576 của so101_four_rearwrist, cũng là 576 trong so101_four_all_rearwrist vì bộ đó gộp so101_four_rearwrist đứng đầu): hộp tự
trượt vào bát ở bước 7, không có bước kẹp nào, dài 500 khung (audit outputs/b5k_demo_audit/bao_cao.md).
XOÁ SAU CÙNG, sau khi đã gộp: file video bị cắt lại không gộp tiếp được (thử ở máy 05/12, LeRobot 0.7: gộp four_v2 với ván DAgger lỗi
"non monotonically increasing dts"; gộp bản gốc rồi mới xoá thì đọc lại từng 7 khung của 6 ván quanh chỗ xoá khớp tuyệt đối).

pin-stats: ghi mean / std của observation.state và action trong checkpoint vào meta/stats.json của dataset (bản gốc giữ ở
meta/stats_dataset.json). Dataset mới có thêm demo phục hồi (tay ở những chỗ thầy chưa từng đi) có mean / std khác (chỉ riêng tập bốn
vật đã lệch bản 5k tới 11,4 ở mean của state), mà mạng đã học 5k bước theo thang của checkpoint. LeRobot 0.7.0 khi --resume tự giữ
thống kê trong checkpoint (lerobot_train.py: "On resume, the checkpoint's saved processor stats are authoritative"); ghim thêm vào
dataset để mọi đường khác đọc dataset (train mới từ checkpoint bằng --policy.path, phiên bản LeRobot khác, ckpt_tools same-data) cùng
một thang. SmolVLA chuẩn hoá state / action theo MEAN_STD, ảnh không chuẩn hoá (IDENTITY).
"""

import json
import shutil
import sys
from pathlib import Path

PINNED = ("observation.state", "action")


def episode_info(root, episode):
    from lerobot.datasets.lerobot_dataset import LeRobotDatasetMetadata
    meta = LeRobotDatasetMetadata(f"local/{Path(root).name}", root=root)
    ep = meta.episodes[int(episode)]
    return list(ep["tasks"]), int(ep["length"]), meta.total_episodes


def drop(src, dst, episode, task, length):
    tasks, n, total = episode_info(src, episode)
    if tasks != [task] or n != int(length):
        raise SystemExit(f"ván {episode} của {src} là {tasks}, {n} khung; cần [{task!r}], {length} khung: KHÔNG xoá")
    from lerobot.datasets.dataset_tools import delete_episodes
    from lerobot.datasets.lerobot_dataset import LeRobotDataset
    tmp = Path(f"{dst}.tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    delete_episodes(LeRobotDataset(f"local/{Path(src).name}", root=src), [int(episode)], output_dir=tmp, repo_id=f"local/{Path(dst).name}")
    tmp.rename(dst)
    info = json.loads((Path(dst) / "meta" / "info.json").read_text())
    print(f"đã bỏ ván {episode} ({tasks[0]}, {n} khung): {total} -> {info['total_episodes']} ván, {info['total_frames']} khung -> {dst}")


def pin_stats(dataset, pretrained_model):
    from safetensors.numpy import load_file
    model = Path(pretrained_model)
    pre = json.loads((model / "policy_preprocessor.json").read_text())
    files = [s["state_file"] for s in pre.get("steps", []) if s.get("registry_name") == "normalizer_processor" and s.get("state_file")]
    ck = load_file(str(model / files[0]))
    path = Path(dataset) / "meta" / "stats.json"
    backup = path.with_name("stats_dataset.json")
    if not backup.exists():
        shutil.copy2(path, backup)
    stats = json.loads(path.read_text())
    for feat in PINNED:
        for k in ("mean", "std"):
            old = stats[feat][k]
            stats[feat][k] = ck[f"{feat}.{k}"].astype(float).tolist()
            diff = max(abs(a - b) for a, b in zip(old, stats[feat][k]))
            print(f"{feat}.{k}: lệch tối đa giữa dataset và checkpoint {diff:.4f} -> dùng của checkpoint")
    path.write_text(json.dumps(stats, indent=4))


def main(argv):
    import argparse
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("drop")
    d.add_argument("src"); d.add_argument("dst"); d.add_argument("episode", type=int)
    d.add_argument("--task", required=True); d.add_argument("--length", type=int, required=True)
    s = sub.add_parser("pin-stats")
    s.add_argument("dataset"); s.add_argument("pretrained_model")
    a = p.parse_args(argv)
    if a.cmd == "drop":
        drop(a.src, a.dst, a.episode, a.task, a.length)
    else:
        pin_stats(a.dataset, a.pretrained_model)


if __name__ == "__main__":
    main(sys.argv[1:])

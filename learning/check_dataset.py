"""Kiểm tra dataset LeRobot vừa ghi có "chuẩn và sạch" chưa: python -m sim_engine.learning.check_dataset <root> [--expect-episodes N]

Các kiểm tra (mỗi cái in đạt / lỗi, thoát mã 1 nếu có lỗi):
  1. meta/info.json: codebase v3.0, fps = sim_setup.FPS, ảnh 480x640x3, không có trường lạ ngoài state / action / ảnh
  2. số ván và số khung khớp record_log.json; không có ván trùng seed
  3. mọi số trong state / action hữu hạn (không NaN / inf), nằm trong dải khớp hợp lý
  4. mỗi ván: timestamp tăng đều đúng 1/fps, frame_index 0..n-1, episode_index đúng, chỉ một task
  5. mỗi ván bắt đầu ở tư thế home (state đầu gần HOME) và kết thúc ở home (ván đủ phase 10)
  6. video: số khung đọc được của mỗi camera bằng số khung dữ liệu của ván (video ngắn hơn dữ liệu = lệch ảnh-hành động)
  7. action không đứng yên cả ván (phát hiện ván hỏng ghi nhầm)
Cần môi trường LeRobot (D:/vla/venv-lerobot).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

from .. import config
from . import sim_setup


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("root")
    parser.add_argument("--expect-episodes", type=int, default=None)
    parser.add_argument("--videos", choices=["all", "first", "none"], default="first", help="kiểm số khung video: tất cả ván / vài ván đầu / bỏ qua")
    args = parser.parse_args()
    root = Path(args.root)
    problems = []

    def check(ok, message):
        print(("  đạt " if ok else "  LỖI ") + message, flush=True)
        if not ok:
            problems.append(message)

    from lerobot.datasets.lerobot_dataset import LeRobotDataset
    info = json.loads((root / "meta" / "info.json").read_text(encoding="utf-8"))
    log = json.loads((root / "record_log.json").read_text(encoding="utf-8"))
    print(f"{root}: {info['total_episodes']} ván, {info['total_frames']} khung")
    check(info["codebase_version"].startswith("v3"), f"codebase_version {info['codebase_version']}")
    check(info["fps"] == sim_setup.FPS, f"fps {info['fps']} = {sim_setup.FPS}")
    cams = [k for k in info["features"] if k.startswith("observation.images.")]
    check(all(tuple(info["features"][k]["shape"]) == (sim_setup.IMAGE_H, sim_setup.IMAGE_W, 3) for k in cams), f"ảnh {sim_setup.IMAGE_W}x{sim_setup.IMAGE_H}: {cams}")
    extra = [k for k in info["features"] if not (k.startswith("observation.") or k in ("action", "timestamp", "frame_index", "episode_index", "index", "task_index"))]
    check(not extra, f"không có trường lạ {extra}")
    kept = log["kept"]
    check(info["total_episodes"] == len(kept), f"số ván {info['total_episodes']} = record_log {len(kept)}")
    check(info["total_frames"] == sum(k["frames"] for k in kept), f"số khung {info['total_frames']} = record_log {sum(k['frames'] for k in kept)}")
    key = lambda k: (k["seed"], k.get("command"))                                # bộ nhiều lệnh (SmolVLA): một bố cục ghi nhiều ván, mỗi lệnh một ván -> trùng khi cùng (seed, lệnh)
    check(len({key(k) for k in kept}) == len(kept), "không có seed (và lệnh) trùng")
    if args.expect_episodes is not None:
        check(info["total_episodes"] == args.expect_episodes, f"đủ {args.expect_episodes} ván")
    ds = LeRobotDataset("local/check", root=root)
    data = ds.hf_dataset.with_format("numpy")
    state, action = np.asarray(data["observation.state"]), np.asarray(data["action"])
    ep, fi, ts = np.asarray(data["episode_index"]), np.asarray(data["frame_index"]), np.asarray(data["timestamp"])
    check(bool(np.isfinite(state).all() and np.isfinite(action).all()), "state / action hữu hạn")
    check(bool((np.abs(action[:, :5]) <= 1.0 + 1e-6).all()), f"action 5 khớp trong [-1, 1] (max {np.abs(action[:, :5]).max():.3f})")
    home = np.degrees(np.asarray(config.HOME_QPOS_RAD, dtype=float)[:5])      # state của dataset tính bằng độ
    bad_t = bad_f = bad_start = bad_end = idle = 0
    for e in range(len(kept)):
        m = ep == e
        n = int(m.sum())
        bad_f += int(not np.array_equal(fi[m], np.arange(n)))
        bad_t += int(not np.allclose(np.diff(ts[m]), 1.0 / info["fps"], atol=1e-4))
        bad_start += int(np.abs(state[m][0, :5] - home).max() > 5.0)
        bad_end += int(np.abs(state[m][-1, :5] - home).max() > 8.0)
        idle += int(np.abs(np.diff(action[m][:, :5], axis=0)).sum() < 0.5)
        if n != kept[e]["frames"]:
            bad_f += 1
    check(bad_f == 0, f"frame_index 0..n-1 và số khung từng ván khớp record_log (ván lỗi: {bad_f})")
    check(bad_t == 0, f"timestamp cách đều 1/fps (ván lỗi: {bad_t})")
    check(bad_start == 0, f"mọi ván bắt đầu ở home (ván lỗi: {bad_start})")
    check(bad_end == 0, f"mọi ván kết thúc gần home (ván lỗi: {bad_end})")
    check(idle == 0, f"không ván nào đứng yên (ván lỗi: {idle})")
    tasks = {str(t) for t in ds.meta.tasks.index} if hasattr(ds.meta.tasks, "index") else set()
    kinds = {k.get("command", k.get("kind", log.get("kind"))) for k in kept}     # dataset gộp hộp + bóng (kind) hoặc nhiều màu (command): mỗi loại / lệnh đúng một câu nhiệm vụ
    check(len(tasks) == len(kinds), f"mỗi loại vật ({sorted(kinds)}) một câu nhiệm vụ: {sorted(tasks)}")
    if args.videos != "none" and cams:
        # LeRobot v3: nhiều ván nối chung một file mp4, nên đếm tổng số khung của file và so với tổng số khung dữ liệu (ít hơn = lệch ảnh-hành động)
        import av
        for cam in cams:
            total = 0
            for path in sorted((root / "videos" / cam).rglob("*.mp4")):
                with av.open(str(path)) as container:
                    stream = container.streams.video[0]
                    total += stream.frames or sum(1 for _ in container.decode(video=0))
            check(total == info["total_frames"], f"video {cam}: {total} khung = {info['total_frames']} khung dữ liệu")

    print("KẾT QUẢ:", "SẠCH" if not problems else f"{len(problems)} lỗi")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

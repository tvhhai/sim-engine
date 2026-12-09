"""Thêm `observation.environment_state` vào một dataset LeRobot v3 từ ảnh camera rear góc B (HSV, `cam_state.py`), không dùng toạ độ thật.

Dataset zp_smol_v1 (656 ván, bốn lệnh: hộp/bóng × đỏ/xanh lá, MỖI cảnh chỉ một vật) không có toạ độ vật. Mỗi ván: lấy khung ĐẦU của video rear
(tay còn ở tư thế nghỉ, vật chưa bị đụng), quét đốm màu của vật trong lệnh + đốm bát, đổi ra toạ độ world, rồi điền 5 số
[x, y, z vật, x, y bát] cho MỌI khung của ván đó (quét một lần, giữ nguyên). Lúc chạy thật làm đúng như vậy: quét ở đầu ván rồi giữ toạ độ.

    python -m sim_engine.learning.add_cam_state <thư mục dataset> [--report out.json]

Sửa tại chỗ: data/*.parquet (thêm cột), meta/info.json, meta/stats.json, meta/episodes/*.parquet (thống kê theo ván). Ván không quét được vật hoặc bát
được ghi vào `meta/cam_state_bad_episodes.json` (loại khi train bằng --dataset.exclude_episodes) và được điền toạ độ trung bình để cột không rỗng. Bước kiểm chứng đầu kẹp lúc khép cũng đưa ván quét nhầm vật vào danh sách này.
"""

import argparse
import json
from pathlib import Path

import av
import numpy as np
import pandas as pd

from . import cam_state

FEATURE = "observation.environment_state"
NAMES = ["box_x", "box_y", "box_z", "bowl_x", "bowl_y"]
STD_FLOOR = 0.01        # m. Bát luôn đứng yên (std ~0,2 mm) và z chỉ đổi theo hình: chuẩn hoá MEAN_STD chia cho std sẽ khuếch đại nhiễu quét vài phần mười mm
                        # thành vài sigma. Nâng std lên >= 1 cm cho từng ô (chỉ ảnh hưởng stats của đặc trưng này) để đầu vào tĩnh gần như bằng 0.
QUANTILES = {"q01": 0.01, "q10": 0.10, "q50": 0.50, "q90": 0.90, "q99": 0.99}


def parse_task(task):
    """'Pick up the red box and place it in the bowl' -> ('red', 'box')."""
    w = task.lower().split()
    color = next(c for c in ("red", "green") if c in w)
    shape = next(s for s in ("box", "ball") if s in w)
    return color, shape


def first_frames(root, episodes, fps):
    """{episode_index: ảnh rgb khung đầu của video rear}. Giải mã mỗi file mp4 đúng một lượt."""
    key = "videos/observation.images.rear"
    want = {}
    for _, r in episodes.iterrows():
        want.setdefault((int(r[f"{key}/chunk_index"]), int(r[f"{key}/file_index"])), []).append(
            (int(round(float(r[f"{key}/from_timestamp"]) * fps)), int(r["episode_index"])))
    out = {}
    for (chunk, fidx), items in want.items():
        idx = {i: e for i, e in items}
        last = max(idx)
        path = Path(root) / f"videos/observation.images.rear/chunk-{chunk:03d}/file-{fidx:03d}.mp4"
        with av.open(str(path)) as c:
            for i, f in enumerate(c.decode(video=0)):
                if i in idx:
                    out[idx[i]] = f.to_ndarray(format="rgb24")
                if i >= last:
                    break
    return out


GRASP_TOL_MM = 60.0     # đầu kẹp lúc khép cách toạ độ quét quá ngưỡng này -> quét nhầm vật. Bình thường 25-31 mm (đo trên 607 ván zp_smol_v1)


def grasp_distances(root, state):
    """{ván: khoảng cách xy (mm) giữa đầu kẹp lúc thầy khép kẹp lần đầu và toạ độ quét}. Kiểm chứng độc lập với ảnh:
    đặt tay vào đúng 5 khớp ở khung khép (động học thuận của MuJoCo) rồi đo tới vật. Chỉ dùng cho ván đã quét được."""
    import mujoco

    from ..env import SO101PickPlaceEnv
    env = SO101PickPlaceEnv(render_images=False, end_on_success=False)
    out = {}
    for p in sorted((Path(root) / "data").glob("chunk-*/file-*.parquet")):
        df = pd.read_parquet(p, columns=["episode_index", "observation.state", "action"])
        for e, g in df.groupby("episode_index"):
            e = int(e)
            if e not in state:
                continue
            a = np.stack(g["action"].values)
            closing = np.where(a[:, 5] < 0)[0]            # lệnh kẹp: +1 mở, -1 khép
            if not len(closing):
                continue
            q = np.deg2rad(np.stack(g["observation.state"].values)[closing[0], :5])
            env.reset(seed=0, options={"arm_qpos": q})
            mujoco.mj_forward(env.model, env.data)
            out[e] = float(np.hypot(*(env.get_ee_pos()[:2] - state[e][:2])) * 1000)
    env.close()
    return out


def stats_of(x):
    """Thống kê kiểu LeRobot cho mảng (n, d)."""
    s = {"min": x.min(0), "max": x.max(0), "mean": x.mean(0), "std": x.std(0), "count": np.array([len(x)])}
    for k, q in QUANTILES.items():
        s[k] = np.quantile(x, q, axis=0)
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root")
    ap.add_argument("--report", default=None)
    ap.add_argument("--no-grasp-check", action="store_true", help="bỏ bước kiểm chứng bằng khoảng cách đầu kẹp lúc khép (cần MuJoCo)")
    args = ap.parse_args()
    root = Path(args.root)
    info = json.loads((root / "meta/info.json").read_text(encoding="utf-8"))
    if FEATURE in info["features"]:
        raise SystemExit(f"{root} đã có {FEATURE}")
    ep_files = sorted((root / "meta/episodes").glob("chunk-*/file-*.parquet"))
    episodes = pd.concat([pd.read_parquet(p) for p in ep_files], ignore_index=True)
    frames = first_frames(root, episodes, info["fps"])

    state, bad, rows = {}, [], []
    for _, r in episodes.iterrows():
        e = int(r["episode_index"])
        color, shape = parse_task(r["tasks"][0])
        v = cam_state.env_state_from_image(frames[e], color, shape, cam_state.CIRC_SPLIT_VIDEO)   # ảnh từ mp4: ngưỡng riêng
        rows.append({"episode": e, "color": color, "shape": shape, "state": None if v is None else v.tolist(),
                     "n_red": len(cam_state.blobs(frames[e], "red")), "n_green": len(cam_state.blobs(frames[e], "green"))})
        if v is None:
            bad.append(e)
        else:
            state[e] = v
    dist = {} if args.no_grasp_check else grasp_distances(root, state)
    for e, d in dist.items():
        rows[e]["grasp_mm"] = d
        if d > GRASP_TOL_MM:
            bad.append(e)
            del state[e]
    bad.sort()
    ok = np.array(list(state.values()))
    fill = ok.mean(0).astype(np.float32)           # chỉ để cột không rỗng; ván hỏng bị loại khi train

    # --- cột dữ liệu ---
    for p in sorted((root / "data").glob("chunk-*/file-*.parquet")):
        df = pd.read_parquet(p)
        df[FEATURE] = [state.get(int(e), fill).astype(np.float32) for e in df["episode_index"]]
        df.to_parquet(p, index=False)
    # --- info ---
    info["features"][FEATURE] = {"dtype": "float32", "shape": [len(NAMES)], "names": NAMES}
    (root / "meta/info.json").write_text(json.dumps(info, indent=4), encoding="utf-8")
    # --- thống kê toàn bộ (chỉ ván hợp lệ) và theo ván ---
    per_frame = np.concatenate([np.repeat(state[e][None], int(n), 0) for e, n in
                                zip(episodes["episode_index"], episodes["length"]) if e in state])
    st = json.loads((root / "meta/stats.json").read_text(encoding="utf-8"))
    fs = stats_of(per_frame)
    fs["std"] = np.maximum(fs["std"], STD_FLOOR)
    st[FEATURE] = {k: v.tolist() for k, v in fs.items()}
    (root / "meta/stats.json").write_text(json.dumps(st, indent=4), encoding="utf-8")
    for p in ep_files:
        df = pd.read_parquet(p)
        for k in ["min", "max", "mean", "std", "count", *QUANTILES]:
            col = []
            for _, r in df.iterrows():
                v = state.get(int(r["episode_index"]), fill).astype(np.float64)
                col.append(np.array([int(r["length"])]) if k == "count" else (np.zeros_like(v) if k == "std" else v))
            df[f"stats/{FEATURE}/{k}"] = col
        df.to_parquet(p, index=False)

    (root / "meta/cam_state_bad_episodes.json").write_text(json.dumps(bad), encoding="utf-8")
    if args.report:
        Path(args.report).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(state)}/{len(episodes)} ván quét được; hỏng {len(bad)}: {bad[:20]}")
    xy = ok[:, :2]
    print(f"vật: x {xy[:, 0].min():.3f}..{xy[:, 0].max():.3f}, y {xy[:, 1].min():.3f}..{xy[:, 1].max():.3f}; bát trung bình {ok[:, 3:].mean(0).round(3)}")


if __name__ == "__main__":
    main()

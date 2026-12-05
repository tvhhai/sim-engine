"""Kiểm checkpoint LeRobot và dataset trước / trong khi train tiếp trên Colab.

Dùng cho việc nối một run có sẵn tới một mốc rồi dừng (vd SmolVLA góc B 005000 -> 007500, xem Ctx.train_until trong colab_common.py):

    python -m sim_engine.learning.colab.ckpt_tools ready <run>/checkpoints/007500 7500        # exit 0 khi checkpoint đã lưu đủ, đọc lại được
    python -m sim_engine.learning.colab.ckpt_tools latest <run>                                 # in bước của checkpoint đầy đủ mới nhất (0 nếu chưa có)
    python -m sim_engine.learning.colab.ckpt_tools same-data <dataset_root> <pretrained_model>  # exit 0 khi dataset đúng là dataset đã train
    ... same-data <dataset_root> <pretrained_model> --stats-only   # dataset mới có chủ đích (thêm / bớt ván): chỉ đòi thống kê chuẩn hoá khớp
                                                                    # (ghim bằng learning/dataset_edit.py pin-stats)

Vì sao cần: LeRobot 0.7 ghi checkpoint theo thứ tự pretrained_model/ -> training_state/ (optimizer_state.safetensors ghi gần cuối) -> symlink `last`.
Dừng tiến trình khi mới thấy model.safetensors (cách cổng 5k cũ làm, kèm `sleep 90`) có thể cắt ngang lúc đang ghi optimizer, checkpoint
sẽ không nối lại được. Ở đây chỉ coi là xong khi đủ mọi file, training_step.json ghi đúng bước và các file safetensors mở được.

Khi train tiếp (--resume=true), LeRobot 0.7.0 giữ thống kê chuẩn hoá trong checkpoint, nhưng nạp DỮ LIỆU từ --dataset.root. Dataset gộp lại
trên Colab mà khác bản đã train (thiếu / thừa ván) thì lượt nối học trên dữ liệu khác mà không báo lỗi; `same-data` chặn trường hợp đó,
`same-data --stats-only` dùng khi đổi dataset có chủ đích (thống kê đã ghim bằng learning/dataset_edit.py pin-stats).
"""

import json
import sys
from pathlib import Path

MODEL_FILES = ("config.json", "model.safetensors", "train_config.json", "policy_preprocessor.json", "policy_postprocessor.json")
STATE_FILES = ("training_step.json", "optimizer_state.safetensors", "optimizer_param_groups.json", "scheduler_state.json",
               "rng_state.safetensors")
STATS_TOL = 1e-4   # sai khác cho phép giữa thống kê dataset và thống kê trong checkpoint (float32 ghi qua JSON)


def _safetensors_ok(path):
    """Mở được phần đầu file safetensors và có ít nhất một tensor (file ghi dở thường hỏng phần đầu hoặc thiếu đuôi)."""
    try:
        from safetensors import safe_open
        with safe_open(str(path), "pt") as f:
            keys = list(f.keys())
            if not keys:
                return False
            f.get_tensor(keys[-1])          # tensor cuối nằm cuối file: đọc được nghĩa là file không bị cụt
        return True
    except Exception:
        return False


def problems(ck_dir, step):
    """Danh sách lý do checkpoint `ck_dir` (vd .../checkpoints/007500) CHƯA dùng được để nối train hay chấm. Rỗng = dùng được."""
    ck = Path(ck_dir)
    model, state = ck / "pretrained_model", ck / "training_state"
    bad = [f"thiếu pretrained_model/{n}" for n in MODEL_FILES if not (model / n).is_file()]
    bad += [f"thiếu training_state/{n}" for n in STATE_FILES if not (state / n).is_file()]
    if bad:
        return bad
    try:
        got = json.loads((state / "training_step.json").read_text())["step"]
        if int(got) != int(step):
            bad.append(f"training_step.json ghi bước {got}, cần {step}")
    except Exception as e:
        bad.append(f"training_step.json đọc lỗi: {e}")
    pre = json.loads((model / "policy_preprocessor.json").read_text())
    for s in pre.get("steps", []):
        if s.get("state_file") and not (model / s["state_file"]).is_file():
            bad.append(f"thiếu pretrained_model/{s['state_file']}")
    tensors = [model / "model.safetensors", state / "optimizer_state.safetensors", state / "rng_state.safetensors"]
    tensors += sorted(model.glob("policy_*processor_step_*.safetensors"))
    bad += [f"không đọc được {p.relative_to(ck)}" for p in tensors if p.is_file() and not _safetensors_ok(p)]
    return bad


def latest_complete(run_dir):
    """Bước của checkpoint đầy đủ mới nhất trong `run_dir`/checkpoints (bỏ qua symlink `last`), 0 nếu chưa có."""
    dirs = sorted((d for d in (Path(run_dir) / "checkpoints").glob("[0-9]*") if d.is_dir() and d.name.isdigit()), key=lambda d: int(d.name))
    done = [int(d.name) for d in dirs if not problems(d, int(d.name))]
    return done[-1] if done else 0


def data_mismatch(dataset_root, pretrained_model):
    """So thống kê state / action và số khung của dataset với thống kê chuẩn hoá đã lưu trong checkpoint. Trả danh sách khác biệt."""
    import numpy as np
    from safetensors.numpy import load_file
    model = Path(pretrained_model)
    pre = json.loads((model / "policy_preprocessor.json").read_text())
    files = [s["state_file"] for s in pre.get("steps", []) if s.get("registry_name") == "normalizer_processor" and s.get("state_file")]
    if not files:
        return ["checkpoint không có thống kê chuẩn hoá (normalizer_processor)"]
    ck = load_file(str(model / files[0]))
    stats = json.loads((Path(dataset_root) / "meta" / "stats.json").read_text())
    info = json.loads((Path(dataset_root) / "meta" / "info.json").read_text())
    bad = []
    for feat in ("observation.state", "action"):
        for k in ("mean", "std"):
            a, b = np.asarray(stats[feat][k], dtype=np.float64), ck[f"{feat}.{k}"].astype(np.float64)
            diff = float(np.abs(a - b).max())
            if diff > STATS_TOL:
                bad.append(f"{feat}.{k} lệch tối đa {diff:.6f}")
    n_ck = int(ck["action.count"].reshape(-1)[0]) if "action.count" in ck else None
    if n_ck is not None and n_ck != int(info["total_frames"]):
        bad.append(f"dataset {info['total_frames']} khung, checkpoint train trên {n_ck} khung")
    return bad


def fake_init(run_dir, step):
    """Checkpoint GIẢ cỡ nhỏ nhưng đủ cấu trúc (để thử chốt dừng); không dùng để chấm hay train."""
    import numpy as np
    from safetensors.numpy import save_file
    ck = Path(run_dir) / "checkpoints" / f"{int(step):06d}"
    model, state = ck / "pretrained_model", ck / "training_state"
    model.mkdir(parents=True, exist_ok=True)
    state.mkdir(exist_ok=True)
    for n in ("config.json", "train_config.json", "policy_postprocessor.json"):
        (model / n).write_text("{}")
    (model / "policy_preprocessor.json").write_text(json.dumps({"steps": []}))
    save_file({"w": np.ones(1000, dtype=np.float32)}, str(model / "model.safetensors"))
    (state / "training_step.json").write_text(json.dumps({"step": int(step)}))
    for n in ("optimizer_param_groups.json", "scheduler_state.json"):
        (state / n).write_text("{}")
    save_file({"r": np.zeros(4, dtype=np.float32)}, str(state / "rng_state.safetensors"))
    save_file({"a": np.ones(10, dtype=np.float32), "z": np.ones(2_000_000, dtype=np.float32)}, str(state / "optimizer_state.safetensors"))


def fake_train(run_dir, start, every, seconds):
    """Tiến trình train GIẢ để thử chốt dừng (Ctx.train_until) không tốn GPU: cứ `seconds` giây ghi một checkpoint đầy đủ
    start+every, start+2*every, ... (copy checkpoint `start` và sửa training_step.json) cho tới khi bị dừng.
    Ghi optimizer_state.safetensors sau cùng và chậm, giống LeRobot, để thử trường hợp dừng lúc đang ghi dở."""
    import shutil
    import time
    ck = Path(run_dir) / "checkpoints"
    src = next(d for d in ck.glob("[0-9]*") if d.name.isdigit() and int(d.name) == int(start))
    step = int(start)
    while True:
        time.sleep(seconds)
        step += int(every)
        dst = ck / f"{step:06d}"
        shutil.copytree(src / "pretrained_model", dst / "pretrained_model")
        (dst / "training_state").mkdir()
        for f in (src / "training_state").iterdir():
            if f.name not in ("training_step.json", "optimizer_state.safetensors"):
                shutil.copy2(f, dst / "training_state" / f.name)
        (dst / "training_state" / "training_step.json").write_text(json.dumps({"step": step}))
        data = (src / "training_state" / "optimizer_state.safetensors").read_bytes()
        with open(dst / "training_state" / "optimizer_state.safetensors", "wb") as f:
            half = len(data) // 2
            f.write(data[:half]); f.flush(); time.sleep(min(10, seconds / 2)); f.write(data[half:])
        print(f"fake-train: đã ghi checkpoint {step}", flush=True)


def main(argv):
    cmd = argv[0] if argv else ""
    if cmd == "fake-init" and len(argv) == 3:
        fake_init(argv[1], int(argv[2]))
        return 0
    if cmd == "fake-train" and len(argv) == 5:
        fake_train(argv[1], int(argv[2]), int(argv[3]), float(argv[4]))
        return 0
    if cmd == "ready" and len(argv) == 3:
        bad = problems(argv[1], int(argv[2]))
        print("đủ, đọc lại được" if not bad else "CHƯA XONG: " + "; ".join(bad), flush=True)
        return 0 if not bad else 1
    if cmd == "latest" and len(argv) == 2:
        print(latest_complete(argv[1]))
        return 0
    if cmd == "same-data" and len(argv) in (3, 4) and argv[3:] in ([], ["--stats-only"]):
        info = json.loads((Path(argv[1]) / "meta" / "info.json").read_text())
        bad = data_mismatch(argv[1], argv[2])
        if argv[3:]:                                # dataset mới có chủ đích (vd thêm demo phục hồi): chỉ đòi thống kê chuẩn hoá khớp
            bad = [b for b in bad if "khung" not in b]
        print(f"dataset {info['total_episodes']} ván, {info['total_frames']} khung:",
              "khớp thống kê checkpoint" if not bad else "KHÁC checkpoint: " + "; ".join(bad), flush=True)
        return 0 if not bad else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

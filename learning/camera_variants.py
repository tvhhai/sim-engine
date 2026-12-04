"""Hai góc camera `rear` song song (A = cũ, B = mới 2026-12-04) và bố cục thư mục tách riêng theo góc.

Vì sao: dataset / checkpoint `rear` học theo MỘT góc cụ thể, đổi góc thì không dùng lại được. Để so hai góc công bằng và không lẫn dữ liệu:
  - MJCF có cả `rearcam` (A) và `rearcam_b` (B); khoá "rear" của dataset trỏ tới camera nào do biến môi trường SIM_REAR_CAM (a | b, mặc định a).
  - Mọi thứ phụ thuộc góc (dataset, checkpoint, file chấm, báo cáo) nằm trong thư mục riêng của góc; code, seed, thầy, cấu hình, hàm Colab dùng chung.

Dùng:
    SIM_REAR_CAM=b python -m sim_engine.learning.record_dataset ...      # ghi demo bằng góc B
    from sim_engine.learning.camera_variants import variant_dirs
    d = variant_dirs('/content/drive/MyDrive/vla', 'b')                   # {'datasets': ..., 'train': ..., 'eval': ..., 'report': ...}
Góc A giữ nguyên chỗ cũ (MyDrive/vla/{datasets,outputs/train,eval}, D:/vla/...): không di chuyển file cũ để khỏi gãy notebook và đường dẫn đã ghi trong báo cáo.
Checkpoint học theo góc nào thì khi chấm / chạy phải đặt SIM_REAR_CAM đúng góc đó, nếu không ảnh `rear` lệch với lúc train.
"""

import os
from pathlib import Path

# pos (m), xyaxes (right x, up y của camera trong world), fovy (độ), tên camera trong MJCF.
VARIANTS = {
    "a": {"mjcf": "rearcam", "pos": (0.05, -0.31, 1.07), "xyaxes": (1, 0, 0, 0, 0.9309, 0.3652), "fovy": 55,
          "note": "góc cũ: dataset / checkpoint rear đến 2026-12-04 (ACT v2: hộp 84,2 %, bóng 56,1 % / 774 seed)"},
    "b": {"mjcf": "rearcam_b", "pos": (-0.14, -0.31, 0.98), "xyaxes": (0.891, -0.454, 0, 0.4226, 0.8295, 0.3652), "fovy": 56,
          "note": "góc mới: dời trái / thấp xuống, xoay Z -27°; hộp 13-15 px (A: 12-15 px), trọn trong khung 714/774 seed (A: 726)"},
}


def rear_variant():
    """Góc rear đang dùng: biến môi trường SIM_REAR_CAM (a | b), mặc định a."""
    v = os.environ.get("SIM_REAR_CAM", "a").strip().lower()
    if v not in VARIANTS:
        raise ValueError(f"SIM_REAR_CAM={v!r}: chỉ nhận {sorted(VARIANTS)}")
    return v


def rear_camera_name():
    """Tên camera MJCF cho khoá "rear" theo góc đang chọn."""
    return VARIANTS[rear_variant()]["mjcf"]


def variant_dirs(root, variant):
    """Thư mục của một góc dưới `root` (Drive: MyDrive/vla; máy nhà: D:/vla).
    Góc a = bố cục phẳng cũ; các góc khác = root/cam_<góc>/{datasets, outputs/train, eval, report}. Trả về dict các Path (chưa tạo)."""
    root, variant = Path(root), variant.lower()
    if variant not in VARIANTS:
        raise ValueError(f"góc {variant!r}: chỉ nhận {sorted(VARIANTS)}")
    base = root if variant == "a" else root / f"cam_{variant}"
    return {"datasets": base / "datasets", "train": base / "outputs" / "train", "eval": base / "eval", "report": base / "report"}


def ensure_dirs(root, variant):
    """Tạo các thư mục của góc (an toàn khi chạy lại)."""
    dirs = variant_dirs(root, variant)
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    return dirs

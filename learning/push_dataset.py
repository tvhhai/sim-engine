"""Bước phụ: đẩy một dataset LeRobot lên Hugging Face Hub (chia sẻ cho team, xem trực tuyến, gọi bằng repo_id ở bất kỳ máy nào).

    python -m sim_engine.learning.push_dataset --root D:/vla/datasets/so101_box4_mj --repo-id tvhhai/so101_box4_mj --private
    python -m sim_engine.learning.push_dataset --root ... --repo-id tvhhai/so101_box4_mj_50 --first 50 --private   # bản con 50 ván
    python -m sim_engine.learning.push_dataset --root ... --repo-id ... --dry-run    # chỉ in sẽ đẩy gì, không đẩy

Cần đăng nhập trước: `hf auth login` (máy nhà) hoặc biến môi trường HF_TOKEN (Colab: Secrets -> HF_TOKEN), token loại Write.
--private: repo chỉ mình (và người được mời) xem được; đổi sang public sau trên trang Settings của repo.
--first N: chỉ giữ N ván đầu (tạo bản sao ở <root>_first<N>, dataset gốc không đổi).

Đẩy xong: trang dataset https://huggingface.co/datasets/<repo-id>, xem từng ván (video + góc khớp) ở
https://huggingface.co/spaces/lerobot/visualize_dataset?path=<repo-id>. Train từ dataset trên Hub: --dataset.repo_id=<repo-id> (bỏ root).
"""

import argparse
from pathlib import Path

# Mô tả hiện trên trang dataset (card). {n} = số ván, {frames} = số khung.
DESCRIPTION = """Mô phỏng MuJoCo cánh tay **SO-101** gắp hộp đỏ 4 cm bỏ vào bát (repo: github.com/tvhhai/sim-engine, nhánh my-work).

- **{n} ván, {frames} khung, 30 khung/giây.** Chỉ giữ ván thành công.
- **Thầy giáo:** policy viết tay `scripted_minjerk:ScriptedPolicyHybridMinJerk` (IK + quỹ đạo minimum-jerk; 94-99 % thành công
  trên 774 seed chấm).
- **Đầu vào:** `observation.images.top` (camera trên cao, 640x480), `observation.images.wrist` (camera cổ tay), `observation.state`
  (5 góc khớp tính bằng độ + độ mở kẹp 0-100).
- **Action:** 5 góc khớp đích (rad) + lệnh kẹp (-1 khép .. 1 mở).
- **Seed:** 3000-4999 (bộ chấm dùng 0-2499 nên không trùng). Câu lệnh: "Pick up the red box and place it in the bowl".
- **Mốc so sánh:** ACT train trên dữ liệu kiểu này + 4 vòng DAgger, gộp 3 checkpoint: 84,8 % trên 774 seed.
"""


DESCRIPTION_ACT_TRAY = """Mô phỏng MuJoCo cánh tay **SO-101** gắp hộp đỏ hoặc bóng đỏ 4 cm bỏ vào **hộp xám** 12x10x6 cm (Lab X -21, Y 0). Repo: github.com/tvhhai/sim-engine, nhánh my-work.

- **{n} ván, {frames} khung, 30 khung/giây** (60 hộp + 60 bóng). Chỉ giữ ván thành công; 6 cụm vị trí x 10 ván lệch vài cm, r 22-37 cm, |góc| <= 60 độ quanh trục vai.
- **Thầy giáo:** `scripted_minjerk:ScriptedPolicyFinal`. **Đầu vào:** `observation.images.front` (frontcam 640x480), `observation.images.wrist` (640x480), `observation.state`.
- **Câu lệnh:** "Pick up the red box/ball and place it in the gray tray". **Action:** 5 góc khớp đích + lệnh kẹp.
"""

DESCRIPTION_SMOLVLA_TRAY = """Mô phỏng MuJoCo cánh tay **SO-101**, cảnh ba hộp vuông 4 cm **đỏ / xanh lá / cam** (+ vật xám gây nhiễu ở ~30% bố cục), đích là **hộp xám** 12x10x6 cm (Lab X -21, Y 0). Repo: github.com/tvhhai/sim-engine, nhánh my-work.

- **{n} ván, {frames} khung, 30 khung/giây:** 120 bố cục x 3 lệnh màu (cùng cảnh đầu, chỉ đổi chữ). Vùng r 20-37 cm, |góc| <= 90 độ quanh trục vai.
- **Thầy giáo:** `scripted_minjerk:ScriptedPolicyFinal`. **Đầu vào:** `observation.images.front` (frontcam 640x480), `observation.images.wrist`, `observation.state`.
- **Câu lệnh:** "Pick up the {{red|green|orange}} box and place it in the gray tray". Train: SmolVLA 30k bước, batch 32 (`learning/configs/smolvla_tray_front.yaml`).
"""

DESCRIPTION_REAL_RED = """Demo **tay thật SO-101** (teleop bằng tay leader): gắp khối đỏ bỏ vào hộp hồng. Repo: github.com/tvhhai/sim-engine, nhánh my-work.

- **{n} ván, {frames} khung, 30 khung/giây.** Đã bỏ các ván hỏng.
- **Đầu vào:** `observation.images.wrist` (640x480, cắt 4:3 từ khung 1280x720, xem `learning/crop_camera.py`), `observation.images.front` (640x480), `observation.state` (độ, kẹp 0-100).
- **Action:** góc khớp đích của follower theo quy ước LeRobot (độ, kẹp 0-100). **Câu lệnh:** "Put the red cube in the pink box".
"""

PRESETS = {"act_tray": DESCRIPTION_ACT_TRAY, "smolvla_tray": DESCRIPTION_SMOLVLA_TRAY, "real_red": DESCRIPTION_REAL_RED}


def main():
    parser = argparse.ArgumentParser(description="Đẩy dataset LeRobot lên Hugging Face Hub")
    parser.add_argument("--root", required=True, help="thư mục dataset ở máy")
    parser.add_argument("--repo-id", required=True, help="tên trên Hub: <tài khoản>/<tên>, vd tvhhai/so101_box4_mj")
    parser.add_argument("--first", type=int, default=None, help="chỉ đẩy N ván đầu")
    parser.add_argument("--keep", default=None, help="chỉ giữ các ván này, vd 0-49,500-549 (50 hộp + 50 bóng của bộ gộp v2); ghi đè --first")
    parser.add_argument("--private", action="store_true", help="repo riêng tư")
    parser.add_argument("--description", default=None, help="mô tả thay cho DESCRIPTION mặc định ({n} = số ván, {frames} = số khung)")
    parser.add_argument("--preset", choices=sorted(PRESETS), default=None, help="mô tả dựng sẵn: khay xám trong sim (act_tray | smolvla_tray) hoặc demo tay thật (real_red); --description ghi đè")
    parser.add_argument("--dry-run", action="store_true", help="chỉ in thông tin, không đẩy")
    args = parser.parse_args()

    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    # repo_id ở đây là tên trên Hub; dữ liệu vẫn đọc từ root ở máy.
    ds = LeRobotDataset(args.repo_id, root=args.root, video_backend="pyav")
    if args.keep:
        from lerobot.datasets import compute_stats, dataset_tools
        from lerobot.datasets.dataset_tools import delete_episodes
        # Bộ gộp (merge_datasets) lưu thống kê ảnh từng ván dạng (3,) thay vì (3,1,1): lerobot 0.7.0 từ chối khi tính lại. Đưa về (3,1,1).
        _agg = compute_stats.aggregate_stats

        def _fixed(stats_list):
            import numpy as np
            for st in stats_list:
                for feat, fs in st.items():
                    for k, v in fs.items():
                        if isinstance(v, np.ndarray) and v.dtype == object:        # mảng object -> số thực (np.sqrt không chạy trên object)
                            v = fs[k] = v.astype(np.int64 if k == "count" else np.float64)
                        if "image" in feat and k != "count" and isinstance(v, np.ndarray) and v.shape == (3,):
                            fs[k] = v.reshape(3, 1, 1)
            return _agg(stats_list)
        compute_stats.aggregate_stats = dataset_tools.aggregate_stats = _fixed
        keep = set()
        for part in args.keep.split(","):
            a, _, b = part.partition("-")
            keep.update(range(int(a), int(b or a) + 1))
        out = Path(f"{args.root}_keep")
        ds = delete_episodes(ds, [i for i in range(ds.num_episodes) if i not in keep], output_dir=out, repo_id=args.repo_id)
        print(f"Bản con {len(keep)} ván ({args.keep}): {out}")
    elif args.first and args.first < ds.num_episodes:
        from lerobot.datasets.dataset_tools import delete_episodes
        out = Path(f"{args.root}_first{args.first}")
        drop = list(range(args.first, ds.num_episodes))           # bỏ các ván từ N trở đi
        ds = delete_episodes(ds, drop, output_dir=out, repo_id=args.repo_id)
        print(f"Bản con {args.first} ván: {out}")
    print(f"{args.repo_id}: {ds.num_episodes} ván, {ds.num_frames} khung, camera {[k for k in ds.features if 'images' in k]}, "
          f"{'riêng tư' if args.private else 'công khai'}")
    if args.dry_run:
        return
    origin = ["real-robot"] if args.preset == "real_red" else ["mujoco", "simulation"]
    ds.push_to_hub(tags=["LeRobot", "so101", *origin, "pick-and-place"], license="apache-2.0",
                   private=args.private,
                   dataset_description=(args.description or PRESETS.get(args.preset) or DESCRIPTION).format(n=ds.num_episodes, frames=ds.num_frames))
    print(f"Đã đẩy: https://huggingface.co/datasets/{args.repo_id}")
    print(f"Xem từng ván: https://huggingface.co/spaces/lerobot/visualize_dataset?path={args.repo_id}")


if __name__ == "__main__":
    main()


# Mô tả cho bộ v2 (hộp + bóng, camera rear + cổ tay, thầy ScriptedPolicyFinal), truyền qua --description (xem notebook Colab mục 17).
DESCRIPTION_V2 = """Mô phỏng MuJoCo cánh tay **SO-101** gắp vật 4 cm (hộp đỏ hoặc bóng) bỏ vào bát (repo: github.com/tvhhai/sim-engine, nhánh my-work).

- **{n} ván, {frames} khung, 30 khung/giây.** Chỉ giữ ván thành công; bộ đầy đủ: 500 ván hộp rồi 500 ván bóng (bản _50: 50 hộp + 50 bóng).
- **Thầy giáo:** `scripted_minjerk:ScriptedPolicyFinal` (IK + minimum-jerk, thử trước trên bản sao MuJoCo; 774/774 hộp và bóng trên bộ chấm).
- **Đầu vào:** `observation.images.rear` (camera sát sau đế tay, giống bộ thật), `observation.images.wrist`, `observation.state`.
- **Action:** 5 góc khớp đích + lệnh kẹp. **Seed:** 3000-3499 (bước 10), bộ chấm dùng 0-2499 nên không trùng.
- **Mốc so sánh:** ACT train tiếp trên bộ này: hộp 84,2 %, bóng 56,1 % trên 774 seed.
"""

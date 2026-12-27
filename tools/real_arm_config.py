"""Đồng bộ cấu hình tay thật giữa các máy: một thư mục real_arm/<id>/ trong repo là nguồn duy nhất.

    python -m sim_engine.tools.real_arm_config status            # so repo với máy này
    python -m sim_engine.tools.real_arm_config export            # máy này -> repo (sau khi hiệu chuẩn lại tay)
    python -m sim_engine.tools.real_arm_config apply             # repo -> máy này (máy mới: cài hiệu chuẩn LeRobot)
    thêm --id my_follower, --leader-id my_leader, --dry-run

Trong real_arm/<id>/:
    mapping.json      bảng quy đổi sim <-> thật (Studio đọc / ghi thẳng file này, không cần apply)
    tuning.json       tinh chỉnh động cơ (cầu nối đọc / ghi thẳng file này, không cần apply)
    calibration.json  hiệu chuẩn LeRobot của follower; LeRobot đọc ở ~/.cache/huggingface/lerobot/calibration, nên cần apply
    leader_calibration.json   (tuỳ chọn) hiệu chuẩn tay leader
Chi tiết: real_arm/README.md.
"""

import argparse
import json
import os
import shutil
import time
from pathlib import Path

from .. import config, paths


def lerobot_calibration_root() -> Path:
    """Thư mục hiệu chuẩn của LeRobot (theo HF_LEROBOT_HOME nếu có, mặc định ~/.cache/huggingface/lerobot)."""
    home = os.environ.get("HF_LEROBOT_HOME")
    return (Path(home) if home else Path.home() / ".cache" / "huggingface" / "lerobot") / "calibration"


def items(robot_id: str, leader_id: str) -> list[dict]:
    """Các file cần đồng bộ: tên trong repo, đường dẫn trong repo, đường dẫn trên máy này (None nếu dùng thẳng file trong repo)."""
    repo = paths.REAL_ARM / robot_id
    root = lerobot_calibration_root()
    return [
        {"name": "calibration.json", "repo": repo / "calibration.json", "local": root / "robots" / "so_follower" / f"{robot_id}.json"},
        {"name": "leader_calibration.json", "repo": repo / "leader_calibration.json", "local": root / "teleoperators" / "so_leader" / f"{leader_id}.json"},
        {"name": "mapping.json", "repo": repo / "mapping.json", "local": None},
        {"name": "tuning.json", "repo": repo / "tuning.json", "local": None},
    ]


def same(a: Path, b: Path) -> bool:
    try:
        return json.loads(a.read_text(encoding="utf-8")) == json.loads(b.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False


def status(robot_id: str, leader_id: str) -> list[dict]:
    rows = []
    for it in items(robot_id, leader_id):
        repo_has, local = it["repo"].is_file(), it["local"]
        if local is None:
            code, state = ("direct", "có trong repo (dùng thẳng)") if repo_has else ("default", "chưa có (dùng mặc định)")
        elif repo_has and local.is_file():
            code, state = ("match", "khớp") if same(it["repo"], local) else ("differ", "KHÁC NHAU")
        elif repo_has:
            code, state = "repo_only", "chỉ có trong repo: chạy apply"
        elif local.is_file():
            code, state = "local_only", "chỉ có trên máy này: chạy export rồi commit"
        else:
            code, state = "missing", "chưa có ở đâu"
        rows.append({"name": it["name"], "code": code, "state": state, "repo": str(it["repo"]), "local": str(local) if local else "-"})
    return rows


def copy_file(src: Path, dst: Path, dry: bool, backup: bool) -> str:
    if not src.is_file():
        return "bỏ qua (không có nguồn)"
    if dst.is_file() and same(src, dst):
        return "đã khớp"
    if dry:
        return "SẼ chép (dry-run)"
    dst.parent.mkdir(parents=True, exist_ok=True)
    note = ""
    if backup and dst.is_file():
        bak = dst.with_name(f"{dst.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}")
        shutil.copy2(dst, bak)
        note = f", bản cũ lưu {bak.name}"
    shutil.copy2(src, dst)
    return "đã chép" + note


def sync(direction: str, robot_id: str, leader_id: str, dry: bool) -> list[str]:
    out = []
    for it in items(robot_id, leader_id):
        if it["local"] is None:
            continue
        src, dst = (it["local"], it["repo"]) if direction == "export" else (it["repo"], it["local"])
        out.append(f"{it['name']}: {copy_file(src, dst, dry, backup=direction == 'apply')}")
    return out


def install_missing(robot_id: str, leader_id: str) -> list[str]:
    """Nạp file hiệu chuẩn máy này CHƯA có từ repo; trả tên file đã chép. Không bao giờ ghi đè bản đang có (khác nhau thì người dùng chọn)."""
    done = []
    for it in items(robot_id, leader_id):
        if it["local"] is not None and it["repo"].is_file() and not it["local"].exists():
            copy_file(it["repo"], it["local"], dry=False, backup=False)
            done.append(it["name"])
    return done


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["status", "export", "apply"])
    ap.add_argument("--id", default=config.REAL_ARM_ID, help="id hiệu chuẩn follower (mặc định config.REAL_ARM_ID)")
    ap.add_argument("--leader-id", default="my_leader")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    if args.command == "status":
        for r in status(args.id, args.leader_id):
            print(f"{r['name']:26} {r['state']}\n    repo : {r['repo']}\n    máy  : {r['local']}")
    else:
        for line in sync(args.command, args.id, args.leader_id, args.dry_run):
            print(line)
        if args.command == "export":
            print("Xong. Kiểm tra git status rồi commit real_arm/.")


if __name__ == "__main__":
    main()

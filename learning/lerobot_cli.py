"""Chạy lệnh LeRobot có sẵn kiểu camera `opencv_crop` của dự án (đứng ở thư mục VLA, venv LeRobot):

  python -m sim_engine.learning.lerobot_cli record      <cờ của lerobot-record>
  python -m sim_engine.learning.lerobot_cli teleoperate <cờ của lerobot-teleoperate>
  python -m sim_engine.learning.lerobot_cli rollout     <cờ của lerobot-rollout>
"""
import importlib
import os
import sys

COMMANDS = ("record", "teleoperate", "rollout")


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        raise SystemExit(__doc__)
    import sim_engine.learning.crop_camera  # noqa: F401  (đăng ký opencv_crop trước khi LeRobot đọc cờ)

    from sim_engine.learning.stop_file import watch_stop_file

    watch_stop_file(os.environ.get("SIM_STOP_FILE"))   # nút Dừng trên Studio
    command = sys.argv.pop(1)
    sys.argv[0] = f"lerobot-{command}"
    importlib.import_module(f"lerobot.scripts.lerobot_{command}").main()


if __name__ == "__main__":
    main()

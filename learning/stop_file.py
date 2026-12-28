"""Cho Studio dừng êm một lệnh LeRobot đang chạy: thấy file SIM_STOP_FILE thì tự phát SIGINT (như bấm Ctrl+C).

Windows không gửi được Ctrl+C cho tiến trình con không có cửa sổ. Đọc stdin ở luồng phụ thì có thể làm treo việc nạp DLL, nên dùng file.
"""
import os
import signal
import threading
import time


def watch_stop_file(path: str | None, interval: float = 0.2) -> None:
    if not path:
        return

    def run():
        while not os.path.exists(path):
            time.sleep(interval)
        signal.raise_signal(signal.SIGINT)   # một lần duy nhất: lerobot coi Ctrl+C lần hai là thoát cưỡng bức

    threading.Thread(target=run, daemon=True).start()

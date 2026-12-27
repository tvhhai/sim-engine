"""Ảnh trực tiếp từ camera của tay thật cho màn "Tay thật" của Studio: python -m sim_engine.learning.camera_server

Chạy trong venv LeRobot (cần opencv). Tách khỏi cầu nối để camera lỗi hay bị khởi động lại không đụng tới tay đang giữ lực.
Chỉ nghe 127.0.0.1 (mặc định cổng 8782), chỉ trả lời trang mở từ localhost. Không ghi ảnh xuống đĩa.

  GET /cameras            dò số camera 0-4: [{index, width, height}]. Số này là `index_or_path` của lerobot trên cùng máy
  GET /stream?index=N     luồng MJPEG của camera N. Camera chỉ mở khi có người xem, hết người xem thì nhả
"""
import argparse
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

MAX_INDEX = 5
WIDTH, HEIGHT, FPS = 640, 480, 20   # khung trả ra cho trình duyệt
CAPTURE = (1280, 720)   # xin camera khung rộng: ở 640x480 camera cổ tay (0C45:6366) chỉ trả một góc cắt lệch của cảm biến
CROP_CENTER_X = 0.43    # tâm vùng cắt 4:3 theo bề ngang khung rộng; 0.43 = khe giữa hai ngàm kẹp trên camera cổ tay
LOCAL_HOSTS = {"127.0.0.1", "localhost"}


def open_camera(index: int):
    """Mở bằng cùng backend mặc định với lerobot (CAP_ANY) để số camera trùng nhau."""
    os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")   # MSMF mở nhanh hơn nhiều
    import cv2

    cap = cv2.VideoCapture(index)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAPTURE[0])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAPTURE[1])
    return cap


def crop_box(width: int, height: int) -> tuple[int, int]:
    """(x0, bề rộng) của vùng cắt 4:3 giữ nguyên chiều cao; khung đã 4:3 hoặc hẹp hơn thì giữ nguyên."""
    want = height * WIDTH // HEIGHT
    if width <= want:
        return 0, width
    return min(max(round(width * CROP_CENTER_X - want / 2), 0), width - want), want


def encode_jpeg(frame) -> bytes:
    import cv2

    x0, width = crop_box(frame.shape[1], frame.shape[0])
    if width != frame.shape[1]:
        frame = cv2.resize(frame[:, x0:x0 + width], (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
    ok, data = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return data.tobytes() if ok else b""


def is_local(value: str) -> bool:
    """Origin / Referer / Host có phải trang chạy trên máy này không (so đúng tên máy, không so tiền tố)."""
    if not value:
        return False
    return urlparse(value if "//" in value else f"//{value}").hostname in LOCAL_HOSTS


class Camera:
    """Một camera dùng chung cho mọi người xem: một luồng đọc, giữ khung JPEG mới nhất."""

    def __init__(self, index: int, opener, encoder):
        self.index, self.opener, self.encoder = index, opener, encoder
        self.viewers, self.frame, self.seq, self.error, self.size = 0, b"", 0, "", None
        self.cond = threading.Condition()
        self.thread = None

    def join(self):
        with self.cond:
            self.viewers += 1
            if self.thread is None:
                self.error = ""
                self.thread = threading.Thread(target=self._run, daemon=True)
                self.thread.start()

    def leave(self):
        with self.cond:
            self.viewers -= 1

    def next_frame(self, last: int, timeout=10.0):
        """(số thứ tự, JPEG) mới hơn `last`; (last, None) khi camera lỗi hoặc quá lâu không có ảnh."""
        with self.cond:
            self.cond.wait_for(lambda: self.seq > last or self.error, timeout)
            return (self.seq, self.frame) if self.seq > last else (last, None)

    def _run(self):
        cap = None
        try:
            cap = self.opener(self.index)
            fails = 0
            while True:
                with self.cond:
                    if self.viewers <= 0:
                        return
                ok, image = cap.read()
                if not ok:
                    fails += 1
                    if fails > 30:
                        raise OSError("không đọc được ảnh (camera bị rút hoặc chương trình khác đang giữ)")
                    time.sleep(0.05)
                    continue
                fails = 0
                data = self.encoder(image)
                with self.cond:
                    self.frame, self.seq = data, self.seq + 1
                    self.size = (WIDTH, HEIGHT)
                    self.cond.notify_all()
                time.sleep(1 / FPS)
        except Exception as exc:
            with self.cond:
                self.error = str(exc)
                self.cond.notify_all()
        finally:
            if cap is not None:
                cap.release()
            with self.cond:
                self.thread = None
                if self.viewers > 0 and not self.error:   # có người vào đúng lúc đang nhả: mở lại
                    self.thread = threading.Thread(target=self._run, daemon=True)
                    self.thread.start()


class Cameras:
    def __init__(self, opener=open_camera, encoder=encode_jpeg):
        self.opener, self.encoder = opener, encoder
        self.items: dict[int, Camera] = {}
        self.lock = threading.Lock()

    def get(self, index: int) -> Camera:
        if not 0 <= index < MAX_INDEX:
            raise ValueError("Số camera ngoài phạm vi")
        with self.lock:
            return self.items.setdefault(index, Camera(index, self.opener, self.encoder))

    def scan(self) -> list:
        out = []
        for index in range(MAX_INDEX):
            cam = self.items.get(index)
            if cam is not None and cam.thread is not None and cam.size:   # đang xem: không mở lần hai
                out.append({"index": index, "width": cam.size[0], "height": cam.size[1]})
                continue
            cap = self.opener(index)
            try:
                ok, image = cap.read()
                if ok:
                    out.append({"index": index, "width": WIDTH, "height": HEIGHT})
            finally:
                cap.release()
        return out


def make_handler(cameras: Cameras):
    scan_lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _allowed(self) -> bool:
            # Host chặn DNS rebinding; Origin / Referer chặn trang web ngoài tự bật camera của bạn
            source = self.headers.get("Origin") or self.headers.get("Referer") or ""
            return is_local(self.headers.get("Host", "")) and is_local(source)

        def do_GET(self):
            url = urlparse(self.path)
            if not self._allowed():
                self.send_error(403)
                return
            try:
                if url.path == "/cameras":
                    with scan_lock:
                        self._json({"cameras": cameras.scan()})
                elif url.path == "/stream":
                    self._stream(cameras.get(int(parse_qs(url.query).get("index", ["0"])[0])))
                else:
                    self.send_error(404)
            except (BrokenPipeError, ConnectionError):
                pass
            except Exception as exc:
                self._json({"error": str(exc)}, 400)

        def _json(self, payload, code=200):
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            if self.headers.get("Origin"):
                self.send_header("Access-Control-Allow-Origin", self.headers["Origin"])
            self.end_headers()
            self.wfile.write(data)

        def _stream(self, cam: Camera):
            cam.join()
            try:
                seq, frame = cam.next_frame(0 if cam.seq == 0 else cam.seq - 1)
                if frame is None:
                    self._json({"error": cam.error or "Camera không trả ảnh"}, 503)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                while frame is not None:
                    self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(frame) + frame + b"\r\n")
                    seq, frame = cam.next_frame(seq)
            finally:
                cam.leave()

    return Handler


def serve(port: int, cameras: Cameras | None = None):
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(cameras or Cameras()))
    server.daemon_threads = True
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8782)
    args = parser.parse_args()
    server = serve(args.port)
    print(f"Camera ở http://127.0.0.1:{args.port} (Ctrl+C để dừng)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

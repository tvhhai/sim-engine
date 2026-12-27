"""Máy chủ camera (learning/camera_server.py) với camera giả, qua HTTP thật."""
import json
import threading
import time
import urllib.error
import urllib.request

import numpy as np
import pytest

from sim_engine.learning import camera_server


class FakeCapture:
    opened = []

    def __init__(self, index):
        self.index, self.released = index, False
        FakeCapture.opened.append(self)

    def read(self):
        if self.index > 1 or self.released:
            return False, None
        return True, np.zeros((480, 640, 3), np.uint8)

    def release(self):
        self.released = True


@pytest.fixture
def url():
    FakeCapture.opened = []
    server = camera_server.serve(0, camera_server.Cameras(FakeCapture, lambda image: b"JPEG"))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def get(url, headers):
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=5)


def test_lists_only_cameras_that_give_a_frame(url):
    with get(url + "/cameras", {"Origin": "http://localhost:8770"}) as r:
        assert r.headers["Access-Control-Allow-Origin"] == "http://localhost:8770"
        assert [c["index"] for c in json.load(r)["cameras"]] == [0, 1]
    assert all(c.released for c in FakeCapture.opened)


def test_stream_sends_frames_and_releases_camera_when_viewer_leaves(url):
    r = get(url + "/stream?index=1", {"Referer": "http://localhost:8770/"})
    assert "multipart/x-mixed-replace" in r.headers["Content-Type"]
    assert b"JPEG" in r.read(80)
    r.close()
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and not FakeCapture.opened[-1].released:
        time.sleep(0.05)
    assert FakeCapture.opened[-1].released


@pytest.mark.parametrize("headers", [{}, {"Referer": "http://evil.example/"}, {"Origin": "http://localhost.evil.example"}])
def test_rejects_pages_that_are_not_local(url, headers):
    with pytest.raises(urllib.error.HTTPError) as err:
        get(url + "/stream?index=0", headers)
    assert err.value.code == 403
    assert not FakeCapture.opened


def test_crop_box_keeps_height_and_follows_jaws():
    from sim_engine.learning import camera_server as cs

    assert cs.crop_box(640, 480) == (0, 640)                                  # 4:3: không cắt
    x0, width = cs.crop_box(1280, 720)
    assert width == 960 and x0 == round(1280 * cs.CROP_CENTER_X - 480)        # tâm vùng cắt nằm ở khe ngàm

"""Kiểu camera `opencv_crop` cho LeRobot: đọc khung rộng rồi cắt 4:3 quanh khe ngàm, giống hệt ảnh trên Studio.

Camera cổ tay ở 640x480 chỉ trả một góc cắt lệch của cảm biến; LeRobot 0.7.0 không có tuỳ chọn cắt. Vùng cắt lấy từ
`camera_server.crop_box` để ảnh ghi dataset, ảnh chạy policy và ảnh trên giao diện luôn trùng nhau.

Dùng qua `python -m sim_engine.learning.lerobot_cli` (nạp module này là đăng ký xong):
  --robot.cameras="{wrist: {type: opencv_crop, index_or_path: 2, width: 640, height: 480, fps: 30}}"
`width` / `height` là cỡ ảnh đưa vào dataset; `capture_width` / `capture_height` là khung xin từ camera.
"""
import os
from dataclasses import dataclass

# phải đặt trước `import cv2`, nếu không MSMF mở camera mất hơn 30 giây và hỏng khung đầu (LeRobot cũng đặt đúng biến này)
os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")

import cv2
from lerobot.cameras.configs import CameraConfig, Cv2Rotation
from lerobot.cameras.opencv import OpenCVCamera, OpenCVCameraConfig

from sim_engine.learning.camera_server import CAPTURE, crop_box


@CameraConfig.register_subclass("opencv_crop")
@dataclass
class OpenCVCropCameraConfig(OpenCVCameraConfig):
    capture_width: int = CAPTURE[0]
    capture_height: int = CAPTURE[1]
    warmup_s: int = 4   # ở 1280x720 camera cổ tay mất ~1,5 s mới ra khung đầu; LeRobot mặc định chỉ chờ 1 s

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.width is None or self.height is None:
            raise ValueError("opencv_crop cần width và height (cỡ ảnh sau khi cắt)")
        if self.rotation != Cv2Rotation.NO_ROTATION:
            raise ValueError("opencv_crop chưa hỗ trợ xoay ảnh")


class OpenCVCropCamera(OpenCVCamera):
    def _reset_connection_settings(self) -> None:
        super()._reset_connection_settings()
        # camera được đặt ở cỡ khung rộng; self.width / height vẫn là cỡ đầu ra mà LeRobot khai cho dataset
        self.capture_width, self.capture_height = self.config.capture_width, self.config.capture_height

    def _postprocess_image(self, image):
        image = super()._postprocess_image(image)   # kiểm cỡ khung thô, đổi BGR -> RGB
        x0, width = crop_box(image.shape[1], image.shape[0])
        return cv2.resize(image[:, x0:x0 + width], (self.width, self.height), interpolation=cv2.INTER_AREA)

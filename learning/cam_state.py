"""Quét toạ độ vật và bát từ ẢNH camera rear góc B bằng ngưỡng màu HSV (thay cho toạ độ thật của mô phỏng).

Dùng cho ACT có điều kiện: `observation.environment_state` = [x, y, z vật mục tiêu, x, y bát]. Ở tay thật không có toạ độ thật, nên
toạ độ phải đo từ camera. Cách làm: tách đốm đỏ / xanh lá / xanh dương bằng HSV, lấy tâm đốm, rồi chiếu tia từ camera qua điểm ảnh đó
tới một mặt phẳng nằm ngang ở độ cao `PLANE_Z` (độ cao này được căn bằng thực nghiệm, xem `tools/` hoặc báo cáo 09/12).

Camera B trong MJCF (assets/so101_real_scene.xml): `rearcam_b` pos="-0.14 -0.31 0.98" xyaxes="0.891 -0.454 0 0.4226 0.8295 0.3652" fovy="56".
Ảnh dataset 320x240. Hằng số camera chép ở đây để chạy được không cần dựng env (Colab); test khớp với model nằm ở tests/test_cam_state.py.

Chỉ dùng cv2 + numpy.
"""

import math

import cv2
import numpy as np

CAM_POS = np.array([-0.14, -0.31, 0.98])
CAM_XAXIS = np.array([0.891, -0.454, 0.0])
CAM_YAXIS = np.array([0.4226, 0.8295, 0.3652])
CAM_FOVY_DEG = 56.0
IMG_W, IMG_H = 320, 240

# Độ cao WORLD (m) của mặt phẳng chiếu tâm đốm. Mặt bàn ở z ~ 0,42 m. Căn bằng cách quét 60 bố cục bốn vật (seed 8000-8059) và chọn độ cao
# làm sai số toạ độ nhỏ nhất so với toạ độ thật: hộp 0,4575 (tâm đốm lệch lên phía mặt trên), bóng 0,4425, bát 0,4525. Sai số: xem báo cáo.
PLANE_Z = {"box": 0.4575, "ball": 0.4425, "bowl": 0.4525}
OBJ_Z = {"box": 0.4409, "ball": 0.4400}                    # z thật của tâm vật nằm trên bàn (đo từ env: hộp 0,4409, bóng 0,4400); điền vào ô z của environment_state. Khác nhau chút để độ lệch chuẩn của ô z không bằng 0 (chuẩn hoá MEAN_STD chia cho std)

# Ngưỡng HSV của OpenCV (H 0-179, S/V 0-255). Màu vật: đỏ #e5484d, xanh lá #2ea043, bát xanh dương #3366d9. Bàn cam (H ~ 10-20), tay vàng (H ~ 25-35).
HSV_RANGES = {
    "red": [((0, 110, 70), (6, 255, 255)), ((172, 110, 70), (179, 255, 255))],
    "green": [((45, 90, 50), (85, 255, 255))],
    "blue": [((100, 120, 60), (130, 255, 255))],
}
MIN_AREA = {"red": 25, "green": 25, "blue": 150}      # điểm ảnh; nhỏ hơn thì bỏ (nhiễu / vật bị che gần hết)


def _camera_rays():
    x = CAM_XAXIS / np.linalg.norm(CAM_XAXIS)           # trực chuẩn hoá như MuJoCo (xyaxes khai báo làm tròn 3-4 chữ số)
    z = np.cross(x, CAM_YAXIS)
    z /= np.linalg.norm(z)
    y = np.cross(z, x)
    return np.stack([x, y, z], axis=1)                  # cột = trục camera trong world; camera nhìn theo -z


def pixel_to_world(u, v, plane_z):
    """Điểm ảnh (u, v) -> (x, y) trên mặt phẳng nằm ngang z = plane_z (tia từ tâm camera)."""
    f = (IMG_H / 2) / math.tan(math.radians(CAM_FOVY_DEG) / 2)
    d_cam = np.array([(u - IMG_W / 2) / f, -(v - IMG_H / 2) / f, -1.0])
    d = _camera_rays() @ d_cam
    t = (plane_z - CAM_POS[2]) / d[2]
    p = CAM_POS + t * d
    return float(p[0]), float(p[1])


def world_to_pixel(x, y, z):
    f = (IMG_H / 2) / math.tan(math.radians(CAM_FOVY_DEG) / 2)
    d = np.array([x, y, z]) - CAM_POS
    c = _camera_rays().T @ d
    return IMG_W / 2 + f * c[0] / -c[2], IMG_H / 2 - f * c[1] / -c[2]


def color_mask(img_rgb, color):
    hsv = cv2.cvtColor(np.ascontiguousarray(img_rgb), cv2.COLOR_RGB2HSV)
    m = np.zeros(hsv.shape[:2], np.uint8)
    for lo, hi in HSV_RANGES[color]:
        m |= cv2.inRange(hsv, np.array(lo), np.array(hi))
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))


def blobs(img_rgb, color):
    """Các đốm của một màu, lớn nhất trước: [{u, v, area, circ, bbox}]. circ = 4πA/P² (bóng ~ 0,8+, hộp thấp hơn)."""
    m = color_mask(img_rgb, color)
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    out = []
    for c in cnts:
        a = cv2.contourArea(c)
        if a < MIN_AREA[color]:
            continue
        p = cv2.arcLength(c, True)
        mo = cv2.moments(c)
        out.append({"u": mo["m10"] / mo["m00"], "v": mo["m01"] / mo["m00"], "area": a,
                    "circ": 4 * math.pi * a / (p * p) if p else 0.0, "bbox": cv2.boundingRect(c)})
    return sorted(out, key=lambda b: -b["area"])


def scan(img_rgb):
    """Quét một ảnh rear: {"red": [...], "green": [...], "blue": [...]} (đốm theo từng màu)."""
    return {c: blobs(img_rgb, c) for c in HSV_RANGES}


# Độ tròn >= ngưỡng thì là bóng, thấp hơn là hộp. Ngưỡng phụ thuộc nguồn ảnh vì nén mp4 làm đốm kém tròn đi:
#   ảnh render thô (chấm trong mô phỏng): hộp 0,67-0,76, bóng 0,84-0,91 -> 0,80
#   ảnh giải mã từ dataset (mp4):         hộp 0,53-0,67, bóng 0,63-0,81 (trung vị 0,58-0,62 / 0,73-0,75) -> 0,67
CIRC_SPLIT_RAW = 0.80
CIRC_SPLIT_VIDEO = 0.67


def locate(img_rgb, color, shape=None, circ_split=CIRC_SPLIT_RAW):
    """Toạ độ (x, y, z) của vật `color` (red|green) và hình `shape` (box|ball). Không thấy / không chắc -> None.

    Nhiều đốm cùng màu (bốn vật): chọn theo độ tròn (bóng tròn nhất, hộp kém tròn nhất). Đốm được chọn phải đúng hình theo CIRC_SPLIT:
    nếu đốm đó sai hình (vật cần tìm bị tay che) thì trả None, thay vì trả toạ độ của vật khác."""
    bl = blobs(img_rgb, color)
    if not bl:
        return None
    if shape is not None and len(bl) > 1:
        bl = sorted(bl, key=lambda b: -b["circ"] if shape == "ball" else b["circ"])
    b = bl[0]
    if shape is not None and (b["circ"] >= circ_split) != (shape == "ball"):
        return None
    x, y = pixel_to_world(b["u"], b["v"], PLANE_Z[shape or "box"])
    return x, y, OBJ_Z[shape or "box"]


def locate_bowl(img_rgb):
    bl = blobs(img_rgb, "blue")
    if not bl:
        return None
    return pixel_to_world(bl[0]["u"], bl[0]["v"], PLANE_Z["bowl"])


def env_state_from_image(img_rgb, color, shape, circ_split=CIRC_SPLIT_RAW):
    """5 số [x, y, z vật mục tiêu, x, y bát] đo từ ảnh rear góc B; None nếu không thấy vật hoặc bát."""
    obj, bowl = locate(img_rgb, color, shape, circ_split), locate_bowl(img_rgb)
    if obj is None or bowl is None:
        return None
    return np.array([*obj, *bowl], dtype=np.float32)

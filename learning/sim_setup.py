"""Dùng chung cho ghi dataset và đánh giá policy AI: dựng env theo seed và đổi quan sát của env sang "ngôn ngữ" LeRobot.

Vì sao cần file này?
    Env của repo (env.py) trả quan sát theo kiểu riêng: obs["state"] là mảng 7 số, obs["images"] là dict ảnh theo tên camera trong
    MJCF. LeRobot thì muốn mỗi khung hình là một dict có tên trường chuẩn ("observation.state", "observation.images.<tên>", "action").
    File này là "bộ phiên dịch" giữa hai bên. record_dataset.py (ghi dữ liệu) và eval_policy.py (chấm AI) cùng dùng nó, nên dữ liệu
    lúc train và lúc chạy thật chắc chắn có cùng định dạng. Nếu hai bên lệch nhau (vd thứ tự khớp khác) thì AI học xong sẽ chạy sai.

Một khung hình LeRobot gồm:
    observation.state          6 số: 5 góc khớp (độ) + độ mở kẹp (0 đóng .. 100 mở)
    observation.images.front   ảnh camera trước (webcam), H x W x 3, uint8
    observation.images.wrist   ảnh camera cổ tay (arm_cam), H x W x 3, uint8
    action                     6 số: lệnh 5 khớp + lệnh kẹp, thang [-1, 1] như env.step nhận (env nhận 7 số, số kẹp lặp 2 lần)
    task                       câu mô tả nhiệm vụ (để sau này dùng VLA nhận lệnh chữ)

Seed: vật đặt đúng vị trí hộp của seed trong env chuẩn (box_sampling), bát theo seed. Seed ghi dữ liệu (TRAIN_SEEDS) và seed đánh giá
(EVAL_SEEDS, bộ 774 seed quen thuộc) KHÔNG trùng nhau, để kết quả đánh giá đo khả năng tổng quát chứ không phải học thuộc.

Muốn đổi gì thì sửa ở đây:
    - độ phân giải ảnh       -> IMAGE_H, IMAGE_W   (lớn hơn: thấy hộp rõ hơn nhưng train chậm, tốn GPU)
    - camera có sẵn          -> CAMERAS            (tên bên phải phải là tên <camera> trong assets/*.xml)
    - chọn camera cho 1 dataset -> record_dataset --cameras top,wrist  (không cần sửa code)
    - thêm trường quan sát    -> features() và to_frame()  (sửa CẢ HAI cho khớp, rồi ghi lại dataset)
Sau mỗi thay đổi ở đây phải ghi lại dataset và train lại: dataset cũ có định dạng cũ.
"""

import numpy as np

from .. import config
from ..env import SO101PickPlaceEnv
from ..renderer import OffscreenRenderer

# --- Hằng số định dạng dữ liệu -------------------------------------------------------------------------------------------------

FPS = config.CONTROL_FREQ                      # 30 khung hình / giây = số bước điều khiển mỗi giây (thực tế 31,25 Hz, xem
                                               # config.PHYSICS_SUBSTEPS). LeRobot dùng số này để biết "1 giây là bao nhiêu khung".
ENCODER_QUEUE = 1500                            # khung đệm mỗi camera cho bộ nén video streaming: mặc định 30 làm rớt khung khi máy bận (video ngắn hơn dữ liệu, lệch ảnh-hành động); ván dài nhất < 1000 khung
IMAGE_H, IMAGE_W = 480, 640                    # kích thước ảnh lưu vào dataset: 640x480 (đổi từ 320x240 ngày 09/12/2026 để train lại từ đầu; train trên Colab, máy nhà 4 GB chỉ chấm/ghi).
                                               # Đổi lại: hộp 4 cm trong camera trước chỉ còn khoảng 6x6 điểm ảnh.
from .camera_variants import rear_camera_name
CAMERAS = {"front": "frontcam", "wrist": "arm_cam", "top": "topcam", "rear": rear_camera_name()}   # tên trong dataset -> tên camera MJCF. "rear" theo biến SIM_REAR_CAM (a = rearcam, b = rearcam_b).
                                               # front: camera cố định chéo phía trước, đặt xa (hộp 4 cm ~6x6 điểm ảnh);
                                               # wrist: camera gắn cổ tay, đi theo tay (lúc ở home KHÔNG thấy hộp);
                                               # top: camera nhìn thẳng từ trên xuống, thấy cả bàn (hộp ~12x12 điểm ảnh);
                                               # rear: camera sát sau đế tay, chúc xuống bàn, giống bộ thật hay dựng (hộp ~12-15
                                               #   điểm ảnh, thấy hộp ở 97 % seed). Bộ camera mặc định từ 2026-11-27: rear + wrist.
CAMERAS.update(camera1="topcam", camera2="arm_cam")
                                               # Tên camera của SmolVLA: smolvla_base được train sẵn với camera1/2/3. Khi fine-tune ta
                                               # đổi tên camera dataset -> camera1/2 (rename_map trong configs/smolvla_finetune.yaml).
                                               # eval / DAgger đọc rename_map từ checkpoint (spec_from_features) nên camera1 trỏ đúng
                                               # camera đã học (top hay rear); hai dòng này chỉ là dự phòng cho checkpoint không có bảng.
DEFAULT_CAMERAS = ("front", "wrist")           # bộ camera mặc định từ 2026-12-10: front (frontcam, MJCF) + wrist
ENV_STATE_NAMES = ["box_x", "box_y", "box_z", "bowl_x", "bowl_y"]
                                               # "thông tin ăn gian" (privileged): toạ độ thật của vật và bát, đọc thẳng từ mô phỏng.
                                               # Robot thật không có; chỉ dùng để thí nghiệm "nếu AI biết chắc vật ở đâu thì
                                               # gắp được bao nhiêu" -> tách lỗi do NHÌN khỏi lỗi do ĐIỀU KHIỂN.
STATE_NAMES = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]   # tên 6 số trong state/action
TASKS = {"box": "Pick up the {color} box and place it in the bowl", "sphere": "Pick up the {color} ball and place it in the bowl"}
                                               # câu lệnh chữ. ACT KHÔNG đọc câu này (chỉ lưu kèm); SmolVLA sau này mới đọc.
EVAL_SEEDS = list(range(200)) + sorted(k for k in config.BOX_FIXED_SEEDS if k >= 200) + list(range(2000, 2500))
                                               # bộ 774 seed chấm điểm, giống bộ dùng để chấm policy viết tay -> so sánh được.
VAL_SEEDS = list(range(2500, 3000))           # bộ VALIDATION (500 seed): dùng để CHỌN checkpoint / mạng lái DAgger. Tách khỏi
                                               # EVAL_SEEDS để điểm cuối trên 774 seed không bị lạc quan vì đã dùng chính bộ đó để
                                               # chọn. Không trùng seed train (3000+), DAgger (6000+), chấm (0-199, cố định <= 1022,
                                               # 2000-2499). Vị trí hộp vẫn theo cùng 200 ô (seed % 200) nhưng điểm rơi trong ô khác.
TRAIN_SEED_START = 3000                       # seed 3000+ phủ cùng 200 ô vùng gắp như seed 0-199 nhưng điểm rơi khác.
                                               # Không bao giờ ghi dữ liệu từ EVAL_SEEDS, nếu không điểm chấm sẽ "ăn gian".


def features(cameras=DEFAULT_CAMERAS, env_state=False):
    """Mô tả các trường của một khung hình cho LeRobotDataset.create.

    LeRobot cần biết trước mỗi trường có kiểu gì, kích thước bao nhiêu, để tạo file parquet / video đúng.
    - "video": ảnh được nén thành mp4 (nhẹ hơn lưu từng ảnh rất nhiều); shape là (cao, rộng, 3 kênh màu).
    - "float32" shape (6,): một vector 6 số; "names" là tên từng số (để đọc dataset dễ hiểu, và để LeRobot khớp với robot thật).
    cameras: các camera đưa vào (tên khoá trong CAMERAS). env_state=True: thêm "observation.environment_state" (toạ độ vật, bát).
    ACT tự dùng MỌI trường observation.* có trong dataset làm đầu vào, nên chọn camera ở đây = chọn mạng được nhìn gì.
    """
    img = {"dtype": "video", "shape": (IMAGE_H, IMAGE_W, 3), "names": ["height", "width", "channels"]}
    vec = {"dtype": "float32", "shape": (6,), "names": STATE_NAMES}
    # dict(img) / dict(vec): tạo bản sao cho từng trường, để LeRobot sửa trường này không ảnh hưởng trường kia.
    feats = {"observation.state": vec, **{f"observation.images.{k}": dict(img) for k in cameras}, "action": dict(vec)}
    if env_state:
        feats["observation.environment_state"] = {"dtype": "float32", "shape": (len(ENV_STATE_NAMES),), "names": ENV_STATE_NAMES}
    return feats


def seed_scene(seed):
    """Vị trí hộp và bát của seed trong env chuẩn.

    Env chuẩn tự rải hộp theo seed (box_sampling.py). Ta dựng env chuẩn, reset với seed, đọc vị trí ra rồi đóng lại.
    Nhờ đó "seed 23" trong AI và trong replay policy viết tay là CÙNG một cảnh -> so sánh trực tiếp được.
    """
    base = SO101PickPlaceEnv(render_images=False, end_on_success=False)   # không cần ảnh, chỉ cần vị trí -> nhanh
    base.reset(seed=seed)
    xy, bowl = base.get_box_pos()[:2].tolist(), base.get_bowl_pos()[:2].tolist()   # [:2] = chỉ lấy x, y (bỏ độ cao z)
    base.close()
    return xy, bowl


def displaced_on_table(pos, initial, size, bowl, bowl_inner):
    """Trạng thái can thiệp của lô AI 10k: dịch ngang ≥1 cm, còn trên mặt bàn, ngoài miệng bát."""
    return (np.linalg.norm(pos[:2] - initial[:2]) >= .010 and abs(pos[2] - initial[2]) < .010
            and np.all(np.abs(pos[:2]) + size / 2 <= config.TABLE_HALF)
            and np.linalg.norm(pos[:2] - bowl[:2]) >= bowl_inner)


def make_env(seed, kind="box", size=0.04, color="#e5484d", images=True, grasp=None, xy_shift=(0.0, 0.0), *, xy=None, yaw=0.0, bowl=None, bowl_xy=None):
    """Env có một vật (hộp / bóng cỡ `size`) đặt ở vị trí hộp của seed. Trả (env, options cho reset).

    Dùng chế độ "lab_objects" của env (giống Studio Lab) để đổi được loại vật và kích thước; env chuẩn chỉ có hộp 3 cm.
    options = {"bowl_xy": ...} phải truyền vào env.reset(seed=..., options=options) để bát nằm đúng chỗ của seed.
    images=False dùng khi không cần ảnh (thí nghiệm chỉ toạ độ, hoặc dựng phần mô tả cảnh của replay): nhanh hơn nhiều.

    Env tự render 2 camera của config.CAMERA_NAMES ở 640x480; ta TẮT cái đó và tự render bằng renderer IMAGE_W x IMAGE_H (640x480) trong
    to_frame, chỉ những camera thí nghiệm cần (xem env._lr_renderer).
    """
    seed_xy, seed_bowl = seed_scene(seed) if xy is None or bowl_xy is None else (None, None)
    xy = seed_xy if xy is None else xy                    # xy / yaw: vị trí và góc xoay vật đặt thẳng (bảng bố cục demo), thay cho vị trí theo seed
    bowl_xy = seed_bowl if bowl_xy is None else bowl_xy   # bowl: cấu hình lab_bowl (vd {"shape": "box"} = hộp chữ nhật xám); bowl_xy: tâm bát / hộp
    obj = {"id": "target", "type": kind, "x": xy[0] + xy_shift[0], "y": xy[1] + xy_shift[1], "yaw": yaw, "size": size, "color": color}
    env = SO101PickPlaceEnv(render_images=False, end_on_success=False, lab_objects=[obj], lab_bowl=bowl)
    env.grasp_override = grasp      # cách gắp đã tìm sẵn (dict, xem policies.scripted_minjerk.decode_grasp); None = teacher tự chọn như mặc định
    # MuJoCo vẽ ảnh từ camera ảo trong mô hình (không phải ảnh chụp thật). Gắn renderer vào env để to_frame dùng.
    env._lr_renderer = OffscreenRenderer(env.model, IMAGE_W, IMAGE_H) if images else None
    env._renderer = env._lr_renderer           # để env.close() đóng luôn renderer (giải phóng bộ nhớ đồ hoạ)
    return env, {"bowl_xy": [float(v) for v in bowl_xy]}


def to_frame(env, obs, action, task, cameras=DEFAULT_CAMERAS, env_state=False):
    """Trạng thái hiện tại của env + action (7 số) -> một khung hình LeRobot.

    obs["state"] của env có 7 số: 5 góc khớp, 1 ô luôn bằng 0 (quirk của repo gốc), 1 số độ mở kẹp. Ta bỏ ô số 5.
    action của env có 7 số: 5 khớp + 2 ô kẹp giống hệt nhau. Ta chỉ lấy 6 số đầu.
    Khi đánh giá (eval_policy), action chưa có nên truyền np.zeros(7); trường "action" khi đó bị bỏ qua.
    Ảnh: render từ env.data ngay lúc gọi (cùng thời điểm với obs vừa nhận).
    """
    s = obs["state"]
    frame = {
        "observation.state": np.array([*s[:5], s[6]], dtype=np.float32),   # 5 khớp + kẹp; bỏ ô state[5] luôn = 0
        "action": np.array(action[:6], dtype=np.float32),
        "task": task,
    }
    for key in cameras:                        # vd key="wrist" -> render camera "arm_cam" -> frame["observation.images.wrist"]
        frame[f"observation.images.{key}"] = env._lr_renderer.render(env.data, CAMERAS[key])
    if env_state:                              # toạ độ thật của vật (x, y, z) và bát (x, y)
        box, bowl = env.get_box_pos(), env.get_bowl_pos()
        frame["observation.environment_state"] = np.array([*box, *bowl[:2]], dtype=np.float32)
    return frame


def spec_from_features(keys, rename_map=None):
    """Ngược lại của features(): từ tên các trường đầu vào của một mạng đã train, suy ra (camera, có env_state không).
    eval_policy / dagger dùng để dựng đúng loại quan sát mà mạng đó được train, không cần ghi tay.

    rename_map: bảng đổi tên camera lúc train (tên trong dataset -> tên mạng đòi, vd {"observation.images.rear":
    "observation.images.camera1"} của SmolVLA), đọc từ bộ tiền xử lý của checkpoint (xem eval_policy.rename_map_of). Có bảng thì
    trả về tên camera của DATASET (rear), to_frame dựng ảnh dưới tên đó và bộ tiền xử lý tự đổi sang camera1, giống hệt lúc train;
    ván DAgger ghi ra cũng mang tên của dataset nên gộp được với dataset gốc.
    """
    back = {new.split(".")[-1]: old.split(".")[-1] for old, new in (rename_map or {}).items()}
    names = (back.get(k.split(".")[-1], k.split(".")[-1]) for k in keys if k.startswith("observation.images."))
    # Bỏ những camera ta không có (vd camera3 / empty_camera_0 của SmolVLA): mạng tự bù ảnh trống cho chúng.
    cameras = tuple(n for n in names if n in CAMERAS)
    return cameras, "observation.environment_state" in keys


def to_env_action(action6):
    """Action 6 số của mạng -> 7 số env.step nhận (lệnh kẹp lặp cho cả hai ô).

    np.clip(-1, 1): mạng có thể đoán số hơi vượt khoảng (vd 1.03); env chỉ nhận [-1, 1] nên cắt lại cho an toàn.
    reshape(-1)[:6]: mạng có thể trả mảng dạng (1, 6); làm phẳng rồi lấy 6 số.
    """
    a = np.clip(np.asarray(action6, dtype=np.float32).reshape(-1)[:6], -1, 1)
    return np.array([*a, a[5]], dtype=np.float32)

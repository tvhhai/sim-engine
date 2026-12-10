"""Môi trường Gymnasium cho bài toán SO-101 gắp hộp bỏ vào bát (pick-and-place) trong MuJoCo.

Cách hiểu nhanh: env là "sân tập". Vòng lặp luôn là:
    obs, info = env.reset()                       # đặt lại sân tập, nhận quan sát đầu tiên
    loop:
        action = policy(obs)                      # policy nhìn quan sát, quyết định hành động
        obs, reward, terminated, truncated, info = env.step(action)   # env thực hiện hành động
"""

import gymnasium as gym
import mujoco
import numpy as np
from gymnasium import spaces

from . import box_sampling, config
from .renderer import OffscreenRenderer


class SO101PickPlaceEnv(gym.Env):
    """Robot SO-101 ảo thực hiện gắp hộp bỏ vào bát.

    Observation (quan sát):
        state:  (7,) float32 — [0..4] = 5 góc khớp tay (đơn vị ĐỘ), [5] = LUÔN BẰNG 0 (ô trống, xem _get_obs),
                [6] = độ mở kẹp (0 = đóng, 100 = mở)
        images: dict gồm ảnh 2 camera webcam và arm_cam, mỗi ảnh (H, W, 3) uint8 RGB

    Action (hành động):
        (7,) float32, mỗi số nằm trong [-1, 1]:
        5 số đầu = góc đích của 5 khớp tay (đã chuẩn hóa), số 6 và 7 = lệnh kẹp (-1 đóng, +1 mở)
    """

    metadata = {"render_modes": ["human", "rgb_array"], "render_fps": config.CONTROL_FREQ}

    def __init__(self, render_mode=None, render_images=True, end_on_success=True,
                 box_range=None, bowl_range=None, lab_objects=None, target_id=None, lab_bowl=None):
        # render_images=False: không render ảnh camera trong obs -> chạy nhanh hơn nhiều
        # (policy viết tay không cần ảnh nên thường tắt đi)
        # Kẹp THẬT: hộp chỉ được giữ bằng va chạm và ma sát thật của hai hàm kẹp (không có kẹp giả / snap-grasp).
        # end_on_success=False: ván KHÔNG dừng khi vừa thỏa điều kiện thành công, để policy chạy đủ mọi phase
        #   (thả, rút tay, về home). Khi đó đọc info["success"] ở bước CUỐI để biết hộp có còn nằm trong bát không.
        # box_range / bowl_range: nửa cạnh (mét) của ô vuông mà hộp / bát được đặt ngẫu nhiên trong đó mỗi lần reset.
        #   Mặc định lấy từ config (hộp ±3 cm, bát đứng yên). Cùng seed thì cùng vị trí.
        super().__init__()
        self.box_range = config.BOX_RANDOM_RANGE if box_range is None else box_range
        # box_range đặt tay (không None) nghĩa là người gọi muốn ô vuông cũ; mặc định theo config.BOX_SAMPLING
        self.box_sampling = "square" if box_range is not None else config.BOX_SAMPLING
        self.bowl_range = config.BOWL_RANDOM_RANGE if bowl_range is None else bowl_range
        self.render_mode = render_mode
        self.render_images = render_images
        self.end_on_success = end_on_success

        # Nạp mô hình MuJoCo từ file XML (robot, bàn, hộp, bát, camera)
        self.lab_objects = []
        # Bát: bán kính lòng và chiều cao tường dùng để chấm "hộp trong bát" (mặc định lấy từ config; Lab có thể đổi cỡ và màu bát)
        self.bowl_inner, self.bowl_height, self.bowl_color = config.BOWL_INNER_RADIUS, config.BOWL_HEIGHT, "#3366d9"
        self.bowl_shape, self.bowl_half = "round", (config.BOWL_INNER_RADIUS, config.BOWL_INNER_RADIUS)   # hộp chữ nhật: nửa dài/rộng lòng hộp (x, y)
        self.bowl_cfg = None
        self.drop_offset = np.zeros(2)   # ô thả riêng của vật đang gắp so với tâm bát (m). 0 = thả vào tâm (một vật); chế độ gắp nhiều vật đặt theo từng ô
        self.target_type, self.target_size = "box", 2 * config.BOX_HALF     # vật cần gắp: "box" (cạnh) hoặc "sphere" (đường kính)
        if lab_objects is not None:
            from .studio.scene import bowl_inner_half, bowl_shape, check_bowl_fits, normalize_bowl, normalize_objects, scene_model
            self.lab_objects = normalize_objects(lab_objects, target_id)
            bowl = normalize_bowl(lab_bowl)
            check_bowl_fits(self.lab_objects, bowl)
            self.model = scene_model(self.lab_objects, bowl)
            self.bowl_cfg = bowl                     # cấu hình bát đã chuẩn hoá (chế độ nhiều vật chia ô thả theo nó)
            self.bowl_shape, self.bowl_half = bowl_shape(bowl), bowl_inner_half(bowl)
            # bowl_inner: bát tròn = bán kính lòng; hộp chữ nhật = bán kính nội tiếp (nửa cạnh ngắn), dùng cho công cụ chỉ cần một số
            self.bowl_inner, self.bowl_height, self.bowl_color = min(self.bowl_half), bowl["height"], bowl["color"]
            target = next(o for o in self.lab_objects if o["body"] == "box")
            self.target_type, self.target_size = target["type"], target["size"]
        else:
            self.model = mujoco.MjModel.from_xml_path(config.SCENE_XML)
        # Độ gập của giá đỡ camera cổ tay (body wrist_cam_arm gập quanh trục x của chốt): đặt theo config
        cam_arm = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "wrist_cam_arm")
        if cam_arm >= 0:
            half = np.radians(config.WRIST_CAM_TILT_DEG) / 2
            self.model.body_quat[cam_arm] = [np.cos(half), np.sin(half), 0.0, 0.0]
        self.model.opt.timestep = config.PHYSICS_TIMESTEP
        # model = "bản thiết kế" (cố định); data = "trạng thái hiện tại" (thay đổi mỗi bước)
        self.data = mujoco.MjData(self.model)

        # Renderer chụp ảnh từ camera ảo (chạy ngoài màn hình, offscreen)
        if self.render_images:
            self._renderer = OffscreenRenderer(
                self.model, config.CAMERA_WIDTH, config.CAMERA_HEIGHT
            )
        else:
            self._renderer = None

        # Tra sẵn ID của các khớp / vật thể theo tên, để khỏi tra lại mỗi bước
        self._arm_joint_ids = [
            mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, name)
            for name in config.JOINT_NAMES[:5]  # 5 khớp tay (không gồm gripper)
        ]
        # Khớp hàm kẹp (robot thật chỉ có 1 hàm di động, hàm kia cố định)
        self._gripper_jnt = mujoco.mj_name2id(
            self.model, mujoco.mjtObj.mjOBJ_JOINT, "gripper"
        )
        self._box_body = mujoco.mj_name2id(
            self.model, mujoco.mjtObj.mjOBJ_BODY, "box"
        )
        self._bowl_body = mujoco.mj_name2id(
            self.model, mujoco.mjtObj.mjOBJ_BODY, "bowl"
        )
        # ee_site = điểm "đầu tay" (end-effector), nằm giữa 2 má kẹp. IK nhắm điểm này tới đích.
        self._ee_site = mujoco.mj_name2id(
            self.model, mujoco.mjtObj.mjOBJ_SITE, "ee_site"
        )
        self._bowl_default_xy = self.model.body_pos[self._bowl_body][:2].copy()   # vị trí bát gốc trong file XML

        # Khoảng điều khiển (min, max) của từng actuator, dùng để đổi action [-1,1] ra giá trị thật
        self._ctrl_ranges = self.model.actuator_ctrlrange.copy()

        self._grasped = False                 # THÔNG TIN: cả hai hàm kẹp đang cùng chạm hộp (không điều khiển gì cả)
        # Hai má kẹp, dùng để biết "hộp đang bị kẹp thật" (cả hai má cùng chạm hộp) 
        # Mỗi hàm gồm nhiều khối va chạm nhỏ (fixed_jaw_col_00..., moving_jaw_col_00...): {id geom: "fixed" | "moving"}
        self._pad_geoms = {}
        for g in range(self.model.ngeom):
            gname = mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_GEOM, g) or ""
            if gname.startswith("fixed_jaw_col"):
                self._pad_geoms[g] = "fixed"
            elif gname.startswith("moving_jaw_col"):
                self._pad_geoms[g] = "moving"
        box_joint = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, "box_joint")
        self._box_qpos_adr = self.model.jnt_qposadr[box_joint]
        self._box_dof_adr = self.model.jnt_dofadr[box_joint]

        # Nhớ trạng thái ban đầu để reset() khôi phục
        mujoco.mj_forward(self.model, self.data)
        self._init_qpos = self.data.qpos.copy()
        self._init_qvel = self.data.qvel.copy()

        # Khai báo không gian hành động và quan sát (theo chuẩn Gymnasium)
        self.action_space = spaces.Box(-1.0, 1.0, shape=(7,), dtype=np.float32)

        obs_spaces = {"state": spaces.Box(-np.inf, np.inf, shape=(7,), dtype=np.float32)}
        if self.render_images:
            obs_spaces["images"] = spaces.Dict({
                name: spaces.Box(0, 255, shape=(config.CAMERA_HEIGHT, config.CAMERA_WIDTH, 3), dtype=np.uint8)
                for name in config.CAMERA_NAMES
            })
        self.observation_space = spaces.Dict(obs_spaces)

        self._step_count = 0
        self.step_limit = None      # None: config.MAX_EPISODE_STEPS; Lab nhiều vật nâng lên cho mỗi lượt (studio/runner.py)
        self._viewer = None

    # ------------------------------------------------------------------
    # Giao diện Gymnasium: reset / step / render / close
    # ------------------------------------------------------------------

    def reset(self, seed=None, options=None):
        """Bắt đầu episode mới. Đặt robot về home, dịch hộp (và bát, nếu bowl_range > 0) ngẫu nhiên.

        seed: cùng seed => cùng vị trí hộp => kết quả lặp lại được (rất hữu ích khi debug).
        options (tùy chọn): {"box_xy": [x, y], "bowl_xy": [x, y]} đặt thẳng vị trí hộp / bát, thay cho vị trí ngẫu nhiên.
        Joint Lab: arm_qpos (5 góc rad), gripper_qpos (rad), box_yaw (rad).
        Các tư thế đặt tay vẫn được ổn định vật lý 50 bước trước khi trả observation.
        Trả về (obs, info).
        """
        super().reset(seed=seed)

        # Khôi phục trạng thái ban đầu
        mujoco.mj_resetData(self.model, self.data)      # xoá cả bộ nhớ ấm của solver (qacc_warmstart...): ván sau không phụ thuộc ván trước
        self.data.qpos[:] = self._init_qpos
        self.data.qvel[:] = self._init_qvel
        self.data.ctrl[:] = 0.0

        # Đặt tay về tư thế home
        for i, jname in enumerate(config.JOINT_NAMES[:5]):
            jid = self._arm_joint_ids[i]
            qadr = self.model.jnt_qposadr[jid]
            self.data.qpos[qadr] = config.HOME_QPOS_RAD[i]

        # Kẹp khép ở tư thế nghỉ (policy sẽ mở ra khi tiếp cận)
        fl_qadr = self.model.jnt_qposadr[self._gripper_jnt]
        self.data.qpos[fl_qadr] = config.GRIPPER_REST_RAD

        # Dịch vị trí hộp ngẫu nhiên trong ±box_range theo x và y (z giữ nguyên)
        box_qpos_adr = self._box_qpos_adr
        self.data.qpos[box_qpos_adr:box_qpos_adr + 3] = config.BOX_DEFAULT_POS + self.np_random.uniform(
            low=[-self.box_range, -self.box_range, 0.0], high=[self.box_range, self.box_range, 0.0]
        )
        if self.box_sampling == "sector":          # phủ đều vùng gắp được theo seed (xem box_sampling.py); seed 1-6 là các trường hợp cực biên
            self.data.qpos[box_qpos_adr:box_qpos_adr + 2] = box_sampling.box_xy_for_seed(seed)
        # Bát: luôn khôi phục về chỗ gốc, rồi (nếu bật) dịch ngẫu nhiên trong ±bowl_range. Rút số ngẫu nhiên SAU hộp
        # để vị trí hộp của mỗi seed không đổi khi bật random bát.
        self.model.body_pos[self._bowl_body][:2] = self._bowl_default_xy
        if self.bowl_range > 0:
            self.model.body_pos[self._bowl_body][:2] += self.np_random.uniform(-self.bowl_range, self.bowl_range, 2)
        if seed is not None and int(seed) in config.BOWL_FIXED_SEEDS:      # seed có bát đặt tay (vd. bát đối xứng hộp)
            self.model.body_pos[self._bowl_body][:2] = config.BOWL_FIXED_SEEDS[int(seed)]
        if "bowl_xy" in (options or {}):
            self.model.body_pos[self._bowl_body][:2] = options["bowl_xy"]
        opts = options or {}
        if "box_xy" in opts:                      # đặt tay vị trí hộp (không ảnh hưởng số ngẫu nhiên đã rút ở trên)
            self.data.qpos[box_qpos_adr:box_qpos_adr + 2] = opts["box_xy"]
        # Đặt hướng hộp về mặc định (quaternion đơn vị = không xoay)
        self.data.qpos[box_qpos_adr + 3:box_qpos_adr + 7] = [1, 0, 0, 0]
        # Hộp đứng yên (vận tốc = 0)
        box_dof_adr = self._box_dof_adr
        self.data.qvel[box_dof_adr:box_dof_adr + 6] = 0.0

        # Xóa trạng thái kẹp
        self._grasped = False

        # Đặt lệnh điều khiển (ctrl) bằng đúng vị trí hiện tại để robot không giật
        for i in range(5):
            jid = self._arm_joint_ids[i]
            qadr = self.model.jnt_qposadr[jid]
            self.data.ctrl[i] = self.data.qpos[qadr]
        self.data.ctrl[5] = config.GRIPPER_REST_RAD  # hàm di động khép

        # Joint Lab can start a rollout from the exact pose edited in its UI.
        if "arm_qpos" in opts:
            angles = np.asarray(opts["arm_qpos"], dtype=float)
            if angles.shape != (5,) or not np.all(np.isfinite(angles)):
                raise ValueError("arm_qpos must contain five finite angles in radians")
            for i, jid in enumerate(self._arm_joint_ids):
                lo, hi = self.model.jnt_range[jid]
                angle = np.clip(angles[i], lo, hi)
                self.data.qpos[self.model.jnt_qposadr[jid]] = angle
                self.data.ctrl[i] = angle
        if "gripper_qpos" in opts:
            angle = float(opts["gripper_qpos"])
            lo, hi = self.model.jnt_range[self._gripper_jnt]
            self.data.qpos[fl_qadr] = np.clip(angle, lo, hi)
            self.data.ctrl[5] = self.data.qpos[fl_qadr]
        if "box_yaw" in opts:
            half = float(opts["box_yaw"]) / 2
            self.data.qpos[box_qpos_adr + 3:box_qpos_adr + 7] = [np.cos(half), 0, 0, np.sin(half)]

        for obj in self.lab_objects:
            body = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, obj["body"])
            joint = self.model.body_jntadr[body]
            adr = self.model.jnt_qposadr[joint]
            half = np.radians(obj["yaw"]) / 2
            self.data.qpos[adr:adr + 7] = [obj["x"], obj["y"], 0.42 + obj["size"] / 2, np.cos(half), 0, 0, np.sin(half)]

        # Lab preview/blocked trials can skip settling to preserve the exact edited pose.
        for _ in range(0 if opts.get("skip_settle") else 50):
            mujoco.mj_step(self.model, self.data)

        mujoco.mj_forward(self.model, self.data)

        self._step_count = 0
        obs = self._get_obs()
        return obs, self._get_info()

    def step(self, action):
        """Thực hiện 1 hành động (1 bước điều khiển ~ 1/30 giây).

        Trả về (obs, reward, terminated, truncated, info):
            terminated = True khi THÀNH CÔNG (hộp đã vào bát)
            truncated  = True khi hết giờ (đủ MAX_EPISODE_STEPS bước mà chưa xong)
        """
        action = np.clip(action, -1.0, 1.0).astype(np.float32)

        # Đổi action từ thang [-1, 1] sang khoảng điều khiển thật của từng actuator.
        # 5 số đầu = góc đích của 5 khớp tay (MuJoCo tự kéo khớp tới góc đó bằng position actuator)
        for i in range(5):
            lo, hi = self._ctrl_ranges[i]
            self.data.ctrl[i] = lo + (action[i] + 1.0) * 0.5 * (hi - lo)

        # Gripper: action[5] trong [-1,1] -> góc đích của hàm di động [GRIPPER_CLOSED_RAD, GRIPPER_OPEN_RAD].
        gripper_val = config.GRIPPER_CLOSED_RAD + (action[5] + 1.0) * 0.5 * (config.GRIPPER_OPEN_RAD - config.GRIPPER_CLOSED_RAD)
        self.data.ctrl[5] = gripper_val

        # action[6] không được dùng (robot thật chỉ có 1 hàm di động)

        # Chạy vật lý: 1 bước điều khiển = PHYSICS_SUBSTEPS bước vật lý nhỏ (16 bước x 0.002s)
        for _ in range(config.PHYSICS_SUBSTEPS):
            mujoco.mj_step(self.model, self.data)

        # _grasped chỉ là THÔNG TIN ("cả hai hàm đang chạm hộp"), không gán vị trí hộp
        self._grasped = self._both_pads_touch_box()

        self._step_count += 1
        obs = self._get_obs()
        info = self._get_info()

        reward = self._compute_reward(info)
        terminated = bool(info["success"]) and self.end_on_success
        truncated = self._step_count >= (self.step_limit or config.MAX_EPISODE_STEPS)

        return obs, reward, terminated, truncated, info

    def render(self):
        """Trả về ảnh webcam (rgb_array) hoặc mở cửa sổ viewer tương tác (human)."""
        if self.render_mode == "rgb_array" and self._renderer is not None:
            return self._renderer.render(self.data, "webcam")
        elif self.render_mode == "human":
            self._render_human()
        return None

    def close(self):
        """Giải phóng tài nguyên renderer và viewer."""
        if self._renderer is not None:
            self._renderer.close()
        if self._viewer is not None:
            self._viewer.close()

    # ------------------------------------------------------------------
    # Hàm nội bộ (bắt đầu bằng dấu gạch dưới _)
    # ------------------------------------------------------------------

    def _both_pads_touch_box(self):
        """True nếu CẢ HAI má kẹp đang chạm hộp (dấu hiệu hộp đang bị kẹp thật)."""
        touching = set()
        for i in range(self.data.ncon):
            c = self.data.contact[i]
            for pad, other in ((c.geom1, c.geom2), (c.geom2, c.geom1)):
                if pad in self._pad_geoms and self.model.geom_bodyid[other] == self._box_body:
                    touching.add(self._pad_geoms[pad])
        return len(touching) == 2

    def select_lab_target(self, obj):
        """Đổi vật đang gắp trong cùng cảnh, giữ nguyên vị trí và vận tốc mọi vật."""
        body = self.model.body(obj["body"]).id
        joint = self.model.body_jntadr[body]
        self._box_body = body
        self._box_qpos_adr = self.model.jnt_qposadr[joint]
        self._box_dof_adr = self.model.jnt_dofadr[joint]
        self.target_type, self.target_size = obj["type"], obj["size"]
        self._grasped = self._both_pads_touch_box()

    def _get_obs(self):
        """Lấy quan sát hiện tại: state (7 số) và ảnh camera (nếu bật render_images)."""
        # Góc 5 khớp tay, đổi từ radian sang độ.
        # Lưu ý: mảng có 6 ô nhưng vòng lặp dưới chỉ điền 5 ô đầu, nên ô thứ 6 (state[5]) luôn = 0.
        # Độ mở kẹp được nối thêm vào cuối nên nằm ở state[6]. (Đây là quirk của repo gốc.)
        joint_pos = np.zeros(6, dtype=np.float32)
        for i, jid in enumerate(self._arm_joint_ids):
            qadr = self.model.jnt_qposadr[jid]
            joint_pos[i] = np.rad2deg(self.data.qpos[qadr])

        # Độ mở kẹp: 0 (đóng) đến 100 (mở hết)
        fl_qadr = self.model.jnt_qposadr[self._gripper_jnt]
        gripper_pos = self.data.qpos[fl_qadr]
        span = config.GRIPPER_OPEN_RAD - config.GRIPPER_CLOSED_RAD
        gripper_normalized = np.float32(np.clip((gripper_pos - config.GRIPPER_CLOSED_RAD) / span * 100.0, 0, 100))

        state = np.append(joint_pos, gripper_normalized).astype(np.float32)

        obs = {"state": state}
        if self.render_images and self._renderer is not None:
            obs["images"] = {
                name: self._renderer.render(self.data, name)
                for name in config.CAMERA_NAMES
            }
        return obs

    def box_settling(self, info):
        """True nếu hộp đã trong bát và đã được thả nhưng chưa nằm yên (đang trượt/lắc nốt). Dùng ở cuối ván: policy xong (phase 11) mà hộp còn đang
        chuyển động thì chờ thêm (tối đa config.SETTLE_WAIT_STEPS bước) rồi mới chấm, tránh chấm hỏng oan đúng lúc hộp đang lắc trong bát."""
        return bool(info["in_bowl_xy"] and info["in_bowl_z"] and not self._grasped and not info["success"])

    def settle(self, action, info):
        """Giữ nguyên `action` cho tới khi hộp nằm yên (hoặc hết SETTLE_WAIT_STEPS). Trả (obs, info, số bước đã chờ); obs None nếu không chờ."""
        obs, n = None, 0
        while n < config.SETTLE_WAIT_STEPS and self.box_settling(info):
            obs, _, _, _, info = self.step(action)
            n += 1
        return obs, info, n

    def _supported_stack_in_bowl(self):
        """Lần theo tiếp xúc chịu lực từ đáy khay tới vật đang chấm, kể cả qua nhiều tầng."""
        bodies = {self.model.body(obj["body"]).id for obj in self.lab_objects}
        base = self.model.geom("bowl_base").id
        supports = {}
        for contact in self.data.contact:
            if contact.dist > 0 or contact.efc_address < 0:
                continue
            normal_z = contact.frame[2]
            if abs(normal_z) < 0.5:  # Bỏ tiếp xúc ngang giữa các vật hoặc với thành khay.
                continue
            lower, upper = (contact.geom1, contact.geom2) if normal_z > 0 else (contact.geom2, contact.geom1)
            bottom, top = self.model.geom_bodyid[[lower, upper]]
            if top in bodies and (lower == base or bottom in bodies):
                supports.setdefault(bottom, set()).add(top)

        supported = set()
        pending = list(supports.get(self._bowl_body, ()))
        while pending:
            body = pending.pop()
            if body not in supported:
                supported.add(body)
                pending.extend(supports.get(body, ()))
        return self._box_body in supported

    def _get_info(self):
        """Thông tin phụ (không đưa vào policy AI): vị trí vật thể và cờ THÀNH CÔNG.

        success = hộp THẬT SỰ nằm trong bát, tức là cả 4 điều cùng đúng:
            1. tâm hộp cách tâm bát (theo chiều ngang) < BOWL_INNER_RADIUS (lòng bát, tới mặt trong tường)
            2. TÂM hộp thấp hơn miệng bát ít nhất BOX_IN_BOWL_MARGIN (5 mm), nên hộp nằm bên trong chứ không gác trên miệng. Dùng TÂM chứ
               không dùng đỉnh: hộp nằm nghiêng tựa thành bát vẫn ở trong bát dù một góc nhô cao hơn miệng. Hộp gác trên miệng có tâm
               ngang thành bát (xy >= lòng bát) và cao hơn miệng, nên vẫn bị loại bởi điều 1 và 2
            3. hộp đã được THẢ ra (không còn bị kẹp giữ)
            4. hộp đã nằm yên (tốc độ < SETTLED_SPEED), nên hộp đang rơi hay nảy chưa tính
        Trong cảnh Lab nhiều vật, vật cao hơn ngưỡng ở điều 2 vẫn đạt nếu nằm chồng trên các vật tựa vào đáy khay.
        Đây chính là chỗ "chấm điểm" một episode thành công hay không.
        """
        box_pos = self.data.xpos[self._box_body].copy()
        bowl_pos = self.data.xpos[self._bowl_body].copy()
        ee_pos = self.data.site_xpos[self._ee_site].copy()

        rim_z = bowl_pos[2] + self.bowl_height
        box_speed = float(np.linalg.norm(self.data.qvel[self._box_dof_adr:self._box_dof_adr + 3]))
        in_xy = self.in_bowl_xy(box_pos)
        in_z = bowl_pos[2] < box_pos[2] < rim_z - config.BOX_IN_BOWL_MARGIN
        released = not self._grasped
        settled = box_speed < config.SETTLED_SPEED
        if (len(self.lab_objects) > 1 and in_xy and released and settled
                and box_pos[2] >= rim_z - config.BOX_IN_BOWL_MARGIN):
            in_z = self._supported_stack_in_bowl()
        success = in_xy and in_z and released and settled

        return {
            "success": bool(success),
            "box_speed": box_speed,
            "in_bowl_xy": bool(in_xy),
            "in_bowl_z": bool(in_z),
            "box_pos": box_pos,
            "bowl_pos": bowl_pos,
            "ee_pos": ee_pos,
            "ee_to_box_dist": float(np.linalg.norm(ee_pos - box_pos)),
            "box_to_bowl_dist": float(np.linalg.norm(box_pos[:2] - bowl_pos[:2])),
        }

    def in_bowl_xy(self, xy):
        """Điểm (x, y) nằm trong lòng bát theo chiều ngang: bát tròn là khoảng cách < bán kính lòng, hộp chữ nhật là |dx| < nửa dài và |dy| < nửa rộng."""
        d = np.asarray(xy[:2], dtype=float) - self.data.xpos[self._bowl_body][:2]
        if self.bowl_shape == "box":
            return bool(abs(d[0]) < self.bowl_half[0] and abs(d[1]) < self.bowl_half[1])
        return bool(np.linalg.norm(d) < self.bowl_inner)

    def _compute_reward(self, info):
        """Phần thưởng (reward) mỗi bước, dùng cho RL. Imitation learning không cần tới.

        - Càng gần hộp càng ít bị trừ điểm.
        - Hộp được nhấc lên khỏi bàn: +1, rồi càng gần bát càng đỡ bị trừ.
        - Hộp vào bát: +5.
        """
        reward = 0.0
        # Shaping: khuyến khích tay lại gần hộp
        reward -= 0.1 * info["ee_to_box_dist"]
        # Thưởng khi hộp được nhấc lên khỏi mặt bàn
        if info["box_pos"][2] > 0.47:
            reward += 1.0
            # Shaping: khuyến khích đưa hộp lại gần bát
            reward -= 0.1 * info["box_to_bowl_dist"]
        # Thưởng khi đặt hộp vào bát
        if info["success"]:
            reward += 5.0
        return reward

    def _render_human(self):
        """Mở cửa sổ viewer tương tác của MuJoCo (chế độ render_mode='human')."""
        if self._viewer is None:
            import mujoco.viewer
            self._viewer = mujoco.viewer.launch_passive(self.model, self.data)
        else:
            self._viewer.sync()

    # ------------------------------------------------------------------
    # Hàm tiện ích: policy gọi để lấy vị trí vật thể (dùng cho policy viết tay)
    # ------------------------------------------------------------------

    def get_ee_pos(self):
        """Vị trí đầu tay (end-effector) trong hệ tọa độ world, đơn vị mét."""
        return self.data.site_xpos[self._ee_site].copy()

    def get_box_pos(self):
        """Vị trí hộp trong hệ tọa độ world."""
        return self.data.xpos[self._box_body].copy()

    def get_bowl_pos(self):
        """Vị trí bát trong hệ tọa độ world."""
        return self.data.xpos[self._bowl_body].copy()

    def get_drop_pos(self):
        """Điểm policy nhắm khi thả: tâm bát cộng ô thả của vật đang gắp (drop_offset, mặc định 0 nên một vật vẫn thả vào tâm)."""
        pos = self.data.xpos[self._bowl_body].copy()
        pos[:2] += self.drop_offset
        return pos

    @property
    def arm_joint_ids(self):
        return self._arm_joint_ids

    @property
    def ee_site_id(self):
        return self._ee_site

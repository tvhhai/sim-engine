"""cam_state: hằng số camera B khớp MJCF, chiếu hai chiều khớp nhau, và quét HSV ra đúng toạ độ thật trong mô phỏng."""

import mujoco
import numpy as np
import pytest

from sim_engine.learning import cam_state, four_objects, two_objects


@pytest.fixture(scope="module")
def scene():
    layout = four_objects.layout_for_seed(8000)
    env, options = four_objects.make_env(layout, "red_box")
    env.reset(seed=0, options=options)
    yield env, layout
    env.close()


def test_camera_constants_match_model(scene):
    env, _ = scene
    cid = mujoco.mj_name2id(env.model, mujoco.mjtObj.mjOBJ_CAMERA, "rearcam_b")
    assert np.allclose(env.data.cam_xpos[cid], cam_state.CAM_POS)
    assert np.isclose(env.model.cam_fovy[cid], cam_state.CAM_FOVY_DEG)
    # cột của _camera_rays là trục x, y, z của camera trong world = cam_xmat
    assert np.allclose(env.data.cam_xmat[cid].reshape(3, 3), cam_state._camera_rays(), atol=1e-4)


def test_projection_round_trip():
    for x, y, z in [(0.1, 0.1, 0.44), (-0.2, 0.05, 0.44), (0.0, -0.1, 0.42)]:
        u, v = cam_state.world_to_pixel(x, y, z)
        assert np.allclose(cam_state.pixel_to_world(u, v, z), (x, y), atol=1e-6)


def test_hsv_scan_matches_ground_truth(scene):
    env, _ = scene
    from sim_engine.learning import sim_setup
    img = env._lr_renderer.render(env.data, "rearcam_b")
    assert img.shape == (sim_setup.IMAGE_H, sim_setup.IMAGE_W, 3)
    pos = two_objects.positions(env)
    bowl = env.get_bowl_pos()
    found = 0
    for i in four_objects.IDS:
        color, shape = i.split("_")
        got = cam_state.locate(img, color, shape)
        if got is None:                      # bị tay che: được phép không thấy, nhưng không được trả toạ độ sai
            continue
        found += 1
        assert np.hypot(got[0] - pos[i][0], got[1] - pos[i][1]) < 0.012, i
    assert found >= 3
    b = cam_state.locate_bowl(img)
    assert np.hypot(b[0] - bowl[0], b[1] - bowl[1]) < 0.005

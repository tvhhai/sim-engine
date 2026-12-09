import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from sim_engine.env import SO101PickPlaceEnv
from sim_engine.policies import default_policy
from sim_engine.studio.runner import LabRun
from sim_engine.studio.scene import normalize_objects
from sim_engine.studio.server import Lab
from sim_engine.tools.make_replay import Recorder
from sim_engine.tools.object_replay import _make_env, _seed_scene, sweep_seed
from test_lab_run import pose, wait


def objects(count=5):
    return [dict(id=f"obj-{i}", type="sphere" if i % 2 else "box", color="#77bbdd",
                 x=.14 + i * .045, y=.02, yaw=20) for i in range(count)]


class LabSceneTests(unittest.TestCase):
    def test_high_box_requires_support_inside_bowl(self):
        import mujoco

        boxes = [dict(obj, type="box", size=.04) for obj in objects(2)]
        env = SO101PickPlaceEnv(render_images=False, lab_objects=boxes, target_id="obj-1")
        self.addCleanup(env.close)
        env.reset(seed=0, options={"bowl_xy": [-.21, -.15], "skip_settle": True})
        xy = env.get_bowl_pos()[:2]
        for obj in env.lab_objects:
            env.select_lab_target(obj)
            height = .485 if obj["id"] == "obj-1" else .444
            adr = env._box_qpos_adr
            env.data.qpos[adr:adr + 3] = [*xy, height]
        env.select_lab_target(next(obj for obj in env.lab_objects if obj["id"] == "obj-1"))
        mujoco.mj_step(env.model, env.data, nstep=150)
        self.assertGreater(env.get_box_pos()[2], env.get_bowl_pos()[2] + env.bowl_height)
        self.assertTrue(env._get_info()["success"])

        # Giữ nguyên XY và vận tốc, nhấc vật khỏi chồng: chỉ riêng vị trí trên khay chưa đủ để đạt.
        env.data.qpos[env._box_qpos_adr + 2] += .02
        mujoco.mj_forward(env.model, env.data)
        self.assertFalse(env._get_info()["success"])

    def test_five_objects_are_physical_bodies_with_selected_target(self):
        env = SO101PickPlaceEnv(render_images=False, lab_objects=objects(), target_id="obj-1")
        try:
            env.reset(seed=123, options={"skip_settle": True})
            self.assertEqual(len(env.lab_objects), 5)
            self.assertEqual(int(env.model.geom("box_geom").type[0]), 2)  # mjGEOM_SPHERE
            for obj in env.lab_objects:
                body = env.model.body(obj["body"]).id
                self.assertGreater(env.model.body_mass[body], 0)
                self.assertEqual(env.model.body_jntnum[body], 1)
                np.testing.assert_allclose(env.data.xpos[body][:2], [obj["x"], obj["y"]])
            self.assertTrue(any(name.startswith("fixed_jaw_col") for name in [env.model.geom(i).name for i in range(env.model.ngeom)]))
        finally:
            env.close()

    def test_invalid_count_duplicate_ids_and_color_are_rejected(self):
        for bad in ([], objects(6), [objects(1)[0]] * 2, [dict(objects(1)[0], color="red")]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                normalize_objects(bad)

    def test_blocked_bowl_and_target_have_zero_steps_and_hold_joint_pose(self):
        for coords in ({"wx": .44, "wy": .39}, {"bx": -.44, "by": -.38}):
            with self.subTest(coords=coords), tempfile.TemporaryDirectory() as directory:
                p = dict(pose(), pan=15, lift=-30, elbow=20, wflex=40, **coords)
                runner = LabRun(directory)
                runner.start(p)
                state = wait(runner)
                self.assertEqual(state["status"], "done", state)
                self.assertEqual(state["steps"], 0)
                self.assertTrue(state["blocked_reason"])
                data = json.loads((Path(directory) / "replay_lab.json").read_text(encoding="utf-8"))
                frame = data["episodes"][0]["frames"][0]
                self.assertEqual(frame["jq"][:4], [15, -30, 20, 40])

    def test_multi_object_rollout_records_every_body_and_pose(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = LabRun(directory)
            runner.start(dict(pose(), objects=objects(), target_id="obj-0"))
            state = wait(runner)
            self.assertEqual(state["status"], "done", state)
            data = json.loads((Path(directory) / "replay_lab.json").read_text(encoding="utf-8"))
            frames = data["episodes"][0]["frames"]
            self.assertGreater(len(frames), 1)
            for frame in frames:
                self.assertEqual(len(frame["objects"]), 5)
                self.assertIn("wrist_cam_arm", frame["pose"])
                self.assertEqual(len(frame["objects"][1]["quat"]), 4)

    def test_all_mode_keeps_first_object_in_bowl_when_switching_to_second(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = LabRun(directory)
            items = [
                dict(id="box", type="box", size=.025, x=-.08109, y=.00811, yaw=6),
                dict(id="ball", type="sphere", size=.025, x=.07, y=.03),
                dict(id="other", type="box", size=.025, x=.35, y=.2),
            ]
            runner.start(dict(pose(), pan=-.4, lift=-34.5, elbow=17.1, wflex=75.4, wroll=-5.5, grip=-.1,
                              wx=-.19755, wy=.08118, objects=items, target_id="box",
                              bowl={"radius": .065, "height": .05}, target_ids=["box", "ball"]))
            result = wait(runner)
            self.assertTrue(result.get("success"), result)
            episode = json.loads((Path(directory) / "replay_lab.json").read_text(encoding="utf-8"))["episodes"][0]
            self.assertTrue(episode["bowl_geoms"])
            self.assertEqual(episode["placements"], [{"id": "box", "status": "placed"}, {"id": "ball", "status": "placed"}])
            frames = episode["frames"]
            self.assertEqual(frames[0]["target_id"], "ball")
            self.assertEqual([f["t"] for f in frames], list(range(len(frames))))
            first_box = next(f for f in frames if f["target_id"] == "box")
            self.assertLess(np.linalg.norm(np.array(first_box["objects"][1]["pos"][:2]) - episode["bowl"][:2]), .06)
            self.assertTrue(all(f["ph"] != 10 for f in frames if f["target_id"] == "ball"))
            self.assertEqual(first_box["ph"], 1)
            self.assertEqual(frames[-1]["phn"], 11)

    def test_preview_switches_target_and_preserves_runner(self):
        lab = Lab()
        runner = lab.runner
        try:
            lab.set_scene(dict(pose(), objects=objects(2), target_id="obj-1"))
            self.assertIs(lab.runner, runner)
            self.assertEqual(len(lab.env.lab_objects), 2)
            np.testing.assert_allclose(lab.env.get_box_pos()[:2], [.185, .02])
            self.assertIn("wrist_cam_arm", lab.snapshot()["pose"])
        finally:
            lab.env.close()

    def test_pick_clears_an_eight_centimeter_bowl(self):
        with tempfile.TemporaryDirectory() as directory:
            runner = LabRun(directory)
            items = [
                dict(id="ball", type="sphere", size=.04, x=-.045, y=.12),
                dict(id="box", type="box", size=.04, x=.0230386, y=.1194492),
            ]
            runner.start(dict(pose(), lift=-91.7, elbow=88.8, wflex=51.6, grip=-.1,
                              wx=-.229998, wy=-.1343581, objects=items, target_ids=["box"],
                              bowl={"radius": .055, "height": .08}))
            result = wait(runner)
            self.assertTrue(result.get("success"), result)
            episode = json.loads((Path(directory) / "replay_lab.json").read_text(encoding="utf-8"))["episodes"][0]
            first_carry = next(f for f in episode["frames"] if f["ph"] == 6)
            rim_z = episode["bowl"][2] + .08
            self.assertGreater(first_carry["box"][2] - .02, rim_z)


if __name__ == "__main__":
    unittest.main()


class ObjectAndBowlConfigTests(unittest.TestCase):
    def test_scripted_teacher_intercepts_ball_already_rolling_at_reset(self):
        self.assertTrue(sweep_seed((2317, "sphere", .04))["ok"])

    def test_scripted_teacher_replans_a_four_centimeter_box_grasp(self):
        self.assertTrue(sweep_seed((246, "box", .04))["ok"])

    def test_scripted_teacher_picks_far_box_without_regrasping(self):
        for seed in (87, 100, 245):
            with self.subTest(seed=seed):
                xy, bowl = _seed_scene(seed)
                env = _make_env(xy, "box", .04)
                try:
                    episode = Recorder(env, default_policy(env)).run(seed, options={"bowl_xy": bowl})
                finally:
                    env.close()
                self.assertTrue(episode["success"])
                frames = episode["frames"]
                self.assertEqual(sum(f["ph"] == 2 and f["phn"] == 3 for f in frames), 1)
                self.assertEqual(sum(f["ph"] == 4 and prev["ag"] >= 0 > f["ag"]
                                     for prev, f in zip(frames, frames[1:])), 1)

    def test_scripted_teacher_retimes_box_and_sphere(self):
        for seed, kind in ((87, "box"), (179, "box"), (2317, "sphere")):
            with self.subTest(seed=seed, kind=kind):
                xy, bowl = _seed_scene(seed)
                env = _make_env(xy, kind, .04)
                try:
                    reference = default_policy(env)
                    reference.TIMINGS = ()
                    options = {"bowl_xy": bowl}
                    before = Recorder(env, reference).run(seed, options=options)
                    after = Recorder(env, default_policy(env)).run(seed, options=options)
                finally:
                    env.close()
                self.assertTrue(before["success"] and after["success"])
                self.assertLess(after["steps"], before["steps"])

    def test_sizes_and_bowl_are_applied_to_the_model(self):
        import mujoco
        env = SO101PickPlaceEnv(render_images=False, lab_objects=[
            {"id": "a", "type": "sphere", "x": .15, "y": 0, "yaw": 0, "size": .04, "color": "#30a46c"}],
            lab_bowl={"color": "#ff0000", "radius": .06, "height": .05})
        m = env.model
        geom = m.geom("box_geom")
        self.assertAlmostEqual(float(geom.size[0]), .02)                      # đường kính 4 cm -> bán kính 2 cm
        self.assertAlmostEqual(float(m.geom("bowl_base").size[0]), .06)
        self.assertAlmostEqual(float(m.geom("bowl_wall_00").size[2]), .025)   # nửa chiều cao tường
        self.assertAlmostEqual(env.bowl_inner, .057)
        self.assertEqual(env.bowl_height, .05)
        self.assertAlmostEqual(float(m.mat_rgba[m.material("bowl_mat").id][0]), 1.0)

    def test_four_centimeter_objects_fit_six_centimeter_bowl(self):
        from sim_engine.studio.scene import check_bowl_capacity, normalize_bowl
        items = [{"type": kind, "size": .04} for kind in ("box", "box", "sphere", "box")]
        bowl = normalize_bowl({"radius": .06, "height": .08})
        check_bowl_capacity(items[:3], bowl)
        check_bowl_capacity(items, bowl)
        with self.assertRaises(ValueError):
            check_bowl_capacity(items, {**bowl, "radius": .035})

    def test_invalid_size_and_bowl_are_rejected(self):
        from sim_engine.studio.scene import normalize_bowl
        # Cảnh cũ có hộp 6 cm được đưa về giới hạn thử nghiệm 5 cm.
        self.assertEqual(normalize_objects([{"id": "a", "type": "box", "x": 0, "y": 0, "yaw": 0, "size": .06}])[0]["size"], .05)
        with self.assertRaises(ValueError):
            normalize_objects([{"id": "a", "type": "box", "x": 0, "y": 0, "yaw": 0, "size": float("nan")}])
        with self.assertRaises(ValueError):
            normalize_bowl({"radius": .5})
        from sim_engine.studio.scene import check_bowl_fits
        with self.assertRaises(ValueError):                       # bát bán kính 3 cm (lòng 5,4 cm) không chứa nổi hộp 4 cm + 2 cm chừa
            check_bowl_fits([{"size": .04}], normalize_bowl({"radius": .03}))
        check_bowl_fits([{"size": .04}], normalize_bowl({"radius": .033}))
        self.assertEqual(normalize_bowl(None)["radius"], .045)

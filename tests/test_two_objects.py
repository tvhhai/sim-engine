import math
import unittest

import mujoco

from sim_engine import config
from sim_engine.learning import two_objects


class TwoObjectsTest(unittest.TestCase):
    def test_fixed_layouts_valid_and_swapped(self):
        a, b = two_objects.fixed_layout("A"), two_objects.fixed_layout("B")
        for layout in (a, b):
            self.assertGreaterEqual(math.dist(layout["box"], layout["ball"]), two_objects.MIN_SEPARATION)
            self.assertGreaterEqual(min(math.dist(layout[k], layout["bowl"]) for k in ("box", "ball")), config.BOX_BOWL_CLEARANCE)
        self.assertAlmostEqual(math.dist(a["box"], b["ball"]), 0)
        self.assertAlmostEqual(math.dist(a["ball"], b["box"]), 0)

    def test_seed_layout_deterministic_and_near(self):
        first = two_objects.layout_for_seed(7000)
        self.assertEqual(first, two_objects.layout_for_seed(7000))
        for key in ("box", "ball"):
            self.assertLessEqual(math.hypot(first[key][0] - config.PICK_PAN_XY[0], first[key][1] - config.PICK_PAN_XY[1]), 0.35)

    def test_scoring_follows_object_id(self):
        for target, other in (("box", "ball"), ("ball", "box")):
            env, options = two_objects.make_env(two_objects.fixed_layout("A"), target, images=False)
            env.reset(seed=0, options=options)
            self.assertEqual(set(two_objects.positions(env)), {"box", "ball"})
            self.assertFalse(any(two_objects.in_bowl(env).values()))
            body = next(o for o in env.lab_objects if o["id"] == target)["body"]
            joint = env.model.body_jntadr[mujoco.mj_name2id(env.model, mujoco.mjtObj.mjOBJ_BODY, body)]
            adr = env.model.jnt_qposadr[joint]
            bowl = env.data.xpos[env._bowl_body]
            env.data.qpos[adr:adr + 3] = [bowl[0], bowl[1], bowl[2] + 0.02]
            mujoco.mj_forward(env.model, env.data)
            inside = two_objects.in_bowl(env)
            self.assertTrue(inside[target])
            self.assertFalse(inside[other])
            env.close()


if __name__ == "__main__":
    unittest.main()

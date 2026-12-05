"""DAgger miss-or-drop và lọc kẹp + nâng; eval_policy bàn giao cố định. Dùng mạng GIẢ (đứng yên, khép kẹp ngay) nên không cần LeRobot."""
import numpy as np
import pytest

from sim_engine.learning import dagger, eval_policy


class _Arr:
    def __init__(self, a):
        self.a = a

    def cpu(self):
        return self

    def numpy(self):
        return self.a


class _Part:
    def reset(self):
        pass


def _close_in_place(members, observation, device, task):
    s = np.asarray(observation["observation.state"], dtype=np.float32).reshape(-1)[:6].copy()
    s[5] = -1.0
    return _Arr(s)


@pytest.fixture
def fake_net(monkeypatch):
    for mod in (dagger, eval_policy):
        monkeypatch.setattr(mod, "act", _close_in_place)
        monkeypatch.setattr(mod, "camera_spec", lambda m: ((), True))
    return [(_Part(), _Part(), _Part())]


def test_miss_or_drop_hands_over_after_miss(fake_net):
    result, t_ai, frames = dagger.run_episode(6750, fake_net, "cpu", "sphere", 0.04, "x", 100, "miss-or-drop", 25, record=False)
    assert result == "teacher_ok" and t_ai == 26 and len(frames) > 100


def test_teacher_without_lift_is_dropped(fake_net, monkeypatch):
    monkeypatch.setattr(dagger, "MIN_LIFT_M", 10.0)              # không ván nào nhấc nổi 10 m: mọi đoạn thầy đều bị bỏ
    result, _, _ = dagger.run_episode(6750, fake_net, "cpu", "sphere", 0.04, "x", 100, "before-close", 25, record=False)
    assert result == "teacher_nolift"


def test_teacher_until_close_hands_over_before_teacher_close(fake_net):
    row, _ = eval_policy.run_episode(2510, fake_net, "cpu", "box", 0.04, "x", 120, teacher_until_close=True)
    assert 30 <= row["handoff_step"] <= 50 and row["close_err_mm"] is not None

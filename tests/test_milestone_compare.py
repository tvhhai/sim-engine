"""milestone_compare: quy tắc sàng lọc hướng xoay (2/3 noise) và bảng so gắp giữa hai mốc."""
import csv
import json

import pytest

from sim_engine.learning.colab import milestone_compare as mc


def write_turn(path, pos_pred, neg_pred):
    """10 seed thầy xoay +0,3, 9 seed thầy xoay -0,3, 1 seed gần 0; dự đoán theo từng noise."""
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seed", "noise", "expert_pan", "predicted_pan", "absolute_error"])
        for n in mc.NOISES:
            for s in range(10):
                w.writerow([s, n, 0.3, pos_pred[n], abs(0.3 - pos_pred[n])])
            for s in range(10, 19):
                w.writerow([s, n, -0.3, neg_pred[n], abs(-0.3 - neg_pred[n])])
            w.writerow([19, n, 0.01, 0.5, 0.49])
    return path


def test_seed_near_zero_is_excluded(tmp_path):
    g = mc.turn_groups(mc.read_turn_csv(write_turn(tmp_path / "a.csv", dict.fromkeys(mc.NOISES, 0.1), dict.fromkeys(mc.NOISES, -0.2))))
    assert g[202]["pos"][:2] == (10, 10) and g[202]["neg"][:2] == (9, 9)
    assert g[202]["pos"][2] == pytest.approx(0.2)


def test_pass_needs_two_of_three(tmp_path):
    old = write_turn(tmp_path / "old.csv", dict.fromkeys(mc.NOISES, 0.0), dict.fromkeys(mc.NOISES, -0.2))
    better = write_turn(tmp_path / "b.csv", {202: 0.2, 911: 0.2, 1531: -0.1}, dict.fromkeys(mc.NOISES, -0.2))
    assert mc.turn_compare(old, better)[0] is True
    one = write_turn(tmp_path / "c.csv", {202: 0.2, 911: -0.1, 1531: -0.1}, dict.fromkeys(mc.NOISES, -0.2))
    assert mc.turn_compare(old, one)[0] is False


def test_negative_side_must_not_get_worse(tmp_path):
    old = write_turn(tmp_path / "old.csv", dict.fromkeys(mc.NOISES, 0.0), dict.fromkeys(mc.NOISES, -0.2))
    flipped = write_turn(tmp_path / "f.csv", dict.fromkeys(mc.NOISES, 0.3), dict.fromkeys(mc.NOISES, 0.1))
    assert mc.turn_compare(old, flipped)[0] is False


def test_pick_compare_counts_and_seed_changes(tmp_path):
    def rows(oks):
        return {"rows": [{"seed": s, "ok": ok, "grasped": ok, "max_lift_mm": 60 if ok else 0, "close_err_mm": [30, 40, 0]}
                         for s, ok in oks.items()]}
    (tmp_path / "a.json").write_text(json.dumps(rows({1: True, 2: False, 3: False})))
    (tmp_path / "b.json").write_text(json.dumps(rows({1: False, 2: True, 3: True})))
    lines = mc.pick_compare(tmp_path / "a.json", tmp_path / "b.json")
    assert "dat: 1 -> 2" in lines and "xy_cm_trung_vi: 5.0 -> 5.0" in lines
    assert lines[-1] == "seed mới đạt [2, 3], mới hỏng [1]"

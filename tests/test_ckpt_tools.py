"""ckpt_tools: chỉ coi checkpoint là xong khi đủ file, đúng bước, safetensors đọc được; và phát hiện dataset khác bản đã train."""
import json

import numpy as np
import pytest

st = pytest.importorskip("safetensors.numpy")

from sim_engine.learning.colab import ckpt_tools as ct  # noqa: E402

NORM = "policy_preprocessor_step_5_normalizer_processor.safetensors"
STATS = {"observation.state": ([1.0, 2.0], [3.0, 4.0]), "action": ([0.1, -0.2], [0.5, 0.6])}


def make_checkpoint(run, step, frames=100, write_optimizer=True):
    ck = run / "checkpoints" / f"{step:06d}"
    model, state = ck / "pretrained_model", ck / "training_state"
    model.mkdir(parents=True)
    state.mkdir()
    for name in ("config.json", "train_config.json", "policy_postprocessor.json"):
        (model / name).write_text("{}")
    (model / "policy_preprocessor.json").write_text(json.dumps(
        {"steps": [{"registry_name": "normalizer_processor", "state_file": NORM}]}))
    norm = {f"{f}.{k}": np.asarray(v, dtype=np.float32) for f, (m, s) in STATS.items() for k, v in (("mean", m), ("std", s))}
    norm["action.count"] = np.asarray([frames], dtype=np.float32)
    st.save_file(norm, str(model / NORM))
    st.save_file({"w": np.ones(1000, dtype=np.float32)}, str(model / "model.safetensors"))
    (state / "training_step.json").write_text(json.dumps({"step": step}))
    for name in ("optimizer_param_groups.json", "scheduler_state.json"):
        (state / name).write_text("{}")
    st.save_file({"r": np.zeros(4, dtype=np.float32)}, str(state / "rng_state.safetensors"))
    if write_optimizer:
        st.save_file({"a": np.ones(10, dtype=np.float32), "z": np.ones(5000, dtype=np.float32)}, str(state / "optimizer_state.safetensors"))
    return ck


def test_complete_checkpoint_is_ready(tmp_path):
    ck = make_checkpoint(tmp_path, 7500)
    assert ct.problems(ck, 7500) == []
    assert ct.main(["ready", str(ck), "7500"]) == 0


def test_missing_optimizer_is_not_ready(tmp_path):
    ck = make_checkpoint(tmp_path, 7500, write_optimizer=False)
    assert any("optimizer_state" in p for p in ct.problems(ck, 7500))


def test_truncated_optimizer_is_not_ready(tmp_path):
    """File đang ghi dở: phần đầu còn, đuôi cụt -> không được coi là xong."""
    ck = make_checkpoint(tmp_path, 7500)
    f = ck / "training_state" / "optimizer_state.safetensors"
    f.write_bytes(f.read_bytes()[:-4000])
    assert any("optimizer_state" in p for p in ct.problems(ck, 7500))


def test_wrong_step_is_not_ready(tmp_path):
    ck = make_checkpoint(tmp_path, 5000)
    assert any("bước 5000" in p for p in ct.problems(ck, 7500))


def test_latest_complete_skips_partial(tmp_path):
    make_checkpoint(tmp_path, 2500)
    make_checkpoint(tmp_path, 5000)
    make_checkpoint(tmp_path, 7500, write_optimizer=False)
    assert ct.latest_complete(tmp_path) == 5000


def write_dataset(root, frames=100, shift=0.0):
    (root / "meta").mkdir(parents=True)
    (root / "meta" / "info.json").write_text(json.dumps({"total_episodes": 3, "total_frames": frames}))
    stats = {f: {"mean": [v + shift for v in m], "std": s} for f, (m, s) in STATS.items()}
    (root / "meta" / "stats.json").write_text(json.dumps(stats))
    return root


def test_same_data_matches(tmp_path):
    ck = make_checkpoint(tmp_path / "run", 5000)
    ds = write_dataset(tmp_path / "ds")
    assert ct.data_mismatch(ds, ck / "pretrained_model") == []


def test_same_data_detects_other_stats_and_size(tmp_path):
    ck = make_checkpoint(tmp_path / "run", 5000)
    assert any("mean" in p for p in ct.data_mismatch(write_dataset(tmp_path / "a", shift=0.01), ck / "pretrained_model"))
    assert any("khung" in p for p in ct.data_mismatch(write_dataset(tmp_path / "b", frames=99), ck / "pretrained_model"))


def test_pin_stats_then_stats_only_check(tmp_path):
    """Dataset v2 (thêm demo phục hồi): khác số khung và thống kê; ghim thống kê checkpoint thì --stats-only qua, kiểm đủ vẫn chặn."""
    from sim_engine.learning import dataset_edit
    ck = make_checkpoint(tmp_path / "run", 5000)
    ds = write_dataset(tmp_path / "v2", frames=120, shift=3.0)
    assert ct.main(["same-data", str(ds), str(ck / "pretrained_model"), "--stats-only"]) == 1
    dataset_edit.pin_stats(ds, ck / "pretrained_model")
    assert ct.main(["same-data", str(ds), str(ck / "pretrained_model"), "--stats-only"]) == 0
    assert ct.main(["same-data", str(ds), str(ck / "pretrained_model")]) == 1
    assert json.loads((ds / "meta" / "stats_dataset.json").read_text())["action"]["mean"][0] == pytest.approx(3.1)

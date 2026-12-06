"""Các ô Colab cho vòng nối 10k → 15k. Mỗi việc chạy nền độc lập."""
import json
import re
import time
from pathlib import Path

from .ckpt_tools import latest_complete, problems

DATA = "so101_four_rec10k_48"
PILOT = "smol10k_recovery48"
TRAIN = "smolvla_b_paired15k_r48"
BASE = "smolvla_four_colab"
MODEL_10K_SHA = "e3ca08a3e5c3feb485bf9643bbb1b6f8ce76d124dbbd8cf7aa9b87e3ebaa8fcf"
JOBS = ("prep15_r48", "train15_r48", "eval15_r48")


def launch(ctx, name, lines):
    # flock giữ khoá trong suốt việc nền, kể cả khi bấm lại ô.
    import subprocess
    import fcntl
    import os
    from tempfile import NamedTemporaryFile
    prefix = Path("/content") / name
    with prefix.with_suffix(".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(name, "đang chạy")
            return
        for suffix in (".done", ".failed"):
            prefix.with_suffix(suffix).unlink(missing_ok=True)
        with NamedTemporaryFile("w", dir="/content", delete=False, suffix=".sh") as script:
            script.write("\n".join(["set -eu", f"trap 'rc=$?; if [ $rc -eq 0 ]; then touch {prefix}.done; else touch {prefix}.failed; fi; rm -f \"$0\"' EXIT",
                                     ctx.env, "cd /content", *lines]))
        prefix.with_suffix(".start").write_text(str(int(time.time())))
        with prefix.with_suffix(".log").open("w") as log:
            subprocess.Popen(["bash", script.name], stdout=log, stderr=subprocess.STDOUT,
                             pass_fds=(lock.fileno(),), start_new_session=True,
                             env={**os.environ, "PYTHONUNBUFFERED":"1"})


def prepare(ctx):
    inputs = ["so101_bbv2_rearwrist", "so101_four_all_rearwrist", "so101_rec_box_bc",
              "so101_rec_box_md", "so101_rec_ball_bc", "so101_rec_ball_md", PILOT]
    raw = DATA + "_raw"
    ds = f"{ctx.D}/{DATA}"
    ck = f"{ctx.T}/{BASE}/checkpoints/010000"
    for name in inputs:
        if not Path(ctx.D, name).is_dir() and not Path(ctx.zips, name+".zip").is_file():
            raise FileNotFoundError(Path(ctx.zips, name+".zip"))
    lines = [f"""python -c "import hashlib; f=open('{ck}/pretrained_model/model.safetensors','rb'); assert hashlib.file_digest(f,'sha256').hexdigest()=='{MODEL_10K_SHA}', 'Checkpoint khac model 10k da thu demo'" """]
    for i, name in enumerate(inputs, 1):
        lines += [ctx.unzip(name), f"echo PREP {i}/11"]
    lines += [ctx.merge(raw, inputs, keep_video_files=True), "echo PREP 8/11",
              f"[ -d {ds} ] || python -m sim_engine.learning.dataset_edit drop {ctx.D}/{raw} {ds} 1576 "
              "--task 'Pick up the red box and place it in the bowl' --length 500", "echo PREP 9/11",
              f"python -m sim_engine.learning.dataset_edit pin-stats {ds} {ck}/pretrained_model", "echo PREP 10/11",
              f"python -m sim_engine.learning.paired_train prepare {ds} {ctx.D}/{PILOT}/turn_groups.json {ctx.D}/{PILOT}",
              f"python -m sim_engine.learning.recovery_release check-tail {ds} {ctx.D}/{PILOT}",
              f"""python -c "import json; f=lambda d: json.load(open(d+'/meta/info.json'))['total_frames']; assert f('{ds}')==302364+f('{ctx.D}/{PILOT}')" """,
              "echo PREP 11/11"]
    launch(ctx, JOBS[0], lines)


def train(ctx):
    if ctx.status(JOBS[0]) != "xong":
        raise RuntimeError("Chờ ô chuẩn bị báo xong")
    out, base = f"{ctx.T}/{TRAIN}", f"{ctx.T}/{BASE}"
    last = latest_complete(out)
    if last == 15000:
        print("Đã có checkpoint 015000")
        return
    if last not in (0, 12500):
        raise ValueError(f"Mốc lạ trong {out}: {last}")
    start = last or 10000
    parent = out if last else base
    ck = Path(parent, "checkpoints", f"{start:06}")
    errors = problems(ck, start)
    if errors:
        raise ValueError(errors)
    cfg = json.loads((ck/"pretrained_model/train_config.json").read_text())
    if (cfg["batch_size"], cfg["save_freq"], cfg["steps"]) != (16, 2500, 20000):
        raise ValueError("Checkpoint cần batch 16, lưu mỗi 2500, lịch 20000")
    launch(ctx, JOBS[1], [f"export PAIRED_DATASET={ctx.D}/{DATA}", f"echo START_STEP {start}",
        *ctx.train_until("", out, DATA, start, 15000, new_data=True, paired=True,
                         initial_run=None if last else base, log=f"/content/{JOBS[1]}.log")])


def eval_stem(step, kind):
    # Mốc đối chứng 10k cùng model, seed, nhiễu, giới hạn và chỉ số như vòng 16 ván.
    prefix = "paired" if step == 10000 else "paired48"
    return f"{prefix}_{step}_{kind}_" + ("h500" if kind == "four" else "h300")


def evaluate(ctx):
    if latest_complete(f"{ctx.T}/{TRAIN}") != 15000:
        raise RuntimeError("Cần checkpoint 015000 đã lưu đủ")
    lines = []
    for step in (10000, 12500, 15000):
        ck = f"{ctx.T}/{BASE if step == 10000 else TRAIN}/checkpoints/{step:06}/pretrained_model"
        for kind in ("box", "sphere", "four"):
            stem = eval_stem(step, kind)
            dst = f"{ctx.E}/{stem}.json"
            if kind=="four":
                cmd = f"four_objects --paired-noise --seeds {','.join(map(str,range(9000,9010)))}"
            else:
                cmd = f"eval_policy --quick --noise fixed --kind {kind} --seeds 2500-2519"
            lines += [f"[ -s {dst} ] || (python -u -m sim_engine.learning.{cmd} --policy {ck} --n-action-steps 10 "
                      f"--out {dst}.tmp && mv {dst}.tmp {dst})", f"echo EVAL {stem}"]
    launch(ctx, JOBS[2], lines)


def progress(ctx):
    for job in JOBS:
        log = Path(f"/content/{job}.log")
        if not log.exists():
            print(job, "chưa chạy")
            continue
        msg = log.read_text(errors="replace")
        status = ctx.status(job)
        marker = Path(f"/content/{job}.{'done' if status == 'xong' else 'failed'}")
        end = marker.stat().st_mtime if marker.exists() else time.time()
        elapsed = max(1, end-int(Path(f"/content/{job}.start").read_text()))
        if job==JOBS[0]:
            hits = re.findall(r"^PREP (\d+)/11", msg, re.M)
            n, total = int(hits[-1]) if hits else 0, 11
        elif job==JOBS[1]:
            origins = re.findall(r"^START_STEP (\d+)",msg,re.M)
            start = int(origins[-1]) if origins else 10000
            hits = re.findall(r"\bpaired_step=(\d+)",msg)
            current = int(hits[-1]) if hits else start
            n, total = max(0,current-start),15000-start
        else:
            n = sum(40 if "_four_" in s else 20 for s in re.findall(r"^EVAL (\S+)",msg,re.M))
            tail = re.split(r"^EVAL \S+", msg, flags=re.M)[-1]
            n += len(re.findall(r"^\[\d+/20\] seed |^bố cục \d+ · lệnh ", tail,re.M))
            total = 240
        if status=="xong":
            n=total
        eta = "đã dừng" if status=="LỖI" else (f"~{max(0,total-n)*elapsed/n/60:.0f} phút" if n else "đợi số đo đầu tiên")
        detail = f"{n}/{total}"
        if job == JOBS[1]:
            detail += f" bước lượt này (mốc {start + n:,}/15,000)"
        elif job == JOBS[2]:
            detail += " lượt chấm"
        else:
            detail += " công đoạn chuẩn bị"
        print(f"{job}: {status}, {detail}, đã chạy {elapsed/60:.1f} phút, ETA {eta}")
        if status=="LỖI":
            print(msg[-1500:])
        elif status == "đang chạy":
            last_line = next((line.strip() for line in reversed(msg.splitlines()) if line.strip()), "")
            if last_line:
                print("  Log cuối", last_line[-240:])


def results(ctx):
    from .milestone_compare import pick_compare
    for step in (10000, 12500, 15000):
        for kind in ("box","sphere"):
            path = lambda s: Path(ctx.E, eval_stem(s,kind)+".json")
            print(step, kind, *pick_compare(path(10000),path(step)), sep="\n")
            singles = json.loads(path(step).read_text())["rows"]
            eligible = sum(r["displaced_before_grasp_step"] is not None for r in singles)
            print("Tự nâng lại ≥2 cm sau khi vật dịch:", sum(r["recovered_lift"] for r in singles), "/", eligible)
            print("Tự nâng lại rồi bỏ vào bát:", sum(r["recovered_lift"] and r["ok"] for r in singles), "/", eligible)
        rows = json.loads(Path(ctx.E, eval_stem(step,"four")+".json").read_text())["rows"]
        correct = {(r["layout"],r["command"]):bool(r["correct_choice"]) for r in rows}
        layouts = {r["layout"] for r in rows}
        pairs = sum(correct[s,"red_"+shape] and correct[s,"green_"+shape] for s in layouts for shape in ("box","ball"))
        if len(correct)!=40 or len(layouts)!=10:
            raise ValueError("Thiếu lượt chấm")
        print(step, "đúng cả hai lệnh đổi màu", pairs, "/20; đúng ID",sum(correct.values()),"/40")
        print("Bỏ đúng vật vào bát", sum(r["ok"] for r in rows), "/40")
        for cmd in ("red_box", "red_ball", "green_box", "green_ball"):
            print(cmd, sum(correct[s, cmd] for s in layouts), "/10 chọn đúng")

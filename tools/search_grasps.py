"""Tìm cách gắp NGẮN NHẤT cho từng seed bằng chạy thử trong mô phỏng (thay cho việc quan sát seed hỏng rồi thêm ca vào code).

Cách dùng (đứng ở thư mục chứa sim_engine; Python của sim-engine là đủ, không cần LeRobot):
    python -m sim_engine.tools.search_grasps --kind box --seeds 774 --stride 13 --level quick --out results/grasp_search/pilot_box.json
    python -m sim_engine.tools.search_grasps --kind box --seeds file:hong.txt --mode fix --level full --out results/grasp_search/fix_box.json
    python -m sim_engine.tools.search_grasps --merge a.json b.json -o bang.json     # gộp các shard (--shard k/n) thành một bảng

Ý tưởng: teacher mặc định (ScriptedPolicyFinal) đã chạy thử vài cách gắp viết tay trên bản sao vật lý rồi chọn cách ít bước nhất. Công cụ này
mở rộng danh sách đó TỰ ĐỘNG và đo trên cả ván thật:
    A. roll cổ tay (hộp: -150..150° cách 15°, gồm các hướng khớp mặt hộp; bóng: hướng kẹp quanh bóng) và cách nhấc (direct / retry / hold)
    B. lệch điểm kẹp theo trục hàm và độ cao quanh cách tốt nhất của bước A
    C. nhịp chuyển động (tốc độ tiếp cận, mang, về nghỉ) quanh cách tốt nhất
Mỗi cách chạy một ván đầy đủ (không render); cách nào vượt số bước của cách tốt nhất hiện có thì bị cắt sớm. Cách tốt nhất phải còn
thành công khi vật lệch +-2 mm (kiểm "mong manh") mới được nhận. Kết quả ghi thành BẢNG theo seed; ghi demo dùng bảng đó bằng
`record_dataset --grasp-table`. Bảng KHÔNG dùng khi chấm (chấm trên bảng chính seed đó là ăn gian).

--mode fix: chỉ tìm cho seed mà teacher mặc định HỎNG. --mode improve: tìm cho mọi seed xem có rút ngắn được bước mà không hỏng không.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from .. import config
from ..learning import record_dataset, sim_setup
from ..policies.scripted_minjerk import ScriptedPolicyFinal, _FinalTiming, encode_grasp

JITTERS = ((0.002, 0.0), (-0.001, 0.002), (-0.001, -0.002))    # m: vật lệch ~2 mm theo ba hướng; cách mới phải gắp được cả ba

BOX_ROLLS = {"quick": (None, -100, -87, -45, 0, 45, 87, 100),
             "full": (None, *range(-150, 151, 15), -87, -100)}
BOX_CARRIES = {"quick": ("direct",), "full": ("direct", "retry")}
BOX_HEIGHTS = {"quick": (-.004, 0, .004), "full": (-.004, 0, .004)}
BOX_SIDES = {"quick": (-.004, 0, .004), "full": (-.008, -.004, 0, .004, .008)}
SPHERE_BEARINGS = {"quick": (None, 0, 30, 60, -30), "full": (None, 0, 30, 60, 90, -30, -60, -90)}
SPHERE_OFFSETS = {"quick": ((0, 0), (.004, 0), (0, .004)),
                  "full": tuple((h, s) for h in (-.004, 0, .004) for s in (-.004, 0, .004, .008))}


def timing_candidates(level):
    """Nhịp chuyển động thử ở bước C: nhịp có sẵn của teacher, thêm vài nhịp nhanh hơn (tiếp cận 0,06 m/bước, mang nhanh)."""
    base = ScriptedPolicyFinal.TIMINGS
    originals = (None, base[0], base[3]) if level == "full" else (None, base[0])
    carries = (None, ScriptedPolicyFinal.FAST_CARRY, ScriptedPolicyFinal.MEDIUM_CARRY)
    out = [t for t in base]
    out += [(.018, .25, 1.6, 2.5, .06), (None, .25, 1.4, 2.5, .06), (.018, .20, 1.6, 2.5, .045)]
    out += [_FinalTiming(o, c, short_arc=arc) for o in originals for c in carries for arc in ((False, True) if level == "full" else (False,))
            if not (o is None and c is None and not arc)]
    return out


def as_box_profile(profile):
    """Chuẩn hoá profile hộp về (độ cao, lệch hàm, staged, carry, roll cố định, giữ roll tiếp cận). None nếu không phải profile tuple."""
    if not isinstance(profile, tuple):
        return None
    defaults = (0, 0, True, "retry", None, False)
    return tuple(profile) + defaults[len(profile):]


class Search:
    def __init__(self, seed, kind, level):
        self.seed, self.kind, self.level = seed, kind, level
        self.best = None          # (steps, profile, timing)
        self.successes = []       # mọi cách thành công: (steps, profile, timing)
        self.tried, self.seen = 0, set()

    def run(self, grasp=None, shift=(0.0, 0.0), cap=None):
        info = {}
        ok, frames = record_dataset.run_episode(self.seed, self.kind, 0.04, "#e5484d", "t", cameras=(), grasp=grasp,
                                                xy_shift=shift, max_steps=cap, info_out=info)
        return ok and not info["capped"], len(frames), info

    def attempt(self, profile, timing=None):
        grasp = encode_grasp(profile, timing)
        key = json.dumps(grasp, sort_keys=True)
        if key in self.seen:
            return False
        self.seen.add(key)
        cap = self.best[0] - 1 if self.best else config.MAX_EPISODE_STEPS
        if cap < 30:
            return False
        ok, steps, _ = self.run(grasp, cap=cap)
        self.tried += 1
        if ok:
            self.successes.append((steps, profile, timing))
            if self.best is None or steps < self.best[0]:
                self.best = (steps, profile, timing)
                return True
        return False

    def robust(self, profile, timing):
        grasp = encode_grasp(profile, timing)
        return all(self.run(grasp, shift)[0] for shift in JITTERS)

    def stage_a(self):
        level = self.level
        if self.kind == "box":
            for roll in BOX_ROLLS[level]:
                for carry in BOX_CARRIES[level]:
                    self.attempt((0, 0, True, carry, roll, False))
        else:
            for bearing in SPHERE_BEARINGS[level]:
                for height, side in SPHERE_OFFSETS[level][:1]:
                    self.attempt((bearing, height, side))

    def stage_b(self):
        if not self.best:
            return
        _, profile, timing = self.best
        if self.kind == "box":
            base = as_box_profile(profile)
            if base is None:
                return
            for height in BOX_HEIGHTS[self.level]:
                for side in BOX_SIDES[self.level]:
                    for staged in ((True, False) if self.level == "full" else (base[2],)):
                        self.attempt((height, side, staged, *base[3:]), timing)
        else:
            if not isinstance(profile, tuple) or len(profile) != 3 or profile[0] == "intercept":
                return
            for height, side in SPHERE_OFFSETS[self.level]:
                self.attempt((profile[0], height, side), timing)

    def stage_c(self):
        if not self.best:
            return
        _, profile, _ = self.best
        for timing in timing_candidates(self.level):
            self.attempt(profile, timing)


def search_seed(seed, kind, level, mode):
    t0 = time.time()
    s = Search(seed, kind, level)
    base_ok, base_steps, info = s.run(None)
    record = {"base_ok": bool(base_ok), "base_steps": base_steps}
    chosen = info.get("chosen")
    if chosen is not None:
        s.seen.add(json.dumps(encode_grasp(*chosen), sort_keys=True))
        if base_ok:
            s.best = (base_steps, *chosen)
    if base_ok and mode == "fix":
        return dict(record, steps=base_steps, grasp=None, robust=None, tried=0, secs=round(time.time() - t0, 1), note="teacher mặc định đã đạt")
    s.stage_a()
    s.stage_b()
    s.stage_c()
    if not base_ok and s.best:                       # seed hỏng: có cách đạt thì thử cải thiện thêm quanh cách đó
        s.stage_b()
        s.stage_c()
    # Chọn cách nhanh nhất còn vững khi vật lệch 2 mm; cách mới chỉ được nhận nếu vững (seed hỏng: nhận cả cách không vững, ghi cờ)
    pick, robust_flag = None, None
    for steps, profile, timing in sorted(s.successes, key=lambda item: item[0]):
        if base_ok and steps >= base_steps:
            break
        if s.robust(profile, timing):
            pick, robust_flag = (steps, profile, timing), True
            break
    if pick is None and not base_ok and s.successes:
        pick, robust_flag = min(s.successes, key=lambda item: item[0]), False
    out = dict(record, tried=s.tried, secs=round(time.time() - t0, 1))
    if pick:
        out.update(steps=pick[0], grasp=encode_grasp(pick[1], pick[2]), robust=robust_flag)
    else:
        out.update(steps=base_steps if base_ok else None, grasp=None, robust=None,
                   note="không tìm được cách tốt hơn" if base_ok else "không tìm được cách gắp")
    return out


def parse_seeds(spec, stride):
    if spec == "774":
        seeds = list(sim_setup.EVAL_SEEDS)
    elif spec.startswith("file:"):
        raw = Path(spec[5:]).read_text(encoding="utf-8").replace(",", " ").replace("[", " ").replace("]", " ")
        seeds = [int(v) for v in raw.split()]
    elif spec.startswith("range:"):
        a, b = spec[6:].split(":")
        seeds = list(range(int(a), int(b)))
    else:
        seeds = [int(v) for v in spec.split(",")]
    return seeds[::stride]


def merge(paths, out):
    table = {}
    for path in paths:
        for kind, rows in json.loads(Path(path).read_text(encoding="utf-8")).items():
            table.setdefault(kind, {}).update(rows)
    Path(out).write_text(json.dumps(table, indent=1), encoding="utf-8")
    for kind, rows in table.items():
        better = sum(1 for r in rows.values() if r.get("grasp"))
        print(f"{kind}: {len(rows)} seed, {better} có cách mới")


def main():
    sys.stdout.reconfigure(encoding="utf-8")      # console Windows mặc định cp1258 không in được tiếng Việt
    parser =argparse.ArgumentParser(description="Tìm cách gắp ngắn nhất cho từng seed bằng chạy thử trong mô phỏng")
    parser.add_argument("--kind", choices=["box", "sphere"], default="box")
    parser.add_argument("--seeds", default="774", help="774 | file:<đường dẫn> | range:a:b | danh sách cách nhau dấu phẩy")
    parser.add_argument("--stride", type=int, default=1, help="lấy mỗi stride seed (chạy thử trên mẫu)")
    parser.add_argument("--mode", choices=["fix", "improve"], default="fix")
    parser.add_argument("--level", choices=["quick", "full"], default="quick")
    parser.add_argument("--shard", default="0/1", help="k/n: chạy phần k trong n phần để chạy song song")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--out")
    parser.add_argument("--merge", nargs="+")
    parser.add_argument("-o", dest="merge_out")
    args = parser.parse_args()
    if args.merge:
        merge(args.merge, args.merge_out)
        return
    k, n = map(int, args.shard.split("/"))
    seeds = parse_seeds(args.seeds, args.stride)[k::n][:args.limit]
    rows, out = {}, Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    for i, seed in enumerate(seeds, 1):
        rows[str(seed)] = search_seed(seed, args.kind, args.level, args.mode)
        out.write_text(json.dumps({args.kind: rows}, indent=1), encoding="utf-8")        # ghi dần: ngắt giữa chừng vẫn còn kết quả
        r = rows[str(seed)]
        print(f"[{i}/{len(seeds)}] seed {seed}: gốc {'đạt' if r['base_ok'] else 'HỎNG'} {r['base_steps']} bước -> "
              f"{r['steps']} bước {'(cách mới)' if r.get('grasp') else ''} | thử {r['tried']} cách, {r['secs']} s", flush=True)
    better = [r for r in rows.values() if r.get("grasp")]
    saved = sum((r["base_steps"] - r["steps"]) for r in better if r["base_ok"])
    fixed = sum(1 for r in better if not r["base_ok"])
    print(f"Xong {len(rows)} seed: {len(better)} có cách mới ({fixed} cứu seed hỏng, {len(better) - fixed} rút ngắn, tổng {saved} bước)")


if __name__ == "__main__":
    main()

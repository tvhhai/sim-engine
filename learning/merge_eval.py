"""Gộp các phần chấm `eval_policy --shard k/N` thành một file kết quả như chấm một mạch.

    python -m sim_engine.learning.merge_eval --out eval/full_sv30_box.json eval/full_sv30_box_s0.json eval/full_sv30_box_s1.json ...

Hàng (row) được xếp lại theo thứ tự seed của bộ chấm; file ra có "run.shard" = null và "run.merged_from" ghi các phần.
Báo lỗi nếu thiếu phần hoặc trùng seed.
"""
import argparse
import json
from pathlib import Path

from .eval_policy import summarize


def merge(paths):
    parts = [json.loads(Path(p).read_text(encoding="utf-8")) for p in paths]
    rows = [r for part in parts for r in part["rows"]]
    keys = [(r["seed"], r.get("rep", 0)) for r in rows]
    if len(set(keys)) != len(keys):
        raise ValueError("Có seed trùng giữa các phần")
    shards = sorted(int(p["run"]["shard"].split("/")[0]) for p in parts if p["run"].get("shard"))
    count = int(parts[0]["run"]["shard"].split("/")[1]) if parts[0]["run"].get("shard") else None
    if count is not None and shards != list(range(count)):
        raise ValueError(f"Thiếu phần: có {shards}, cần 0..{count - 1}")
    rows.sort(key=lambda r: (r["seed"], r.get("rep", 0)))
    head = parts[0]
    run = {**head["run"], "shard": None, "n_seeds": len(rows), "merged_from": [str(Path(p).name) for p in paths]}
    return {"policy": head["policy"], "kind": head["kind"], "size": head["size"], "run": run, "summary": summarize(rows), "rows": rows}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("parts", nargs="+")
    args = parser.parse_args()
    out = merge(args.parts)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

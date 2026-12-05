"""So hai mốc checkpoint SmolVLA (vd 005000 với 007500) theo đúng thứ tự trong bàn giao b5k_demo_audit/colab_7500/BAN_GIAO.md.

1. `turn_compare`: hướng xoay đế trên 20 cửa sổ validation (đầu ra của check_turn.py, mỗi seed x ba noise 202 / 911 / 1531).
   Nhóm dương: thầy xoay > +0,06 (10 seed); nhóm âm: < -0,06 (9 seed); seed gần 0 bị bỏ khỏi chỉ số theo chiều.
   QUA khi MAE nhóm dương giảm ở >= 2/3 noise VÀ số đúng dấu nhóm âm không giảm ở >= 2/3 noise. Đây là sàng lọc cho một thử nghiệm
   nhỏ (ba noise lặp trên cùng 20 cảnh, không phải mẫu độc lập), nên luôn in kèm trị số thay đổi.
2. `pick_compare`: chỉ chạy khi bước 1 QUA. Hộp / bóng cùng 20 seed 2500-2519, 500 bước, 10 action mỗi lần nhìn: số ván kẹp thật,
   nhấc >= 2 cm, đạt, trung vị khoảng cách XY lần khép đầu, seed mới đạt / mới hỏng.
"""

import csv
import json
import math
from statistics import median

DIR_THRESHOLD = 0.06
NOISES = (202, 911, 1531)
LIFT_MM = 20


def read_turn_csv(path):
    with open(path, newline="") as f:
        return [{"seed": int(r["seed"]), "noise": int(r["noise"]), "expert": float(r["expert_pan"]), "pred": float(r["predicted_pan"])}
                for r in csv.DictReader(f)]


def turn_groups(rows):
    """{noise: {'pos': (đúng dấu, số seed, MAE), 'neg': (...)}} cho một checkpoint."""
    out = {}
    for n in NOISES:
        rs = [r for r in rows if r["noise"] == n]
        pos = [r for r in rs if r["expert"] > DIR_THRESHOLD]
        neg = [r for r in rs if r["expert"] < -DIR_THRESHOLD]
        g = lambda xs, sign: (sum(1 for r in xs if r["pred"] * sign > 0), len(xs),
                              sum(abs(r["pred"] - r["expert"]) for r in xs) / len(xs) if xs else float("nan"))
        out[n] = {"pos": g(pos, 1), "neg": g(neg, -1)}
    return out


def turn_compare(csv_old, csv_new):
    """Trả (qua?, các dòng báo cáo, dict chi tiết)."""
    old, new = turn_groups(read_turn_csv(csv_old)), turn_groups(read_turn_csv(csv_new))
    mae_down = [new[n]["pos"][2] < old[n]["pos"][2] for n in NOISES]
    neg_kept = [new[n]["neg"][0] >= old[n]["neg"][0] for n in NOISES]
    lines = []
    for n in NOISES:
        (po, pn, pm), (no, nn, nm) = old[n]["pos"], old[n]["neg"]
        (po2, _, pm2), (no2, _, nm2) = new[n]["pos"], new[n]["neg"]
        lines.append(f"noise {n}: dương đúng dấu {po}/{pn} -> {po2}/{pn}, MAE {pm:.3f} -> {pm2:.3f} ({pm2 - pm:+.3f}) | "
                     f"âm đúng dấu {no}/{nn} -> {no2}/{nn}, MAE {nm:.3f} -> {nm2:.3f}")
    ok = sum(mae_down) >= 2 and sum(neg_kept) >= 2
    lines.append(f"MAE dương giảm ở {sum(mae_down)}/3 noise, đúng dấu âm không giảm ở {sum(neg_kept)}/3 noise -> {'QUA' if ok else 'KHÔNG QUA'}")
    return ok, lines, {"old": old, "new": new, "mae_pos_down": mae_down, "neg_sign_kept": neg_kept}


def pick_stats(rows):
    xy = [math.hypot(*r["close_err_mm"][:2]) / 10 for r in rows if r.get("close_err_mm")]
    return {"n": len(rows), "kep": sum(bool(r["grasped"]) for r in rows), "nang_2cm": sum(r.get("max_lift_mm", 0) >= LIFT_MM for r in rows),
            "dat": sum(bool(r["ok"]) for r in rows), "xy_cm_trung_vi": round(median(xy), 1) if xy else None}


def pick_compare(json_old, json_new):
    """So hai file kết quả eval_policy (cùng seed). Trả các dòng báo cáo."""
    old = {r["seed"]: r for r in json.load(open(json_old))["rows"]}
    new = {r["seed"]: r for r in json.load(open(json_new))["rows"]}
    if sorted(old) != sorted(new):
        raise ValueError(f"hai lần chấm khác bộ seed: {sorted(set(old) ^ set(new))}")
    a, b = pick_stats(list(old.values())), pick_stats(list(new.values()))
    gained = sorted(s for s in old if new[s]["ok"] and not old[s]["ok"])
    lost = sorted(s for s in old if old[s]["ok"] and not new[s]["ok"])
    return [f"{k}: {a[k]} -> {b[k]}" for k in a] + [f"seed mới đạt {gained}, mới hỏng {lost}"]

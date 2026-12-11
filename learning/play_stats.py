"""Số đo độ lệch giữa quỹ đạo sim (đích) và góc tay thật đo được trong lúc phát kịch bản. Thuần Python, test được.

Mỗi mẫu: (t giây, đích {khớp: giá trị}, đo được {khớp: giá trị}). Đơn vị: độ (kẹp: 0-100).
Với từng khớp tính:
  rms      sai số bình phương trung bình giữa đo được và đích cùng thời điểm
  max      sai số lớn nhất (trị tuyệt đối)
  mean     sai số có dấu trung bình: lệch hệ thống (khác 0 nhiều = sai độ lệch / dấu trong bảng đối chiếu, hoặc võng do trọng lực)
  lag_s    độ trễ tốt nhất: dịch đường đo được sớm lại bao nhiêu giây thì khớp đích nhất
  rms_lag  sai số sau khi bù độ trễ đó (phần còn lại không do trễ: biên độ, tốc độ, rung)
  jitter   độ rung: độ lệch chuẩn của đạo hàm bậc hai của góc đo được (độ/nhịp²), so với quỹ đạo đích
"""

import math

MAX_LAG_TICKS = 15


def _rms(values):
    return math.sqrt(sum(v * v for v in values) / len(values)) if values else float("nan")


def _second_diff_std(series):
    d2 = [series[i + 1] - 2 * series[i] + series[i - 1] for i in range(1, len(series) - 1)]
    if len(d2) < 2:
        return 0.0
    m = sum(d2) / len(d2)
    return math.sqrt(sum((v - m) ** 2 for v in d2) / len(d2))


def joint_stats(target, present, dt):
    """target, present: danh sách số cùng độ dài, lấy mẫu đều mỗi `dt` giây."""
    n = len(target)
    err = [p - t for p, t in zip(present, target)]
    best_lag, best_rms = 0, _rms(err)
    for lag in range(1, min(MAX_LAG_TICKS, n // 3) + 1):
        e = [present[k + lag] - target[k] for k in range(n - lag)]
        r = _rms(e)
        if r < best_rms:
            best_lag, best_rms = lag, r
    return {
        "rms": round(_rms(err), 2),
        "max": round(max(abs(e) for e in err), 2),
        "mean": round(sum(err) / n, 2),
        "lag_s": round(best_lag * dt, 3),
        "rms_lag": round(best_rms, 2),
        "jitter": round(_second_diff_std(present), 3),
        "jitter_target": round(_second_diff_std(target), 3),
    }


def play_report(samples, joints):
    """samples: [(t, target, present)] theo thứ tự thời gian. Trả {samples, duration_s, dt_s, joints: {khớp: thống kê}}."""
    if len(samples) < 10:
        raise ValueError("Quá ít mẫu để thống kê")
    ts = [s[0] for s in samples]
    dt = (ts[-1] - ts[0]) / (len(ts) - 1)
    return {
        "samples": len(samples),
        "duration_s": round(ts[-1] - ts[0], 2),
        "dt_s": round(dt, 4),
        "joints": {j: joint_stats([s[1][j] for s in samples], [s[2][j] for s in samples], dt) for j in joints},
    }

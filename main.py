"""Vibration trend classification and onset estimation.

Reads {"timestamps": [...], "values": [...]} from the .in file in
MAKEFUN_INPUT_DIR (default /input) and writes {"label": ..., "onset_time": ...}
to the matching .out file in MAKEFUN_OUTPUT_DIR (default /output).

Method: the inactive floor comes from the largest ratio gap below the
median; a window-11 median smooths the remaining level. A big elevation
that fell back is a spike; a sustained end-level gain is a rise or step,
its onset found by walking back from the end level. A change needs enough
readings on both sides of the onset.
"""

import json
import os

INS = ("insufficient_data", None)


def med(xs):
    s = sorted(xs)
    n = len(s)
    if not n:
        return 0.0
    m = n // 2
    return s[m] if n % 2 else 0.5 * (s[m - 1] + s[m])


def classify(t, v):
    n = len(t)
    if not n:
        return INS

    # Floor: largest ratio gap below the median (over 1.4x keeps low modes
    # out of the level; over 3x marks true inactive floor).
    sv = sorted(v)
    medv = med(v)
    ratio, thr = 1.4, None
    for a, b in zip(sv, sv[1:]):
        if 0.0 < a < medv and b > a and b / a > ratio:
            ratio, thr = b / a, (a * b) ** 0.5
    floor = [x < thr for x in v] if thr is not None else [False] * n
    strong = list(floor) if ratio > 3.0 else [False] * n

    # A strong-floor prefix that is not extremely low is a genuine low
    # baseline (a step), not an inactive period.
    ft = [x for x, f in zip(t, strong) if f]
    nt = [x for x, f in zip(t, strong) if not f]
    if ft and nt and max(ft) < min(nt):
        pre = med([x for x, f in zip(v, strong) if f])
        post = med([x for x, f in zip(v, strong) if not f])
        if post > 0.0 and pre >= 0.08 * post:
            floor = strong = [False] * n

    # Rules A/B: active readings exclude strong-floor blocks of 3 or more.
    blocked = [False] * n
    i = 0
    while i < n:
        if strong[i]:
            j = i
            while j + 1 < n and strong[j + 1]:
                j += 1
            if j - i >= 2:
                blocked[i:j + 1] = [True] * (j - i + 1)
            i = j + 1
        else:
            i += 1
    act = [i for i in range(n) if not blocked[i]]
    ta = [t[i] for i in act]
    if len(act) < 15 or ta[-1] - ta[0] < 14.0:
        return INS

    # Smoothed level: window-11 median of the non-floor readings.
    li = [i for i in range(n) if not floor[i]]
    if len(li) < 5:
        li = act
    lt = [t[i] for i in li]
    lv = [v[i] for i in li]
    m = len(lt)
    half = (11 if m >= 11 else m) // 2
    s = [med(lv[max(0, i - half):min(m, i + half + 1)]) for i in range(m)]

    k = min(m, max(3, m // 4))
    k3 = min(m, max(3, m // 3))
    b0 = med(s[:k3])
    b1 = med(s[m - k:])
    peak = max(s)
    noise = 1.4826 * med([abs(x - b0) for x in s[:k3]])
    if not noise:
        noise = 0.01 * b0 if b0 > 0.0 else 0.01
    rise_thr = max(0.15 * b0, 2.0 * noise)
    spike_thr = max(0.25 * b0, 3.0 * noise)

    # Spike first: a big elevation that fell back toward the baseline.
    spike = False
    if peak - b0 > spike_thr and peak - b1 > 0.4 * (peak - b0):
        te = b0 + 0.5 * spike_thr
        best_run, best_span, start = 0, 0.0, None
        for i in range(m + 1):
            if i < m and lv[i] > te:
                if start is None:
                    start = i
            elif start is not None:
                if i - start > best_run:
                    best_run, best_span = i - start, lt[i - 1] - lt[start]
                start = None
        spike = best_run >= 4 and best_span >= 2.0
    rise = not spike and b1 - b0 > rise_thr
    if not rise and not spike:
        # Rule C: a clear departure only at the very end (2-5 elevated
        # active readings, under 7 days) is not enough to confirm.
        dc = b0 + max(0.15 * b0, 3.0 * noise)
        run = 0
        for x in reversed([v[i] for i in act]):
            if x <= dc:
                break
            run += 1
        if 2 <= run <= 5:
            idx = len(ta) - run
            if idx >= 1 and ta[-1] - 0.5 * (ta[idx - 1] + ta[idx]) < 7.0:
                return INS
        return ("no_change", None)

    # Onset: walk back from the end level for a rise/step (a restart
    # transient cannot fake this); first sustained departure for a spike.
    d = b0 + max(0.10 * b0, 3.0 * noise)
    if rise:
        s2 = [med(s[max(0, i - 1):min(m, i + 2)]) for i in range(m)]
        band = max(0.10 * b0, 2.0 * noise)
        end = m - 1
        while end > 0 and s2[end - 1] >= b1 - band:
            end -= 1
        j = end - 1
        while j >= 0 and s2[j] > b0 + band:
            j -= 1
        onset = lt[end] if j < 0 else 0.5 * (lt[j] + lt[j + 1])
    else:
        oi = None
        for i in range(m):
            if s[i] > d:
                nxt = s[i:i + 8]
                if len(nxt) >= 3 and med(nxt) > d:
                    oi = i
                    break
        if oi is None:
            oi = s.index(peak)
        onset = lt[oi]
        for j in range(max(0, oi - 6), min(m - 1, oi + 6)):
            if lv[j] <= d:
                nxt = lv[j + 1:j + 4]
                if len(nxt) >= 2 and med(nxt) >= d:
                    onset = 0.5 * (lt[j] + lt[j + 1])
                    break
    onset = min(max(onset, t[0]), t[-1])

    # Confirmation: enough readings on both sides of the onset.
    post = [x for x in ta if x >= onset]
    pre = [x for x in ta if x < onset]
    if len(post) < 7 or len(pre) < 6 or post[-1] - post[0] < 14.0 or pre[-1] - pre[0] < 10.0:
        return INS
    if spike:
        return ("spike_recovery", round(onset, 4))

    # Shape: how much of the post-onset span the climb to the end level takes.
    target = b0 + 0.9 * (b1 - b0)
    t90 = lt[-1]
    for i in range(m):
        if lt[i] >= onset and s[i] >= target:
            nxt = s[i:i + 5]
            if len(nxt) >= 2 and med(nxt) >= target:
                t90 = lt[i]
                break
    span = lt[-1] - onset
    frac = (t90 - onset) / span if span > 0.0 else 0.0
    return ("sustained_rise" if frac > 0.4 else "step_stable", round(onset, 4))


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
    if not names:
        raise SystemExit("no .in file in MAKEFUN_INPUT_DIR")
    with open(os.path.join(in_dir, names[0]), encoding="utf-8") as fh:
        data = json.load(fh)
    label, onset = classify(
        [float(x) for x in data["timestamps"]],
        [float(x) for x in data["values"]],
    )
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, names[0][:-3] + ".out"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"label": label, "onset_time": onset}) + "\n")


if __name__ == "__main__":
    main()

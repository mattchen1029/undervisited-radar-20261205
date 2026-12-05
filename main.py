"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot of Roblox game records and writes a ranked list of at most
10 eligible game ids (visits < 25,000) most likely to pass 100,000 visits
within the 30 days after the snapshot.

I/O: reads /input/<id>.in, writes /output/<id>.out (argv[1]/argv[2] override
for local runs). Answer JSON: {"ranked": ["g123", ...]}.

Method: a random forest (200 trees, fitted offline on the kit's 12 public
practice snapshots) scores every eligible game from its 14-day daily-visits
trend, favorites share, session length, age and spike behaviour. A week whose
platform-wide median growth is clearly negative with few growing games is
treated as a no-breakout week and answered with an empty list. Otherwise the
games scoring at least 0.20 are listed, strongest first (at least the top 3,
at most 10). Output is fully deterministic.
"""

import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
THRESHOLD = 0.20
MIN_PICKS = 3
MAX_PICKS = 10
EMPTY_MED_SLOPE = -0.008
EMPTY_SHARE_POS = 0.235


def _slope(vals):
    """Log-linear slope of daily visits over the given days."""
    n = len(vals)
    if n < 2:
        return 0.0
    ys = [math.log(v) if v > 1 else 0.0 for v in vals]
    mx = (n - 1) / 2.0
    my = sum(ys) / n
    den = sum((x - mx) ** 2 for x in range(n))
    if den == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in enumerate(ys)) / den


def game_features(g):
    dv = g["daily_visits"]
    n = len(dv)
    last = dv[-1]
    last3 = sum(dv[-3:]) / 3.0
    last7 = sum(dv[-7:]) / 7.0
    prev3 = sum(dv[-6:-3]) / 3.0 if n >= 6 else last3
    first7 = sum(dv[:7]) / 7.0
    med = statistics.median(dv)
    s14 = _slope(dv)
    s7 = _slope(dv[-7:])
    s_first = _slope(dv[:7])
    need = 100000 - g["visits"]
    maxday = max(dv)
    recency = (n - 1) - dv.index(maxday)
    zeros = sum(1 for v in dv if v == 0)
    fav = g["favorites"] / g["visits"] if g["visits"] else 0.0

    f = {}
    f["log_last3"] = math.log10(last3) if last3 > 1 else 0.0
    f["log_visits"] = math.log10(g["visits"]) if g["visits"] > 1 else 0.0
    f["log_cov"] = math.log10(max(1.0, last3) * 30.0 / max(1, need))
    f["s14"] = max(-0.3, min(0.6, s14))
    f["s7"] = max(-0.5, min(1.5, s7))
    f["accel"] = max(-0.5, min(1.0, s7 - s_first))
    f["fav"] = fav
    f["sess"] = g["avg_session_min"]
    f["log_age"] = math.log(g["days_since_release"]) if g["days_since_release"] > 1 else 0.0
    f["old"] = 1.0 if g["days_since_release"] >= 60 else 0.0
    f["new"] = 1.0 if g["days_since_release"] <= 7 else 0.0
    f["r3"] = last3 / prev3 if prev3 > 1 else last3
    f["spike"] = maxday / med if med > 1 else maxday
    f["recency"] = float(recency)
    f["zeros"] = float(zeros)
    f["last_vs_7"] = last / last7 if last7 > 1 else float(last)
    f["w2"] = last7 / first7 if first7 > 1 else last7
    # interactions fitted with the model
    f["s_x_fav"] = f["s14"] * f["fav"] * 100.0
    f["s_x_sess"] = f["s14"] * f["sess"]
    f["s7_x_fav"] = f["s7"] * f["fav"] * 100.0
    f["cov_x_s"] = f["log_cov"] * f["s14"]
    f["fav2"] = f["fav"] ** 2
    f["s14_sq"] = f["s14"] ** 2
    f["sess_x_fav"] = f["sess"] * f["fav"]
    f["fresh"] = 1.0 if f["recency"] <= 1 else 0.0
    f["rising"] = 1.0 if f["last_vs_7"] > 1.1 else 0.0
    f["need_log"] = math.log10(need) if need > 1 else 0.0
    return f


def week_features(games):
    slopes = []
    tot_first = 0
    tot_last = 0
    for g in games:
        dv = g["daily_visits"]
        tot_first += sum(dv[:7])
        tot_last += sum(dv[-7:])
        slopes.append(_slope(dv))
    return {
        "med_slope": statistics.median(slopes) if slopes else 0.0,
        "share_pos": (sum(1 for s in slopes if s > 0.1) / len(slopes)) if slopes else 0.0,
        "platform_drift": tot_last / tot_first if tot_first > 0 else 1.0,
    }


def load_forest(path):
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data["features"], data["trees"]


def forest_score(features, trees, vec):
    total = 0.0
    for nodes in trees:
        i = 0
        while True:
            node = nodes[i]
            if node[0] == -1:
                total += node[1]
                break
            if vec[node[0]] <= node[1]:
                i = node[2]
            else:
                i = node[3]
    return total / len(trees)


def rank(snapshot):
    games = snapshot["games"]
    wk = week_features(games)
    if wk["med_slope"] < EMPTY_MED_SLOPE and wk["share_pos"] < EMPTY_SHARE_POS:
        return []
    feat_names, trees = load_forest(os.path.join(HERE, "weights.json"))
    scored = []
    for g in games:
        if g["visits"] >= 25000:
            continue
        f = game_features(g)
        vec = [f[name] for name in feat_names]
        scored.append((forest_score(feat_names, trees, vec), g["id"]))
    # strongest first; id breaks ties so the output is deterministic
    scored.sort(key=lambda p: (-p[0], p[1]))
    picks = [gid for p, gid in scored if p >= THRESHOLD][:MAX_PICKS]
    if len(picks) < MIN_PICKS:
        picks = [gid for _, gid in scored[:MIN_PICKS]]
    return picks


def find_input():
    if len(sys.argv) > 1:
        return sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)
    in_dir = "/input"
    names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
    if not names:
        raise FileNotFoundError("no .in file in /input")
    return os.path.join(in_dir, names[0]), None


def main():
    in_path, out_arg = find_input()
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    ranked = rank(snapshot)
    answer = json.dumps({"ranked": ranked}, separators=(",", ":"))
    if out_arg:
        out_path = out_arg
    else:
        case_id = os.path.splitext(os.path.basename(in_path))[0]
        out_path = os.path.join("/output", case_id + ".out")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(answer + "\n")


if __name__ == "__main__":
    main()

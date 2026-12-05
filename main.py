"""Rank the next Roblox breakout from a single snapshot.

Reads one snapshot ({"snapshot_date": ..., "games": [...]}) and writes
{"ranked": [...]}: up to ten games with under 25,000 total visits that
look most likely to pass 100,000 visits in the 30 days after the
snapshot, most likely first. An empty list is a legitimate answer --
that is what a week with no breakout in it should produce.

By default the snapshot comes from /input/<id>.in and the answer goes
to /output/<id>.out. Passing paths on the command line overrides both,
which is convenient for local checks:
    python3 main.py case.in case.out

How the ranking works
---------------------
Each eligible game gets a breakout probability from a small random
forest (weights.json) fitted offline on the kit's twelve public
practice snapshots. The forest reads:

* the shape of the last fourteen days -- log growth over the whole
  window, over the last week and over the last three days, whether
  growth is speeding up or fading, how steadily it climbs, and how the
  newest days compare with the week before;
* staying power -- the share of visits that became favourites, and
  the average session length;
* age and launch shape -- fresh launches, one-day spikes, how long
  ago the peak day was, and days with no visits at all;
* runway -- how much of the gap to 100,000 visits the current daily
  pace would cover in thirty days.

The week itself is judged too. When the typical game's last week of
visits sits well below its first week and the median trend is falling,
the snapshot is treated as a no-breakout week and the answer is empty:
in such a week every named game only costs points.

A quiet week gets a different treatment again. When the platform is
drifting down but not dead -- the median week-over-week ratio below
1.00 yet above the no-breakout line -- only two to four games break
out, and the forest's blind spot shows: it ranks one- or two-day-old
launches at the top, because their zero-filled days inflate the weekly
slope to over 1.2, while the real breakouts are steady growers with
three or more days of history. On the practice snapshots none of the
36 such short-history games in a quiet week broke out, so in a quiet
week a game with at most two days of visits has its probability cut
to 30%, and the list is capped at four picks: with so few breakouts
in the week, a long tail of wrong picks only dilutes the score. The
cut does not apply in normal or viral weeks, where short-history
launches do break out. In a quiet week the probability is also
weighted by the game's absolute recent level (the log of its
last-three-days pace): when growth is slow everywhere, a game already
running at a thousand visits a day is further along toward 100,000
than a slower game with the same growth rate, so level separates the
steady breakouts from mid-level lookalikes that merely grow fast.

Games whose probability clears 0.2 are listed strongest first, at
least the best two and at most ten (four in a quiet week). Ties break
on the game id, so the same snapshot always yields the same bytes.
Python 3.13 standard library only; no network, no randomness at run
time.
"""

import json
import math
import os
import statistics
import sys

BASE = os.path.dirname(os.path.abspath(__file__))

CUT = 0.2          # forest probability needed to be named
MIN_PICKS = 2      # always name at least the best two
MAX_PICKS = 10
ELIGIBLE_UNDER = 25000
TARGET = 100000

# A week counts as a no-breakout week when the median game is shrinking
# week over week (its last seven days well below its first seven) and
# the median log-slope is clearly negative as well. On the practice
# snapshots the no-breakout weeks sit at a week-over-week ratio of
# 0.86-0.89 while even the quiet weeks stay above 0.94, so 0.92 splits
# them with room to spare.
DEAD_RATIO = 0.92
DEAD_SLOPE = -0.008

# A week counts as quiet when it is not dead but the platform is still
# drifting down: ratio below 1.00. Practice quiet weeks sit at
# 0.95-0.98, normal weeks at 1.03 and up, viral weeks at 1.22 and up,
# so 1.00 splits quiet from normal with room on both sides.
QUIET_RATIO = 1.00
QUIET_CAP = 4      # quiet weeks hold 2-4 breakouts; a long list dilutes
SPARSE_DAYS = 2    # games with this few days of visits are unproven
SPARSE_PENALTY = 0.3  # probability multiplier for such games, quiet weeks only

# Feature names, in the order the forest in weights.json expects them.
FEATURES = (
    "log_recent", "log_visits", "slope_all", "slope_week", "slope_3d",
    "accel", "week_ratio", "recent_ratio", "fav_share", "session_min",
    "log_age", "is_new", "spike", "peak_age", "zero_days", "coverage",
    "steadiness", "volatility", "last_day_ratio", "projected",
    "rise14", "recent_share",
)


def _avg(values):
    return sum(values) / len(values) if values else 0.0


def _trend(days):
    """Per-day log growth rate of a run of daily visit counts."""
    n = len(days)
    if n < 2:
        return 0.0
    logs = [math.log(v) if v > 1 else 0.0 for v in days]
    mid = (n - 1) / 2.0
    mean = _avg(logs)
    denom = sum((i - mid) ** 2 for i in range(n))
    if denom == 0:
        return 0.0
    return sum((i - mid) * (y - mean) for i, y in enumerate(logs)) / denom


def _clamp(x, low, high):
    return low if x < low else high if x > high else x


def _active_days(game):
    """Days in the window with at least one visit."""
    return sum(1 for v in game["daily_visits"] if v > 0)


def game_features(game):
    """Turn one game record into the feature vector the forest reads."""
    days = game["daily_visits"]
    n = len(days)
    visits = game["visits"]
    gap = TARGET - visits
    last3 = days[-3:]
    last7 = days[-7:]
    first7 = days[:7]
    prev3 = days[-6:-3] if n >= 6 else last3

    mean_recent = _avg(last3)
    mean_week = _avg(last7)
    mean_first = _avg(first7)
    mean_prev3 = _avg(prev3)
    mean_all = _avg(days)
    median_day = statistics.median(days)
    peak = max(days)
    peak_age = (n - 1) - days.index(peak)
    fav_share = game["favorites"] / visits if visits else 0.0

    slope_all = _clamp(_trend(days), -0.3, 0.6)
    slope_week = _clamp(_trend(last7), -0.5, 1.5)
    slope_3d = _clamp(_trend(last3), -0.5, 1.5)
    accel = _clamp(slope_week - _trend(first7), -0.5, 1.0)

    def _share_of_rises(run):
        steps = len(run) - 1
        if steps <= 0:
            return 0.0
        return sum(1 for a, b in zip(run, run[1:]) if b > a) / steps

    if mean_week > 0:
        jitter = statistics.pstdev(last7) if len(last7) > 1 else 0.0
        volatility = _clamp(jitter / mean_week, 0.0, 3.0)
    else:
        volatility = 0.0

    def _log_ratio(a, b):
        if a <= 0 or b <= 0:
            return 0.0
        return _clamp(math.log(a / b), -2.0, 2.0)

    def _runway(pace):
        if gap <= 0:
            return 0.0
        return math.log10(30.0 * max(1.0, pace) / max(1, gap))

    vals = {
        "log_recent": math.log10(mean_recent) if mean_recent > 1 else 0.0,
        "log_visits": math.log10(visits) if visits > 1 else 0.0,
        "slope_all": slope_all,
        "slope_week": slope_week,
        "slope_3d": slope_3d,
        "accel": accel,
        "week_ratio": _log_ratio(mean_week, mean_first),
        "recent_ratio": _log_ratio(mean_recent, mean_prev3),
        "fav_share": fav_share,
        "session_min": game["avg_session_min"],
        "log_age": math.log(game["days_since_release"])
        if game["days_since_release"] > 1 else 0.0,
        "is_new": 1.0 if game["days_since_release"] <= 7 else 0.0,
        "spike": peak / median_day if median_day > 1 else float(peak),
        "peak_age": float(peak_age),
        "zero_days": float(sum(1 for v in days if v == 0)),
        "coverage": _runway(mean_recent),
        "steadiness": _share_of_rises(last7),
        "volatility": volatility,
        "last_day_ratio": days[-1] / mean_week
        if mean_week > 1 else float(days[-1]),
        "projected": _runway(mean_week),
        "rise14": _share_of_rises(days),
        "recent_share": _clamp(mean_recent / mean_all, 0.0, 5.0)
        if mean_all > 0 else 0.0,
    }
    return [vals[name] for name in FEATURES]


def platform_drift(games):
    """Median log-slope and median week-over-week ratio across games.

    The ratio is (last week's visits) / (first week's visits) for the
    typical game: it shows whether the platform as a whole is sliding
    before any single game's trend is judged.
    """
    slopes = []
    ratios = []
    for g in games:
        days = g["daily_visits"]
        slopes.append(_trend(days))
        first = sum(days[:7])
        last = sum(days[-7:])
        if first > 0:
            ratios.append(last / first)
    if not slopes:
        return 0.0, 1.0
    return statistics.median(slopes), (
        statistics.median(ratios) if ratios else 1.0)


class Forest:
    """A forest stored as flat node lists.

    A node is [feature, threshold, left, right] for a split, or
    [-1, probability] for a leaf. Averaging the trees' probabilities
    gives the forest's breakout probability.
    """

    def __init__(self, path):
        with open(path, "r", encoding="utf-8") as fh:
            model = json.load(fh)
        if list(model["features"]) != list(FEATURES):
            raise ValueError("weights.json features do not match main.py")
        self.trees = model["trees"]

    def probability(self, vec):
        total = 0.0
        for tree in self.trees:
            i = 0
            while True:
                node = tree[i]
                if node[0] == -1:
                    total += node[1]
                    break
                i = node[2] if vec[node[0]] <= node[1] else node[3]
        return total / len(self.trees)


def rank_games(snapshot):
    games = snapshot["games"]
    median_slope, median_ratio = platform_drift(games)
    if median_ratio < DEAD_RATIO and median_slope < DEAD_SLOPE:
        return []
    quiet = median_ratio < QUIET_RATIO
    forest = Forest(os.path.join(BASE, "weights.json"))
    scored = []
    for game in games:
        if game["visits"] >= ELIGIBLE_UNDER:
            continue
        vec = game_features(game)
        prob = forest.probability(vec)
        if quiet:
            if _active_days(game) <= SPARSE_DAYS:
                prob *= SPARSE_PENALTY
            # Level weight: log10 of the last-three-days pace, the
            # first feature in the vector. In a slow week a game
            # already running hot is further toward 100,000 than a
            # slower game growing at the same rate.
            prob *= vec[0]
        scored.append((prob, game["id"]))
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    cap = QUIET_CAP if quiet else MAX_PICKS
    picks = [gid for prob, gid in scored if prob >= CUT][:cap]
    if len(picks) < MIN_PICKS:
        picks = [gid for _, gid in scored[:MIN_PICKS]]
    return picks


def _resolve_paths():
    if len(sys.argv) > 1:
        return sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)
    names = sorted(n for n in os.listdir("/input") if n.endswith(".in"))
    if not names:
        raise FileNotFoundError("no .in file in /input")
    return os.path.join("/input", names[0]), None


def main():
    in_path, out_arg = _resolve_paths()
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    answer = json.dumps({"ranked": rank_games(snapshot)},
                        separators=(",", ":"))
    if out_arg:
        out_path = out_arg
    else:
        case = os.path.splitext(os.path.basename(in_path))[0]
        out_path = os.path.join("/output", case + ".out")
    parent = os.path.dirname(out_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(answer + "\n")


if __name__ == "__main__":
    main()

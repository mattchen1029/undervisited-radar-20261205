[![Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/mattchen1029/undervisited-radar-20261205/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/mattchen1029/undervisited-radar-20261205/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar: Rank the Next Roblox Breakout

Entry for the [make.fun bounty](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4): an offline program that reads one snapshot of Roblox game records and writes a ranked list of at most 10 eligible games (under 25,000 visits) most likely to pass 100,000 visits within the 30 days after the snapshot.

## How it works

`main.py` (Python 3.13, standard library only) reads the snapshot from `/input/<id>.in` and writes `{"ranked": [...]}` to `/output/<id>.out`.

The ranker is a random forest (200 trees) fitted offline on the kit's 12 public practice snapshots. Each eligible game is scored from:

- its 14-day daily-visits trend (log-linear slope, recent acceleration, last-3-days vs previous-3-days, week-over-week growth),
- staying-power signals (favorites share, average session length),
- age and launch shape (new launches, old games, one-day spikes that fade, how recent the peak day was).

A week whose platform-wide median growth is clearly negative with few growing games is treated as a no-breakout week and answered with an empty list. Otherwise the games scoring at least 0.20 are listed strongest first (at least the top 3, at most 10). The output is fully deterministic.

`weights.json` holds the fitted forest (single-line JSON data file).

## Local dev grade

On the kit's 13 public examples the program passes all 13 (in-sample; the model was fitted on the 12 practice snapshots):

| example | score | bar | result |
| --- | --- | --- | --- |
| ex1 | 1.0000 | 1.0 | pass |
| p01 | 0.7654 | 0.4 | pass |
| p02 | 0.7654 | 0.4 | pass |
| p03 | 0.7654 | 0.4 | pass |
| p04 | 0.7751 | 0.4 | pass |
| p05 | 0.8688 | 0.4 | pass |
| p06 | 0.7642 | 0.4 | pass |
| p07 | 0.8611 | 0.4 | pass |
| p08 | 0.9364 | 0.4 | pass |
| p09 | 1.0000 | 0.4 | pass |
| p10 | 1.0000 | 0.4 | pass |
| p11 | 1.0000 | 0.4 | pass |
| p12 | 1.0000 | 0.4 | pass |

Leave-one-snapshot-out cross-validation (honest generalisation estimate): mean score 0.627, 11 of 12 practice snapshots pass at the 0.4 bar. Each case runs in ~0.07–0.14 s, well inside the 2 s cap.

## License

MIT — see [LICENSE](LICENSE).

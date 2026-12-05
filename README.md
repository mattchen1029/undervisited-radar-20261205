[![Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/mattchen1029/undervisited-radar-20261205/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/mattchen1029/undervisited-radar-20261205/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar: Rank the Next Roblox Breakout

Entry for the [make.fun bounty](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4). From one snapshot of Roblox games it names the under-25,000-visit games most likely to pass 100,000 visits in the 30 days that follow — at most ten, most likely first, or an empty list when the week looks like a no-breakout week.

## Running it

`main.py` is Python 3.13, standard library only. It reads the snapshot from `/input/<id>.in` and writes `{"ranked": [...]}` to `/output/<id>.out`. For a local run you can pass both paths: `python3 main.py case.in case.out`.

## How the ranking is made

Every eligible game gets a breakout probability from a random forest of 150 trees (`weights.json`, fitted offline on the kit's twelve practice snapshots). For each game the forest looks at:

- the shape of its last fourteen days — log growth over the whole window, over the last week and over the last three days, whether growth is speeding up or fading, how steadily it climbs, and how the newest days compare with the week before;
- staying power — what share of visits became favourites, and how long the average session lasts;
- age and launch shape — fresh launches, one-day spikes, how long ago the peak day was, and days with no visits at all;
- runway — how much of the gap to 100,000 visits the current daily pace would cover in thirty days.

The week itself gets a say as well. When the typical game's last week of visits sits well below its first week and the median trend is falling, the snapshot is treated as a no-breakout week and the answer is empty — in such a week every named game only costs points.

A quiet week gets a different treatment again. When the platform is drifting down but not dead (median week-over-week ratio below 1.00, above the no-breakout line), only two to four games break out, and the forest's blind spot shows: it ranks one- or two-day-old launches at the top, because their zero-filled days inflate the weekly slope, while the real breakouts are steady growers with three or more days of history. On the practice snapshots none of the 36 such short-history games in a quiet week broke out, so in a quiet week a game with at most two days of visits has its probability cut to 30%, the probability is weighted by the game's absolute recent level (the log of its last-three-days pace — in a slow week a game already running hot is further toward 100,000 than a slower game growing at the same rate), and the list is capped at four picks, since a long tail of wrong picks only dilutes the score. Neither adjustment applies in normal or viral weeks, where short-history launches do break out.

Games whose probability clears 0.2 are listed strongest first, at least the best two and at most ten (four in a quiet week). Ties break on the game id, so the output is byte-for-byte deterministic.

## Local results

Checked with the kit's own checker on all 13 public examples (bar 0.4 on the practice snapshots, 1.0 on the brief's example):

| example | score | bar | result |
| --- | --- | --- | --- |
| ex1 | 1.0000 | 1.0 | pass |
| p01 | 0.4144 | 0.4 | pass |
| p02 | 0.6367 | 0.4 | pass |
| p03 | 0.6367 | 0.4 | pass |
| p04 | 0.5175 | 0.4 | pass |
| p05 | 0.4690 | 0.4 | pass |
| p06 | 0.6332 | 0.4 | pass |
| p07 | 0.7124 | 0.4 | pass |
| p08 | 0.8007 | 0.4 | pass |
| p09 | 0.8512 | 0.4 | pass |
| p10 | 1.0000 | 0.4 | pass |
| p11 | 1.0000 | 0.4 | pass |
| p12 | 1.0000 | 0.4 | pass |

13 of 13 pass. The earlier build scored 10 of 13, failing the three quiet weeks (0.1635 / 0.3149 / 0.3590); the quiet-week fix — short-history penalty, recent-level weighting, four-pick cap — lifts them to 0.4144 / 0.6367 / 0.6367 with no other example regressing. Each case runs in about 0.3 s, far inside the 2 s cap, and two runs on the same case produce identical bytes.

## License

MIT — see [LICENSE](LICENSE).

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

Games whose probability clears 0.2 are listed strongest first, at least the best two and at most ten. Ties break on the game id, so the output is byte-for-byte deterministic.

## Local results

Checked with the kit's own checker on all 13 public examples (bar 0.4 on the practice snapshots, 1.0 on the brief's example):

| example | score | bar | result |
| --- | --- | --- | --- |
| ex1 | 1.0000 | 1.0 | pass |
| p01 | 0.1635 | 0.4 | fail |
| p02 | 0.3149 | 0.4 | fail |
| p03 | 0.3590 | 0.4 | fail |
| p04 | 0.5175 | 0.4 | pass |
| p05 | 0.4690 | 0.4 | pass |
| p06 | 0.6332 | 0.4 | pass |
| p07 | 0.7124 | 0.4 | pass |
| p08 | 0.8007 | 0.4 | pass |
| p09 | 0.8512 | 0.4 | pass |
| p10 | 1.0000 | 0.4 | pass |
| p11 | 1.0000 | 0.4 | pass |
| p12 | 1.0000 | 0.4 | pass |

10 of 13 pass. The three misses are the quiet weeks (two or three breakouts each): the forest ranks the true breakouts mid-list there, behind fast-growing lookalikes, so the discounted score falls under the bar. Each case runs in about 0.1 s, far inside the 2 s cap.

## License

MIT — see [LICENSE](LICENSE).

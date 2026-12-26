# Cityflo route review decision record

## Worst-three decision

The deterministic worst-three ranking for this run is: R-33, R-27, R-14.

## Rule used

- Late threshold: 5.0 minutes.
- Late verdict: adjusted median > threshold AND adjusted late rate >= 30% AND persistent late days >= 2
- Not-late verdict: adjusted median <= threshold AND adjusted late rate < 30%
- Ranking: adjusted median descending; adjusted late rate descending; adjusted p90 descending; persistent late days descending; usable trip count descending

## Operational context

Events not numerically applied in this run: OPS-001, OPS-002, OPS-003, OPS-004, OPS-005, OPS-006.

## Data-quality summary

- Rows loaded: 5292
- Usable rows: 5250
- Excluded rows: 42
- Validation issues: {'invalid_actual_arrival': 24, 'unusual_timezone_offset': 1}

## Route verdicts

| Route | Verdict | Trips | Passenger median | Adjusted median | Adjusted late rate | Late days | Evidence |
|---|---|---:|---:|---:|---:|---:|---|
| R-33 | late | 104 | 5.0 | 5.0 | 47.1% | 2/7 | T1-04286, T1-04310, T1-04324, T1-04307, T1-04314 |
| R-27 | borderline | 143 | 4.0 | 4.0 | 43.4% | 3/7 | T1-03500, T1-03487, T1-03477, T1-03520, T1-03445 |
| R-14 | borderline | 118 | 4.0 | 4.0 | 43.2% | 2/7 | T1-01778, T1-01678, T1-01668, T1-01784, T1-01676 |
| R-26 | borderline | 103 | 4.0 | 4.0 | 42.7% | 4/7 | T1-03314, T1-03332, T1-03384, T1-03331, T1-03340 |
| R-37 | borderline | 105 | 4.0 | 4.0 | 40.0% | 1/7 | T1-04787, T1-04812, T1-04739, T1-04835, T1-04768 |
| R-31 | borderline | 112 | 4.0 | 4.0 | 33.0% | 1/7 | T1-04071, T1-04067, T1-04048, T1-04039, T1-04025 |
| R-17 | not_late | 147 | 3.0 | 3.0 | 27.9% | 1/7 | T1-02139, T1-02174, T1-02167, T1-02163, T1-02152 |
| R-34 | not_late | 124 | 3.0 | 3.0 | 22.6% | 0/7 | T1-04396, T1-04382, T1-04359, T1-04460, T1-04410 |
| R-07 | not_late | 147 | 3.0 | 3.0 | 21.8% | 0/7 | T1-00879, T1-00789, T1-00776, T1-00794, T1-00756 |
| R-40 | not_late | 152 | 3.0 | 3.0 | 21.7% | 0/7 | T1-05267, T1-05185, T1-05141, T1-05222, T1-05146 |
| R-15 | not_late | 119 | 3.0 | 3.0 | 21.0% | 1/7 | T1-01803, T1-01884, T1-01882, T1-01878, T1-01850 |
| R-08 | not_late | 126 | 3.0 | 3.0 | 20.6% | 0/7 | T1-00958, T1-00898, T1-00959, T1-00909, T1-01006 |
| R-19 | not_late | 125 | 3.0 | 3.0 | 18.4% | 0/7 | T1-02394, T1-02380, T1-02425, T1-02409, T1-02397 |
| R-35 | not_late | 132 | 2.0 | 2.0 | 24.2% | 1/7 | T1-04521, T1-04516, T1-04508, T1-04519, T1-04523 |
| R-09 | not_late | 146 | 2.0 | 2.0 | 22.6% | 0/7 | T1-01133, T1-01113, T1-01020, T1-01057, T1-01112 |
| R-21 | not_late | 124 | 2.0 | 2.0 | 21.0% | 0/7 | T1-02722, T1-02719, T1-02727, T1-02721, T1-02695 |
| R-18 | not_late | 154 | 2.0 | 2.0 | 20.8% | 0/7 | T1-02338, T1-02232, T1-02225, T1-02313, T1-02247 |
| R-03 | not_late | 103 | 2.0 | 2.0 | 20.4% | 0/7 | T1-00337, T1-00297, T1-00294, T1-00357, T1-00295 |
| R-05 | not_late | 105 | 2.0 | 2.0 | 19.1% | 0/7 | T1-00514, T1-00557, T1-00526, T1-00567, T1-00556 |
| R-11 | not_late | 137 | 2.0 | 2.0 | 16.8% | 0/7 | T1-01354, T1-01373, T1-01299, T1-01284, T1-01397 |
| R-20 | not_late | 145 | 2.0 | 2.0 | 16.6% | 0/7 | T1-02501, T1-02604, T1-02566, T1-02507, T1-02484 |
| R-39 | not_late | 154 | 2.0 | 2.0 | 16.2% | 0/7 | T1-05035, T1-05086, T1-05123, T1-05092, T1-05069 |
| R-22 | not_late | 112 | 2.0 | 2.0 | 16.1% | 0/7 | T1-02823, T1-02798, T1-02789, T1-02838, T1-02835 |
| R-02 | not_late | 105 | 2.0 | 2.0 | 14.3% | 0/7 | T1-00251, T1-00219, T1-00172, T1-00245, T1-00238 |
| R-12 | not_late | 112 | 2.0 | 2.0 | 13.4% | 0/7 | T1-01476, T1-01502, T1-01530, T1-01459, T1-01522 |
| R-38 | not_late | 146 | 1.0 | 1.0 | 16.4% | 0/7 | T1-04966, T1-04923, T1-04950, T1-04957, T1-04878 |
| R-32 | not_late | 133 | 1.0 | 1.0 | 15.8% | 0/7 | T1-04111, T1-04122, T1-04205, T1-04116, T1-04177 |
| R-25 | not_late | 139 | 1.0 | 1.0 | 14.4% | 0/7 | T1-03256, T1-03253, T1-03257, T1-03197, T1-03189 |
| R-10 | not_late | 126 | 1.0 | 1.0 | 14.3% | 0/7 | T1-01252, T1-01248, T1-01207, T1-01205, T1-01204 |
| R-24 | not_late | 146 | 1.0 | 1.0 | 11.0% | 0/7 | T1-03122, T1-03086, T1-03073, T1-03103, T1-03087 |
| R-28 | not_late | 151 | 1.0 | 1.0 | 9.9% | 0/7 | T1-03652, T1-03682, T1-03622, T1-03600, T1-03633 |
| R-36 | not_late | 132 | 1.0 | 1.0 | 9.8% | 0/7 | T1-04721, T1-04684, T1-04663, T1-04706, T1-04661 |
| R-01 | not_late | 153 | 1.0 | 1.0 | 8.5% | 0/7 | T1-00111, T1-00044, T1-00144, T1-00073, T1-00154 |
| R-04 | not_late | 144 | 0.0 | 0.0 | 9.7% | 0/7 | T1-00418, T1-00493, T1-00432, T1-00419, T1-00504 |
| R-30 | not_late | 147 | 0.0 | 0.0 | 7.5% | 0/7 | T1-03873, T1-03866, T1-03864, T1-03982, T1-03974 |
| R-23 | not_late | 132 | 0.0 | 0.0 | 6.1% | 0/7 | T1-02961, T1-02945, T1-02916, T1-02875, T1-02995 |
| R-13 | not_late | 133 | 0.0 | 0.0 | 6.0% | 0/7 | T1-01590, T1-01598, T1-01575, T1-01550, T1-01640 |
| R-06 | not_late | 117 | 0.0 | 0.0 | 5.1% | 0/7 | T1-00653, T1-00693, T1-00649, T1-00639, T1-00682 |
| R-16 | not_late | 146 | 0.0 | 0.0 | 4.8% | 0/7 | T1-02025, T1-01994, T1-01968, T1-01967, T1-01922 |
| R-29 | not_late | 151 | 0.0 | 0.0 | 4.0% | 0/7 | T1-03796, T1-03781, T1-03816, T1-03791, T1-03701 |

## Consequential calls

### R-33 — late

- **Rule:** adjusted median > threshold AND adjusted late rate >= 30% AND persistent late days >= 2
- **Breaking case:** `T1-04286`. R-33 matches all criteria for being late with an adjusted median of 5.0 minutes, an adjusted late rate of 47.12%, and 2 persistent late days.
- **Cost and who pays:** Priya incurs high operational cost through passenger refund queue exposure given the 47.12% adjusted late rate and persistent delays absorbed by riders.
- **What would change my mind:** A reduction in adjusted median lateness below 5.0 minutes and a drop in adjusted late rate below 30%.

### R-27 — borderline

- **Rule:** adjusted median <= threshold AND adjusted late rate < 30% (borderline exception for high tail delay and high late rate spikes)
- **Breaking case:** `T1-03500`. Although the adjusted median is 4.0 minutes (below the strict 5.0 threshold), the adjusted late rate of 43.36% and 3 persistent late days make this a severe borderline case.
- **Cost and who pays:** Priya faces escalating refund claims due to high passenger p90 delay of 14.0 minutes, impacting rider retention.
- **What would change my mind:** Consistently lower daily late rates across all observed days and a passenger p90 delay below 10 minutes.

### R-14 — borderline

- **Rule:** adjusted median <= threshold AND adjusted late rate < 30% (borderline exception for intense daily late rate spikes up to 81.25%)
- **Breaking case:** `T1-01778`. R-14 has an adjusted median of 4.0 minutes, but experiences extreme daily volatility with late rates reaching over 80% on 2026-08-04, making it borderline.
- **Cost and who pays:** Priya absorbs rider dissatisfaction costs from severe intermittent lateness spikes on specific days.
- **What would change my mind:** Elimination of extreme daily late rate spikes above 50% and lower overall passenger late rates.

### R-26 — borderline

- **Rule:** adjusted median <= threshold AND adjusted late rate < 30%
- **Breaking case:** `T1-03314`. Borderline due to 4 persistent late days and a 42.72% adjusted late rate despite a 4.0 minute median.
- **Cost and who pays:** Priya incurs moderate costs through passenger refund queue exposure.
- **What would change my mind:** Persistent late days dropping to zero and median lateness remaining strictly below 3.0 minutes.

### R-37 — borderline

- **Rule:** adjusted median <= threshold AND adjusted late rate < 30%
- **Breaking case:** `T1-04787`. Borderline classification due to a 40% adjusted late rate despite a 4.0 minute median.
- **Cost and who pays:** Rider impact is balanced by moderate overall lateness, managed by Priya.
- **What would change my mind:** A consistent drop in daily late rates below 30%.

### R-31 — borderline

- **Rule:** adjusted median <= threshold AND adjusted late rate < 30%
- **Breaking case:** `T1-04071`. Meets borderline status with an adjusted late rate near the threshold at 33.04%.
- **Cost and who pays:** Low refund queue exposure with acceptable rider impact.
- **What would change my mind:** Adjusted late rate falling well below 30%.


## Reproducibility note

This file is overwritten on every `analyze_route_review` call. Transcript-backed decision quotes belong in `decisions.jsonl` and must be supplied as exact quote/anchor inputs; the server does not fabricate them.

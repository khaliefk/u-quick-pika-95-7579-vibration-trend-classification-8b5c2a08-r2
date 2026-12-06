# Vibration Trend Classification

[![make.fun · u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08](https://make.fun/badge/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08.svg)](https://make.fun/bounty/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08?utm_source=github&utm_medium=readme&utm_campaign=u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08)
[![rank](https://make.fun/badge/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08/khaliefk/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08-r2/rank.svg)](https://make.fun/bounty/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08)
[![reward](https://make.fun/badge/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08/khaliefk/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08-r2/reward.svg)](https://make.fun/bounty/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08?utm_source=github&utm_medium=readme&utm_campaign=u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08)

Entry for the [make.fun bounty](https://make.fun/bounty/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08): classify the trend in a vibration amplitude series.

`main.py` reads one JSON line (`timestamps`, `values`) from a `.in` file in `MAKEFUN_INPUT_DIR` (default `/input`) and writes one JSON line (`label`, `onset_time`) to the matching `.out` file in `MAKEFUN_OUTPUT_DIR` (default `/output`). Python 3.13 standard library only.

## How it works

The inactive floor comes from the largest ratio gap below the median; floor readings stay out of the level series, and strong-floor blocks of 3 or more stay out of the active count (rules A/B). A window-11 median smooths the level. A big elevation that fell back by over 40% is `spike_recovery`; a sustained end-level gain past the noise threshold is `sustained_rise` or `step_stable`, split by how much of the post-onset span the climb takes. Onset for a rise/step walks back from the end level; for a spike it is the first sustained departure, refined to the bracketing raw readings. A change needs 6+ readings before onset spanning 10+ days and 7+ at/after spanning 14+ days, else `insufficient_data`; a departure only at the very end is rule C.

## Results

All 8 public dev examples pass the official scorer (score 100, 8/8). Two runs write byte-identical output, and each case runs well under the 1.2 s cap.

## Run it

```sh
MAKEFUN_INPUT_DIR=/path/to/in MAKEFUN_OUTPUT_DIR=/path/to/out python3 main.py
```

## License

MIT

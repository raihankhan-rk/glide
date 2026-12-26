# Benchmarks

Measured on the macOS test VM (Apple Silicon, macOS 15) with **Gemini 3.5 Flash** in **Ask before → Risky steps**.
Each task ran 3 times from a clean state unless noted. Times are medians, with the range in brackets.
Times are wall-clock from submitting the request to the result being on screen.

Rerun these before every release and add a column for the new version. Keep earlier columns so regressions stay visible.

## Results

| Task | v0.9.0 | v0.10.0 | Verdict |
| --- | --- | --- | --- |
| Open Calculator (typed) | 0.12 s | 0.11 s [0.11–0.12] | Pass |
| Calculator: 1234 × 5678 | 5.2 s, 3/3 correct | 4.1 s [3.4–5.9], 3/3 correct | Pass |
| Answer a question from a Wikipedia page in Safari | 4.3 s, 3/3 correct | 4.7 s [3.9–6.2], 3/3 correct | Pass |
| New tab and search | 4.4 s, 0 approvals | 3.9 s [3.5–4.2], 0 approvals | Pass |
| Approval card appears for a Send button | 0.8 s cold, then 0.1 s | 0.4 s cold, then 0.09 s | Pass |
| Deny / Allow on that card | 0 clicks / 1 click | 0 clicks / 1 click, 0.21 s after Allow | Pass |
| 45 checkboxes on one page | Not measured | 5.9 s [5.8–7.7], 45/45 | Pass |
| 45-step page, one step per look | 0/3 past 30 steps | 3/3 finished, 87 s [86–90], 0 wrong clicks | Pass |
| Page that can't progress asks “Want me to keep going?” | 0/3, error | 3/3, after 12.5 s [6.9–19.9]; “keep going” resumes | Pass |
| Stop by moving the mouse during the 45-step page | 0.12 s | 0.10 s [0.08–0.10], 0 clicks after | Pass |
| Stop with Esc during the 45-step page | Not measured | 0 clicks after Esc, 0 wrong clicks | Pass |
| Runaway repeated clicks | 1/3 runs | 0/6 runs | Pass |
| Spoken “open Calculator and multiply 6 by 7” | 6.3 s, 1/3 correct | 6.3 s [6.2–6.5], 3/3 correct on screen and in the reply | Pass |
| Shotcut: new project, import 3 clips, trim one, place all on the timeline | 0/3, empty timeline | 0/7 complete. 3 runs reached the timeline with gaps, and clip 3 never did | Fail |

For v0.10.0, the Stop, runaway, spoken Calculator and Shotcut rows were run on the final build. The other rows come from 3 trials on an earlier build. Rows 1–6 were rerun once on the final build, with matching results.

## Shotcut notes (v0.10.0)

- Opening Shotcut by name needs no approval, and Milo no longer asks you to pick the clips yourself.
- It still reports “Done” early in all 7 runs, once after a single look with no actions.
- It imported some clips twice, left gaps between clips and trimmed clip 2 in only one run.

## How to run

The harness is in [bench/macos](../bench/macos). Its [README](../bench/macos/README.md) lists the setup and the exact command for each row.
It reads `GEMINI_API_KEY` from the environment and writes logs to `out/` and screenshots to `shots/`, which git ignores.
Click positions default to a 1600×1200-point display, so set `PILL_X`, `PILL_Y`, `AX`, `DX` and `AY` for other screens.

[bench/clicks.py](../bench/clicks.py) separately measures clicks per minute for the reflex, a stand-in model and the saved model.

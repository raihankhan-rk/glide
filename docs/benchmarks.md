# Benchmarks

Measured on the macOS test VM (Apple Silicon, macOS 15) with **Gemini 3.5 Flash** in **Ask before → Risky steps**.
Each task ran 3 times from a clean state. Times are medians, with the range in brackets when it matters.
Times are wall-clock from submitting the request to the result being on screen.

Rerun these before every release and add a column for the new version. Keep earlier columns so regressions stay visible.

## Results

| Task | v0.9.0 | v0.10.0 | Verdict |
| --- | --- | --- | --- |
| Open Calculator (typed) | 0.12 s | 0.12 s | Pass |
| Calculator: 1234 × 5678 | 5.2 s, 3/3 correct | 4.4 s [4.2–5.8], 3/3 correct | Pass |
| Answer a question from a Wikipedia page in Safari | 4.3 s, 3/3 correct | 3.6–4.2 s, 3/3 correct | Pass |
| New tab and search | 4.4 s, 0 approvals | 3.9 s [3.7–4.6], 0 approvals | Pass |
| Approval card appears for a Send button | 0.8 s cold, then 0.1 s | 0.4 s cold, then 0.09 s | Pass |
| Deny / Allow on that card | 0 clicks / 1 click | 0 clicks / 1 click, 0.21 s after Allow | Pass |
| Stop by moving the mouse | 0.12 s | 0.11 s | Pass |
| 45-step page, one step per look | 0/3 past 30 steps | 3/3 finished, about 90 s, 0 wrong clicks | Pass |
| Page that can't progress asks “Want me to keep going?” | 0/3, error | 3/3, after 2–4 tries; “keep going” resumes | Pass |
| Runaway repeated clicks | 1/3 runs | 0/7 runs | Pass |
| Spoken “open Calculator and multiply 6 by 7” | 6.3 s, 1/3 correct | 6.3 s, speech heard 3/3 correctly | Pass |
| Shotcut: new project, import 3 clips, trim one, place all on the timeline | 0/3, empty timeline | 0/6 complete. Best run placed all 3 clips in order with clip 2 trimmed, but left gaps | Partial |

## Shotcut notes (v0.10.0)

- Opening Shotcut by name needs no approval, and no run stopped because the screen changed.
- Milo still reported “Done” early in 4 of 8 replies, with an empty or wrong timeline.
- It sometimes couldn't plan a step on the macOS Open File dialog or the New Project form. It asks to keep going there, and “keep going” resumed every time.
- Clips landed about 5 s apart, and trimming left a gap instead of closing it.
- Cmd+Shift+O (Open Other) asked for approval.

## How to run

The harness is in [bench/macos](../bench/macos). Its [README](../bench/macos/README.md) lists the setup and the exact command for each row.
It reads `GEMINI_API_KEY` from the environment and writes logs to `out/` and screenshots to `shots/`, which git ignores.
Click positions default to a 1600×1200-point display, so set `PILL_X`, `PILL_Y`, `AX`, `DX` and `AY` for other screens.

[bench/clicks.py](../bench/clicks.py) separately measures clicks per minute for the reflex, a stand-in model and the saved model.

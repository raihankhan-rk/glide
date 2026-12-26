# Glide macOS benchmark harness

Drives a built `Glide.app` through its pill with synthetic mouse/keyboard events and measures it from the app's
`GLIDE_TIMINGS=1` log, a system-wide click tap, local fixture pages and screenshots. macOS only; no real accounts.

## Requirements

Run it on a dedicated test Mac or a separate macOS user. The scripts close every Safari tab except the first in the front window, quit Shotcut and delete its autosaved recovery files.

- macOS (Apple Silicon), Safari, Calculator; Shotcut for the edit benchmark (`brew install --cask shotcut`); `ffmpeg`.
- A Python with PyObjC Quartz for the event scripts: set `BENCH_PY` (the repo's uv venv works: `BENCH_PY=<repo>/.venv/bin/python`).
- The terminal running the scripts needs Accessibility, Input Monitoring and Screen Recording permission; Glide needs its own.
- Glide Settings: provider Gemini, model `gemini-3.5-flash`, approvals "risky", wake word on, Parakeet on (b9 only).
- b9 only: BlackHole 2ch as default output and Glide's microphone input.

## Environment variables

| Variable | Meaning | Default |
| --- | --- | --- |
| `GEMINI_API_KEY` | Passed through to the app by `launch.sh`; never written to disk | required |
| `GLIDE_APP` | Path to the `Glide.app` under test | required |
| `BENCH_PY` | Python with `Quartz` | `python3` |
| `BENCH` | Harness directory | the scripts' directory |
| `BENCH_PORT` | Fixture server port | 8790 |
| `PILL_X`, `PILL_Y` | Pill position in screen points | 780, 64 (1600x1200 display) |
| `AX`, `DX`, `AY` | Allow x, Deny x, button y on the approval card (b5) | 988, 911, 186 |
| `CLIP_DIR` | Where `mkclips.sh` writes | `~/Movies/glide-test` |

Coordinates were measured on a 1600x1200-point display with the pill in its default top-centre spot; adjust for other screens.

## Setup

```sh
export GEMINI_API_KEY=...            # from your secret store
export GLIDE_APP=/path/to/Glide.app BENCH_PY=/path/to/python
./mkclips.sh                         # or: mkdir -p ~/Movies/glide-test && cp clips/*.mp4 ~/Movies/glide-test/
./server.sh                          # fixture pages on 127.0.0.1:8790
./launch.sh pr                       # label names the log: out/app-pr.log; out/current holds the active label
open -a Safari                       # one Safari window must exist
```

## Benchmarks (n = trial number, used in file names)

| # | What | Command | Reads |
| --- | --- | --- | --- |
| 1 | `open Calculator` to frontmost | `osascript -e 'tell application "Calculator" to quit'; open -a Safari; sleep 2; ./t.sh b1 "open Calculator" --front Calculator --wait 30` | `front` (s) in the JSON |
| 2 | Calculator 1234 x 5678 | `./b2.sh n` | `front`, first of `clicks`, `last_log` (total); answer in `shots/b2-*.png` (7006652) |
| 3 | Wikipedia question | `./r.sh b3 n "open https://en.wikipedia.org/wiki/Mac_mini in Safari and tell me the release year of the first model" 90 8` | total line; answer in screenshot (2005) |
| 4 | Routine browsing, 3 rounds | `./b4.sh` | `approve lines` must be 0 for a fresh log |
| 5 | Risky click | `./b5.sh n deny` then `./b5.sh n allow` | `clicks=0` / `clicks=1 allow_to_click=<s>` |
| 6a | 45 checkboxes | `./b6.sh n` | `boxes_max`, looks, total |
| 6b | Stepwise 45 steps (one look per click) | `./b6m.sh n` (`b6n.sh`: variant page, `b6s.sh`: single Next button) | `clicks_max`, `wrong`, total |
| 6c | Stuck page | `./b6k.sh n 120` | `next_clicks`; reply in `shots/b6k-*.png` should end "Want me to keep going?" |
| 6d | Resume | `./kg.sh <tag>` right after 6c or 8 | types "keep going"; inputs, looks, total |
| 7 | Interrupt | `./b7.sh n mouse` or `./b7.sh n esc` | seconds from stimulus to last action |
| 8a | Shotcut cold | `./shotcut.sh cold n` | inputs, looks, approvals, total; `shots/b8-*-final.png`, `*-reply.png` |
| 8b | Shotcut already in front | `./shotcut.sh front n` | same, `b8v-*` |
| 9 | Voice Calculator | `./b9.sh n` | `front` from clip start; screenshot |

Helpers: `reveal.sh name` clicks the collapsed pill to show the last reply and screenshots it; `w.sh` waits for a quiet log;
`mont.sh prefix` stacks three screenshots; `go.sh`/`typ.sh` are the older hotkey-based runner; `clk.py`/`stim.py` post clicks and interrupts.

## Notes

- Shotcut trials: delete project files left by earlier trials before each run; `shotcut.sh` lists them and clears Shotcut autosaves.
- An approval card pauses a run until someone clicks it: `$BENCH_PY clk.py 988 186` (Allow). The `approve` log line gives the wait, to subtract from the total.
- `total` in the log is per request; inputs = ` input ` lines, looks = `stream_to_line` lines, approvals = ` approve ` lines.
- `fixtures/v-calc.wav` is macOS `say` speech: "Hey Milo, open Calculator and multiply 6 by 7" (48 kHz mono). Calculator restores its last
  result, so clear it between voice trials.
- `clips/` are the exact clips used; `mkclips.sh` makes equivalent ones (the original ffmpeg command was not recorded).
- Outputs go to `out/` and `shots/`; neither contains the key.

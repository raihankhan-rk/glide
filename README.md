# Glide

Glide is a desktop assistant you steer by voice or text. It sees your screen, clicks, types and
scrolls for you, points things out when you would rather do it yourself, and stops the moment you
touch the mouse. It is an independent open-source project inspired by OpenAI's Skydive, and is
not affiliated with OpenAI.

It lives under the notch. Press **Control + Option + Space** or tap **right Option** to
talk. Click the glider to type or its waveform to talk. With [live voice](#live-voice) on, it hears you and
watches the screen continuously, talks back, and can be interrupted mid-sentence.

> Developer preview. Built and tested on Linux and run on a macOS virtual machine; the Windows path
> is written but has not been run yet. See [Status](#status).

## Run it

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then:

```bash
uv run --locked --no-dev python launch.py
```

or double-click `Start Glide.command` (macOS) or `Start Glide.cmd` (Windows). On macOS, allow
Screen Recording and Accessibility when asked, then reopen Glide.

The first launch opens Glide Home so you can pick a model. Home shows what is working and what
is not (screen and input permissions, shortcuts, the model, the microphone, live voice, calls),
each line tried for real when the window opens, with a button to fix it. Pause, Resume and Quit
are there too. Closing the window leaves Glide running.

### First five minutes on a Mac

1. Extract the source ZIP. In Terminal, type `cd ` including the space, drag the extracted
   folder into the window and press Return. If you use Homebrew, `brew install uv` installs
   the launcher. For the [SwiftUI Home](#swiftui-home-on-macos), follow the two commands
   in that section. For the Qt version, run the launch command above. Leave Terminal open.
   The first launch downloads
   Python 3.12 if needed and installs the locked packages in the project folder.
2. In **Home**, choose **Allow…**. In **System Settings → Privacy & Security** enable the
   app named by macOS for **Accessibility** and **Screen & System Audio Recording** (called
   **Screen Recording** on some versions). This may be Terminal or Python for a source launch,
   or Glide for the built app. Allow Input Monitoring if requested for shortcuts.
   Choose **Quit Glide**, reopen the launcher if prompted, start Glide again and select
   **Check again**. You can reopen Home from the sliders in the pill or the menu bar.
3. Close Home, bring a long page to the front in Safari and leave the pointer over a word.
   Press **Control + Option + Shift + Space**, type `circle here`, then press Return. A ring should
   appear around the pointer. Try `scroll down` and `new tab`. All three work without a key.
   Click the small working glider to cancel the task or press **Esc twice** to stop everything.
4. For questions about your screen, choose **Model → Gemini**, save a
   [Google AI Studio key](https://aistudio.google.com/apikey) and choose a vision model
   available to your account. **Test speed** sends a blank test image and times the
   first command. Hosted requests may incur charges. With a public webpage on your main
   display, ask “Summarize this page in one sentence.” **Control → Guide me** lets you
   preview actions. The default **Risky steps** setting asks before actions Glide recognizes
   as risky.
5. Under **Voice**, download the English voice pack or choose **Upgrade** if you have the
   original pack. Press **Control + Option + Space**, grant Microphone permission, and
   say “Open Safari” when the strip shows **Listening**. Press the same shortcut again or
   click the square to stop. If **Check mic** appears, check the input source and mute
   under **System Settings → Sound → Input** and the Microphone privacy permission.
   With **Hey Milo** enabled, stopping returns to local wake detection.
   Say “Milo” followed by a command. “Hey Milo” and “Hey Glide” also work.
   If **Upgrade** is visible, install it for better wake detection with Whisper Tiny.
   For conversation, enable **Voice → Use Gemini Live when I talk**.

If the hotkey does nothing, click the waveform, check **Home → Shortcuts** and relaunch the
same copy of Glide after granting permissions. When switching between a Terminal launch
and the built app, quit the first copy and check permissions again for the new launcher.
If Home can reach a provider but **Test speed** fails, check the model name, API access
and available credits. Claude uses the key saved in Glide first and falls back to
`ANTHROPIC_API_KEY`. Other providers use environment variables first.

To update a checkout, quit Glide, run `git pull --ff-only` in the project folder and
relaunch. For a ZIP installation, extract the newer ZIP to its own folder and launch from
there. Rebuild the Finder app if you use it. On macOS, local settings, the voice pack
and saved Echo routines live in `~/Library/Application Support/Glide`. To remove a saved
key use **Remove** in its provider settings. Removing the Gemini key affects Live too.

## Models

Nothing has to run on your computer. Pick one in **Settings > Model**:

| Provider | How you connect | Notes |
| --- | --- | --- |
| OpenRouter | One-click sign-in, or an API key | Default. Reaches OpenAI, Anthropic, Google and open models with one account. |
| Claude | API key from the Claude Console | Anthropic does not allow other apps to use a Claude subscription sign-in, so Glide does not offer one. |
| Gemini | API key from Google AI Studio | Shares a key with Gemini Live. |
| OpenAI-compatible | Endpoint URL and optional key | OpenAI, Groq, LM Studio, vLLM and similar. |
| Ollama | Nothing | Optional and fully local. Run `ollama pull qwen3-vl:2b-instruct` first; larger tags are slower but more accurate. |

For the default model, [NanoSkydive](https://github.com/TianyuCodings/NanoSkydive) reports that
limiting **Hosts** to `openai/fast` (OpenAI's priority tier) is far quicker. That is untested here.

Cursor is not offered: it has no sign-in for third-party apps and its SDK runs coding agents, not
vision requests.

Keys are stored in the system keychain (macOS Keychain, Windows Credential Manager) and never in
Glide's files. You can also set `OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, or
`GLIDE_ENDPOINT_API_KEY` for a custom endpoint.
Model requests send screenshots to the provider you chose. For local operation, choose Ollama,
leave Gemini Live and Call Glide off, and use the offline voice pack. Gemini Live sends audio
and screenshots to Google even when you use Ollama for actions.

## Why it is fast

Older agents take a screenshot, wait for a whole reply, do one thing, and repeat. Glide does
three things differently:

1. **Commands stream.** The model writes one short command per line (`click 412 288 Compose`)
   and each runs the instant its line ends, while the rest of the reply is still arriving.
2. **Many actions per look.** Everything visible in one screenshot is done from that screenshot.
   A new look happens only when the screen has to be read again.
3. **Reflexes need no model.** Exact commands ("new tab", "scroll down", "click here"), coloured
   targets, and `chase` (keep clicking a moving target) run locally in milliseconds.

Glide opens a connection while you type. Direct Claude voice requests also warm the
connection when you start the mic. Under **Model → Claude**, Haiku 5.5 streams
commands at low effort for routine steps. On complex requests and retries, Glide
requests medium effort from direct Haiku 5.5 and low reasoning effort from Gemini
and OpenRouter. OpenRouter Haiku uses latency-based routing within your **Hosts** limit.

For example, try “Open the Stripe dashboard and create a coupon code named Milo.”
Glide can navigate through Product catalog and Coupons, then ask about missing terms
such as discount and duration. Tell it whether you want a customer-facing promotion
code. Review the account, mode and terms before approving creation.

To see where a request spends time, run `GLIDE_TIMINGS=1 uv run python launch.py` on
macOS or Linux. Glide writes stage names and milliseconds to stderr. `stream_to_line`
includes the image encode and the wait for the first complete command. `approve`
includes the time you spend reviewing a step. Timings omit prompts and screen content.

### Measurements

Run on a Linux VM with 8 CPU cores and no GPU, 1440×900 virtual display. The test window counts
its own hits and misses. Reproduce with `uv run python bench/clicks.py <mode>`.

| Test | Result | What it measures |
| --- | --- | --- |
| `reflex`: one square lights up at a time, 15 s | **2,011 clicks/min**, 0 misses, 30 ms per click | The local chase reflex. No model in the loop. |
| `burst`: 10 targets per look, 12 looks | **474 clicks/min**, 0 misses | Glide's streaming loop against a stand-in model server with 0.6 s to first token and 150 tokens/s. Not a real provider. |
| `reflex` on a macOS arm64 VM, 1600×1200 | **1,657 clicks/min**, 0 misses, 36 ms per click | Same test on macOS. |
| `burst` on the same macOS VM | **429 clicks/min**, 0 misses | Same test on macOS. |
| `model` with Ollama `qwen3-vl:2b-instruct` on CPU | 1 of 3 targets, 22 s | A real but very small local model. Commands parsed and ran; accuracy and speed were poor. |

For hosted Gemini measurements see [Status](#status).
Use **Settings > Model > Test speed** to see the time to the first command on your connection.
Published Skydive figures (hundreds of clicks per minute) come from tests where one target
appears at a time; those are comparable to `reflex`, not to `burst`.

## What it can do

- **Act**: click, double-click, right-click, drag, scroll, type, press shortcuts, open apps.
- **Guide** can point, circle, highlight, underline, draw arrows and boxes, and label controls.
- **Answer** questions about what is on screen.
- **Steer**: type or say something new at any time; the current run stops and the new one starts.
- **Echo**: teach a routine once and replay it by name. Echo finds each target again after
  windows move, and asks for fresh text each time instead of saving what you typed.

### Ask about the pointer

Hold your pointer over an item, press **Control + Option + Space**
and ask “What does this do?” or “What should I do here?” Keep pointing until Glide
starts looking. With the typing shortcut, press Return to submit while pointing.
Glide marks the pointer in a copy of the screenshot for the selected vision model.
It can draw several click-through marks and explain the next step in the same response.
“Point here” and “Circle this” also work offline.

Try “Where is the Apply button?” followed by “Can you mark?” or “Where is it?”
Glide looks for the target again on the current screen. On Mac it can find a unique
label with Apple Vision. The glider flies from the top strip to the target, draws
the mark and hovers. If the target is unclear, Glide can ask you to identify it.
On Mac, the interactive strip follows the pointer's display and stays there during a task.
Other displays get a compact status copy. Call Glide, Gemini Live and coding agents use
the main display. Under **Cursor** in Glide Home, preview Scout, Orbit or Wing, select
a color and choose Float, Pulse or Still. The cursor stays visible while Glide works
and steps aside for guidance, approvals and user input.

Try “Show me the Figma email” with your inbox visible. Glide looks for a unique sender
label locally on Mac. If you ask to open a document, the desktop model can operate Finder,
then switch to guidance to mark the opened item on a fresh view.

Glide treats common English help questions as guide requests. Turn on **Control → Guide me**
to prevent clicks and typing for every request. Marks last 12 seconds. On macOS,
Glide tries to follow small controls that expose their position through Accessibility
when you scroll. Unsupported marks clear on scroll. If you switch Spaces during
an approval, return to the original window to review the marked step.

### Offline voice

The English pack uses Zipformer for early stop commands, Silero for speech boundaries
and Whisper Tiny English for the final words. **Upgrade** adds about 106 MB to the
original pack. Glide verifies the downloads and runs the models on your computer.
The green dot and waveform show microphone activity. The strip displays the final
request during a spoken task and for ten seconds afterward. Hover over shortened
text to read the full request.

In **Voice**, use **Test microphone** to read your transcript without running commands.
On macOS 26 or later, the upgraded pack also lets you compare **Apple Speech** on
the same phrase. Pick an installed English variant or choose **Off**. The dialog
keeps only the latest clip in memory and discards it when you close the test.
This comparison uses the on-device SpeechTranscriber and requires a native build
with Xcode 26 or newer (`python build_app.py --home-only` for source runs).

For longer requests, try **Parakeet v3 → Download and use** (672 MB). Compare the
same phrase with both models under **Desktop speech**. This selection applies to
the desktop microphone. Phone calls use the English pack and Gemini Live uses its
own transcription. The optional download uses NVIDIA's [Parakeet TDT 0.6B v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3)
in the [sherpa-onnx int8 conversion](https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

On Mac, “Open YouTube in Safari” and “Open Safari and go to YouTube” send one
request directly to macOS without a screenshot or a model call. This also works
with Chrome, Firefox and Dia, and with GitHub, Google, Gmail and Wikipedia. “Open
YouTube” uses your default browser. A request with more work, such as “Open
Safari and find a cooking video on YouTube”, goes to the desktop model.
For a named browser profile, Glide asks the model to check the active profile
before navigating in that window.

“Open Dia browser, open Gmail in it and compose an email” opens Gmail's compose link
in Dia. Glide checks for the English draft fields with Apple Vision and points to Subject.
Give the recipient and message as a follow-up. For longer requests the planner uses the
current view and completed commands to recover from malformed replies.

For a named video section, Glide asks the model to look for a chapter or transcript
timestamp. For a known time, try “Skip to 2:30 in this video.” When the model can
see the duration and progress bar, Glide calculates the click position and asks
the model to verify playback on the next screen.

### Live voice

In Settings > Voice, paste a [Gemini API key](https://aistudio.google.com/apikey) and turn on
"Use Gemini Live when I talk". Tapping the right Option key (or saying "Hey Milo") then opens
one connection to Google's [Live API](https://ai.google.dev/gemini-api/docs/live-api) that stays
open while you talk:

- your microphone streams in 20 ms pieces and the screen is sent whenever it changes, so the
  model already has both when you stop speaking and nothing is uploaded at that point,
- it answers out loud, and talking over it cuts it off,
- when it wants something done it hands the request to the model you chose on the Model tab,
  which looks at one fresh screenshot and does the clicking. Live models hear and talk fast
  but aim badly once they have seen more than one screenshot (8 of 8 targets with one, 0 to 1
  of 8 with two, in our runs). Steps wait for your approval exactly as usual; the live model
  cannot approve for itself. With no model chosen, the live model sends the commands itself,
- typing in the pill during a session joins the same conversation.

The same Gemini key works on the Model tab ("Gemini"), so one key covers both.

While a session is open your microphone audio and screenshots go to Google. It ends when you
tap the key again, press Esc twice, or after 45 seconds of quiet. The wake phrase is still
recognised on your computer, so nothing is sent until you say it.

### Call Glide

Use your computer from your phone. In Settings > Call, turn calls on and scan the code with the
phone's camera. The phone opens a web page (nothing to install) where you can:

- ask by text or voice; speech is recognised on the computer by the same offline voice pack,
- watch the computer's screen while Glide works (tap it to zoom),
- approve or stop risky steps, and interrupt at any time.

| Mode | How it connects | Notes |
| --- | --- | --- |
| From anywhere | An encrypted [Cloudflare quick tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/); needs `cloudflared` installed (`brew install cloudflared`) | Voice and text. The address changes each time calls are turned on. |
| On this network | Plain http to the computer's local address | Text only, and not encrypted: use it on a network you trust, or over a VPN such as Tailscale. |

Calls are off until you turn them on and end when Glide quits. Each code pairs one phone and
then changes; a paired phone holds its own key and Glide stores only the key's hash. "Forget"
unpairs every phone. The computer has to be awake and unlocked; on macOS Glide keeps it awake
while calls are on.

### Drive Glide from Claude Code, Codex or Cursor

`glide mcp` makes Glide a [Model Context Protocol](https://modelcontextprotocol.io) server, so a
coding agent you already pay for can see and use your desktop with no extra API key. Quit any
other running Glide first, then add this to the agent's MCP settings (`.mcp.json` for Claude
Code, `.cursor/mcp.json` for Cursor):

```json
{ "mcpServers": { "glide": { "command": "uv", "args": ["run", "--locked", "--no-dev", "--directory", "/path/to/glide", "python", "launch.py", "mcp"] } } }
```

With the built app, use `/Applications/Glide.app/Contents/MacOS/Glide` with `["mcp"]` instead.

| Tool | Does |
| --- | --- |
| `glide_see` | Screenshot of the main display |
| `glide_act` | Runs a batch of Glide commands (click, type, key, scroll, drag, open, marks) and returns a fresh screenshot |
| `glide_do` | Hands a whole task to the model chosen in Glide's Settings |
| `glide_stop` | Stops the run and releases the mouse and keyboard |

Agent commands go through the same checks as Glide's own model: risky clicks wait for Approve
on the pill, moving the mouse stops the run, and no tool can approve for you.

| Shortcut | Does |
| --- | --- |
| Control + Option + Space | Start or stop talking |
| Control + Option + Shift + Space | Open or minimise the text prompt |
| Tap right Option | Start or stop talking |
| Esc twice | Stop everything |
| Move the mouse or type | Take over |

## Safety

- The model can only emit a fixed set of commands. Anything else, including prose, ends that
  look and is never executed. There is no shell or code execution.
- Clicks labeled Send, Pay, Delete or Install and the Command+Enter and Control+Enter
  shortcuts wait for approval. **Every step** also reviews routine model clicks and typing.
- Screen text is treated as untrusted. The model is told to ignore instructions it reads there
  and to hand sign-in, payment and other sensitive steps to you.
- The first command of each look is checked against a fresh capture and refused if the target
  moved.
- `open` only launches apps on a short allowlist.
- Custom endpoints must be https, or http on this computer.

- Live voice dials Google only; a test address is refused unless it is on this computer.
- A paired phone can see the screen and ask Glide to act, exactly as someone at the keyboard
  can. In "From anywhere" mode the screen and audio pass through Cloudflare's network.

A model can still click the wrong thing. Watch it, especially before anything is sent.

## Status

| Area | State |
| --- | --- |
| Engine, providers, benchmark | Run on Linux and a macOS arm64 VM |
| Live voice | Run against Google's service on Linux with a recorded voice: the spoken reply started 0.6 to 0.8 s after speech ended; a request reached Glide's hands 0.34 s after it was typed, and the first click landed at 2.0 s with `gemini-3.5-flash` (40 clicks, 0 misses in 12 s). Also run on macOS against a local stand-in. Not run with a real microphone or speaker. |
| Gemini as the model | Run against Google's service: first command 2.1 to 2.5 s after the request, 8 of 8 targets. |
| Glide Home | Qt on Linux and macOS, SwiftUI on macOS. Screen Recording and Accessibility were already granted on the Mac VM. |
| Pill, replies, settings, drawing layer | Run on Linux and macOS under virtual displays |
| OpenRouter sign-in | Flow tested against a local stand-in, not against openrouter.ai |
| Claude and OpenRouter requests | Direct Haiku 5.5 tested with synthetic screenshots on macOS. OpenRouter request format tested offline. |
| macOS: pill across Spaces, hiding from capture, permissions, shortcuts, pointer, Keychain, `Glide.app` build | Run on a macOS arm64 VM against a local stand-in model |
| macOS full-screen Safari | Verified the strip, error and approval prompts, wing and guidance across Spaces with a local inbox fixture. Opened a PDF from Finder and marked the title in Preview. |
| Gmail drafts | Tested Dia routing and the editor at normal zoom with a replica in Safari. Live Dia and signed-in Gmail remain untested. |
| macOS hardware | Physical microphone, Retina and multiple physical displays remain untested. |
| Call Glide: pairing, live screen, text, voice, approvals | Run on Linux and on macOS with a phone-sized Chrome, on the local address and through a real Cloudflare tunnel; voice with Chrome's fake microphone. Not run on a real phone. |
| MCP server | Run on Linux with a scripted client: 8 clicks plus the follow-up screenshot in 225 ms. Not run with a real coding agent or on macOS. |
| Windows | Written, not run |
| Wake phrase | Parakeet v3 detected “Milo” in 12 of 12 synthetic Mac voices, “Hey Milo” in 11 and “Hey Glide” in 8. The original streaming-only pack detected “Milo” in 2. These counts measure the wake phrase alone. |
| Action cursor | The companion follows actions and ignores clicks. Desktop input still uses the system pointer. Guide marks leave your pointer free. |

## Develop

```bash
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run --group package python build_app.py   # builds the app on the current OS
```

### SwiftUI Home on macOS

On macOS 13 or newer, install Apple's Command Line Tools with `xcode-select --install`
if needed. To try the native Home page from source, run these commands in the repo root.

```bash
uv run --locked --no-dev python build_app.py --home-only
uv run --locked --no-dev python launch.py
```

Rebuild after editing `native/Home.swift`, then restart Glide. The SwiftUI view runs
inside the existing window. A plain source checkout uses the Qt Home page until you
build the library. To switch back, remove `build/GlideHome.dylib` and restart.
To build a Finder app, quit Glide and run `uv run --locked --group package python build_app.py`.
The build compiles the library and includes it in `dist/Glide.app`. Run `open dist`, then
drag Glide to Applications. macOS may ask for permissions again on first launch.
Other platforms use the Qt page.

### Keep Mac permissions across updates

For frequent changes, keep a single checkout and double-click `Start Glide.command`
after quitting Glide. Keep using the same terminal app and Python installation.
macOS may attribute these permissions to Terminal or Python, which gives that
host access beyond Glide. For permissions scoped to Glide, use a signed Finder app.

By default PyInstaller signs ad hoc. macOS can treat each rebuilt executable as a
different app even at the same path. For a stable identity, create an **Apple
Development** certificate in **Xcode → Settings → Accounts → Manage Certificates**
and use the same signing identity for each build. To list identities and build with
the certificate's 40-character fingerprint, run the following in the project folder.

```sh
security find-identity -v -p codesigning
GLIDE_SIGNING_IDENTITY="<fingerprint>" uv run --locked --group package python build_app.py
codesign --verify --deep --strict dist/Glide.app
```

Quit Glide, replace the copy in Applications, and launch it there. Approve the
signed copy once, then quit and reopen it to start shortcuts. macOS controls
when permissions need renewing. Keep the signing key in your login Keychain.

## Credits

Ideas and reference points: [OpenAI Skydive](https://openai.com/index/meet-skydive/),
[NanoSkydive](https://github.com/TianyuCodings/NanoSkydive) (streamed line commands),
[Rikinshah787/open-skydive](https://github.com/Rikinshah787/open-skydive) (local reflex),
[Steelman-Labs/open-skydive](https://github.com/Steelman-Labs/open-skydive) and
[wr-web/openskydive](https://github.com/wr-web/openskydive). Speech uses
[sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx).

MIT licence.

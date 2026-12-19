# Using Glide

[Installation and first run](../README.md) · [Voice](#offline-voice) · [Call Glide](#call-glide) · [MCP](#drive-glide-from-claude-code-codex-or-cursor) · [Measurements](#measurements)

## Ask about the pointer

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

## Apps, drafts and video

Give Milo a web address, for example “Open docs.python.org in Dia” or “Open
example dot org in Safari.” Glide opens the address directly without a model call.
Omit the browser to use your default. macOS supplies the registered browsers.
Common sites have local shortcuts. For other sites, try “Open the Notion website”
or “Open Figma in Dia.” With **Risky steps**, Milo opens a matching HTTPS homepage
without a prompt. A search on Google, Bing, Brave or DuckDuckGo can use terms from
your request directly. An unfamiliar destination, an action link or extra URL
parameters suggested by the model can still require review. **Every step** asks about routine
model actions too.
Keep the domain handy if the name is ambiguous.

On Mac, use the name of an installed app, such as “Open Keynote.” Glide asks
before launching an app outside its shortcuts or using an unfamiliar key combination.
A request with more work, such as “Open Safari and find a cooking video on YouTube”,
goes to the desktop model.
For a named browser profile, Glide asks the model to check the active profile
before navigating in that window.

Try “Open LinkedIn in Dia and draft replies to the first five messages.”
Milo opens Messaging and shows suggested replies in Glide. Reading a thread can
mark it as read. Check the highlighted target when Milo asks about a name it
cannot match locally. Review drafts for accuracy before using them.

For a spoken task with the local microphone, the review strip can show a phrase
like “Milo, approve 4 2 7 6.” Check the action and say the displayed phrase or
“Milo, stop.” Each review has its own digits. People or audio near the mic can
speak that phrase too. Phone and live sessions use their existing approval controls.

“Open Dia browser, open Gmail in it and compose an email” opens Gmail's compose link
in Dia. Glide checks for the English draft fields with Apple Vision and points to Subject.
Give the recipient and message as a follow-up. For longer requests the planner uses the
current view and completed commands to recover from malformed replies.

For a named video section, Glide asks the model to look for a chapter or transcript
timestamp. For a known time, try “Skip to 2:30 in this video.” When the model can
see the duration and progress bar, Glide calculates the click position and asks
the model to verify playback on the next screen.

## Offline voice

**Recommended setup for quick, hands-free requests**

1. In **Glide Home → Voice**, download the **English voice pack** or click **Upgrade**. Allow microphone access.
2. Turn on **Listen for “Hey Milo”** so you can start speaking without pressing a shortcut.
3. Choose **Parakeet v3 → Download and use** (672 MB) and check that **Parakeet v3** is selected under **Speech model**. Try **Test microphone** before running a command.

Say **“Hey Milo, open Safari”**, then **“Open a new tab”** and **“Scroll down”**.
After each local voice request, you have 45 seconds to give another command
without the wake phrase. The pill stays small for routine completions. Click it
to see the last result. Say **“Milo, stop”** or press Esc twice to end the exchange.

Glide checks the wording of follow-ups on your computer. Other people giving
commands nearby can still trigger it. If Milo ignores a request or a short answer
to a question, start with **“Milo”**. In wake mode, 45 seconds of quiet returns
Glide to waiting for its name.

The English pack (179 MB) uses Zipformer for early stop commands, Silero for speech boundaries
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

Parakeet v3 is particularly helpful for longer requests. Compare the same phrase
with both models under **Speech model**. This selection applies to desktop and phone
speech from the next microphone session. Gemini Live uses its own transcription.
The optional download uses NVIDIA's [Parakeet TDT 0.6B v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3)
in the [sherpa-onnx int8 conversion](https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Live voice

In **Glide Home → Voice**, add a [Gemini API key](https://aistudio.google.com/apikey)
and enable **Use Gemini Live when I talk**. Tap right Option on Mac or right Alt on
other platforms. Wake detection also works if enabled.

During a session, Google receives microphone audio and changing screen images through
the [Live API](https://ai.google.dev/gemini-api/docs/live-api). Interrupt by speaking
over Milo, or type in the top strip to join the conversation. Tap the key again or
press Esc twice to end the session. It also ends after 45 seconds of quiet.

Your selected desktop model handles actions from a fresh screenshot when available.
Otherwise, the live model can supply commands directly. Both use the same approval controls.

## Call Glide

1. Keep the computer awake and unlocked. For voice, install the [voice pack](#offline-voice) and `cloudflared` (`brew install cloudflared` on Mac). Reopen Glide Home.
2. Choose **Call → From anywhere → Turn on**, even on home Wi-Fi. Scan the QR code with your phone and open the link in Safari or Chrome.
3. Tap **Talk to Milo** and allow microphone access. Speak naturally and pause between requests. Try “Give me three newsletter names” followed by “Make the second one shorter.” The microphone stays on between requests. “Hey Milo” is optional on the phone.
4. Tap **Listening** to mute. The phone also stops listening when you switch away or an approval appears. Review the step and tap **Approve** or **Stop**. Use the keyboard at any time outside a review. Tap the speaker to read replies aloud when your browser offers an on-device English voice.
5. Tap the red phone button to disconnect. On the computer, **Forget** revokes the current pairing and displays a fresh QR code. **Turn off** closes the server and tunnel.

The computer transcribes microphone audio locally. The selected model receives the request and, for screen tasks, the screen image. Tap the screen to zoom in and drag to pan.

| Mode | How it connects | Notes |
| --- | --- | --- |
| From anywhere | HTTPS via a [Cloudflare quick tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/). | Voice and text. The address changes each time you start a tunnel. |
| On this network | Plain HTTP to the computer's local address | Screen and typed requests on trusted networks only. Phone browsers block microphone access on plain HTTP. |

### Who can connect

Anyone with the full QR link can use it first, so keep the code private. The address alone opens a pairing page. Each unused code expires after 60 seconds. Pairing hides the code and grants one phone access to the screen, commands and approvals. The session key lives in the browser tab and in computer memory. The session ends after an hour, after 90 seconds without authenticated requests, or when Glide quits. Phones remembered by older versions must pair again.

Cloudflare terminates HTTPS and delivers the web page. In **From anywhere**, the browser and Glide also encrypt screen frames, microphone audio, text and approvals with AES-GCM. The QR secret stays in the link fragment and the page removes it from the address bar. Cloudflare still handles the page code and sees traffic metadata such as timing and size. **On this network** sends the pairing credential and call data in cleartext.

## Drive Glide from Claude Code, Codex or Cursor

Glide can act as a [Model Context Protocol](https://modelcontextprotocol.io) server
over standard input and output. Quit any running copy of Glide. For Claude Code or Cursor,
use this configuration in `.mcp.json` or `.cursor/mcp.json`. Replace `/path/to/glide`
with the absolute path to your checkout.

```json
{
  "mcpServers": {
    "glide": {
      "command": "uv",
      "args": ["run", "--locked", "--no-dev", "--directory", "/path/to/glide", "python", "launch.py", "mcp"]
    }
  }
}
```

With the built app, use `/Applications/Glide.app/Contents/MacOS/Glide` with `["mcp"]` instead.

For Codex, add the following to `~/.codex/config.toml` for the installed Mac app.

```toml
[mcp_servers.glide]
command = "/Applications/Glide.app/Contents/MacOS/Glide"
args = ["mcp"]
```

| Tool | Does |
| --- | --- |
| `glide_see` | Screenshot of the main display |
| `glide_act` | Runs a batch of Glide commands (click, type, key, scroll, drag, open, marks) and returns a fresh screenshot |
| `glide_do` | Hands a whole task to the model chosen in Glide's Settings |
| `glide_stop` | Stops the run and releases the mouse and keyboard |

Use `glide_see` before `glide_act`. Only `glide_do` needs a vision model configured
in Glide. Recognized risky clicks wait for approval on the strip. Moving the mouse
stops the run. The agent has no approval tool.

## Why it is fast

Glide uses three shortcuts to keep latency low.

1. **Commands stream.** The model writes one short command per line (`click 412 288 Compose`)
   and each runs the instant its line ends, while the rest of the reply is still arriving.
2. **Many actions per look.** Glide can work through several visible targets together.
   When navigation changes the page, Glide looks again.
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

## Measurements

These are development measurements. The Linux VM had eight CPU cores, no GPU and a 1440×900 virtual display. The test window counts
its own hits and misses. See [benchmark commands](../CONTRIBUTING.md#benchmarks) for the setup.

| Test | Result | What it measures |
| --- | --- | --- |
| `reflex`: one square lights up at a time, 15 s | **2,011 clicks/min**, 0 misses, 30 ms per click | The local chase reflex. No model in the loop. |
| `burst`: 10 targets per look, 12 looks | **474 clicks/min**, 0 misses | Glide's streaming loop against a stand-in model server with 0.6 s to first token and 150 tokens/s. Not a real provider. |
| `reflex` on a macOS arm64 VM, 1600×1200 | **1,657 clicks/min**, 0 misses, 36 ms per click | Same test on macOS. |
| `burst` on the same macOS VM | **429 clicks/min**, 0 misses | Same test on macOS. |
| `model` with Ollama `qwen3-vl:2b-instruct` on CPU | 1 of 3 targets, 22 s | A real but very small local model. Commands parsed and ran; accuracy and speed were poor. |

For hosted Gemini measurements see [Status](#status).
Use **Settings > Model > Test speed** to see the time to the first command on your connection.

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
| Stripe coupons | Gemini on a simulated dashboard resumed after sign-in, recovered through search when navigation stalled and waited for approval. No live coupon was created. |
| macOS hardware | Physical microphone, Retina and multiple physical displays remain untested. |
| Call Glide: pairing, live screen, text, voice, approvals | Run on Linux and on macOS with a phone-sized Chrome, on the local address and through a real Cloudflare tunnel; voice with Chrome's fake microphone. Not run on a real phone. |
| MCP server | Run on Linux with a scripted client: 8 clicks plus the follow-up screenshot in 225 ms. Not run with a real coding agent or on macOS. |
| Windows x64 | Dependency resolution checked for Python 3.12. Runtime unverified. |
| Wake phrase | Parakeet v3 detected “Milo” in 12 of 12 synthetic Mac voices, “Hey Milo” in 11 and “Hey Glide” in 8. The original streaming-only pack detected “Milo” in 2. These counts measure the wake phrase alone. |
| Action cursor | The companion follows actions and ignores clicks. Desktop input still uses the system pointer. Guide marks leave your pointer free. |

## Troubleshooting

### Mac permissions

Open the installed copy of Glide from **Applications**. In **System Settings → Privacy & Security**, open **Screen & System Audio Recording** (called **Screen Recording** on some versions). If Glide is missing, click **+** at the bottom, choose **Applications → Glide**, click **Open** and enable Glide. Repeat under **Accessibility** and, if macOS requests it for shortcuts, **Input Monitoring**.

For **Microphone**, start **Voice → Test microphone** after downloading the voice pack. Choose **Allow** when macOS asks, or enable Glide in **Privacy & Security → Microphone** if you previously declined.

Choose **Quit Glide** in the menu bar, reopen it from Applications and select **Check again** in Home. If a permission still fails after an update, remove the old Glide entry with **−** where available, then use **+** to add the installed copy again and relaunch.

### Common issues

| Symptom | What to try |
| --- | --- |
| The strip is missing | Reopen Glide Home from the menu bar or system tray. Check for **Resume** and quit any second copy. |
| A Mac shortcut does nothing | Use the waveform on the strip. Check **Home → Shortcuts** and grant Accessibility to the copy you launched. Quit and reopen it. |
| Glide can’t see or control a Mac window | Confirm Screen Recording and Accessibility, then reopen Glide and choose **Check again**. Return to the original window for a pending approval. |
| **Check mic** appears | Check the system input source, mute switch and microphone permission, then use **Voice → Test microphone**. |
| **Test speed** fails | Check the model ID, vision support, API credits and access. For Ollama, check that the server is running and the selected model appears in `ollama list`. |
| Qt cannot load `xcb` on Linux | Start in an X11 desktop session with the [desktop libraries](../README.md#linux) installed. |
| Changes to SwiftUI Home are missing | Rebuild with `uv run --locked --no-dev python build_app.py --home-only` and restart the source launcher. |

## Keep Mac permissions across updates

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

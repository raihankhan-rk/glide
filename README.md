# Kestrel

A local desktop assistant for macOS, with Windows adapters and a Linux/X11 development path. Speak or type, ask about the primary display, draw a guide, or let Kestrel take actions. **Echo** turns successful commands into visual routines that you can reuse or follow yourself.

This is an independent MIT-licensed developer preview. It uses an original Qt interface, a local Qwen3-VL model via Ollama, and streaming English speech recognition with sherpa-onnx. It requires no API key or hosted account.

## Start on a Mac

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Ollama](https://ollama.com/download/mac). Open Ollama. Prefer Apple silicon with at least 16 GB of unified memory for vision.
2. Extract the project, open a terminal in its directory and run the command below. You can also double-click **Start Kestrel.command**. The first run downloads Python 3.12 and locked dependencies.
3. In Kestrel, open the sliders in the upper right. Request Mac access. In **System Settings → Privacy & Security**, allow Accessibility and Screen & System Audio Recording for the host macOS names (Terminal or Python when running from source, Kestrel when bundled). Allow Input Monitoring if prompted for global shortcuts. Quit and reopen the app after changing permissions.
4. In Kestrel settings, download **2B** for quick visual requests or **4B** for harder tasks. If Ollama is offline, start it and press Refresh. The optional **English voice** download is about 74 MB. Press the microphone and grant microphone permission to listen. Press it again to disconnect.
5. Focus the application you want to control on the primary display. Press **Control + Option + Space**. Start with Guide and try “Circle the search field”. Try “New tab” in Act with a browser focused.

```sh
uv run --locked --no-dev python launch.py
```

To install the model directly, use `ollama pull qwen3-vl:2b-instruct`. Kestrel expects Ollama on loopback port 11434. Use a current Ollama release with support for the explicit Instruct tags. The local Ollama runtime manages GPU acceleration and model caching.

### Windows

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Ollama](https://ollama.com/download/windows) on Windows x64. Start Ollama, then double-click **Start Kestrel.cmd** or run the same Python launch command. Use **Ctrl + Alt + Space**. Enable microphone access for desktop applications. Use normal, non-elevated applications. The Windows adapter restores the foreground window, uses DPI-aware input coordinates, and translates common shortcuts to Ctrl.

### Native builds

On the target OS, run the following from the project directory. The build script generates the icon and packages the current architecture. The outputs are local unsigned builds. On macOS, move the app to Applications before granting permissions. On Windows, keep the entire output folder together.

```sh
uv run --locked --group package python build_app.py
```

- macOS produces `dist/Kestrel.app`.
- Windows produces `dist/Kestrel/Kestrel.exe`.

## Using Kestrel

| Control | Behavior |
| --- | --- |
| Act | Performs desktop operations. By default, model actions pause for review. Check both the highlighted target and the proposed text or key. |
| Guide | Gives one visual hint or instruction per request. Echo walkthroughs wait for Next step. Guide issues no mouse or keyboard operations. |
| Steer | Interrupts a plan and brings back the composer. Speak another request while connected or type a correction. |
| Double Escape within a second | Cancels the active task, stops listening and dismisses annotations. The HUD Stop button cancels just the task. |
| History | Shows the recent session. Clear session discards recent requests and unsaved steps. |
| Settings | Pick a model, adjust pointer speed, download speech, and save custom instructions for vision tasks. |

Move the pointer while the model plans or start typing in another app to interrupt. The voice recognizer shows partial transcripts. It submits commands after a short pause and treats “stop” as an immediate interruption. Background speech can issue commands while listening. Check the listening indicator before leaving the microphone on.

### Commands worth trying

- “Scroll down”, “New tab”, “Next tab”, “Zoom in”, “Undo”, “Press shift tab” and “Type Meeting notes” use the local command parser. Keep the cursor over the intended window for scrolling. Common navigation commands can run immediately.
- “Open Notes” and “Open Safari” on Mac, or “Open Notepad” on Windows, use a small app allowlist.
- “Circle here” and “Click here” use the current pointer. Hover over the target and use your voice or press Return to submit.
- “Circle the blue button” and “Click the red dot” try local color and shape matching. Mac also tries on-device Vision OCR for commands such as “Click Continue”.
- “What is the total on this invoice?”, “Show me where to change the font”, and “Find the calendar view and switch it to week” use the vision model.
- For precise drawing, use coordinates from 0 to 1000 on each axis. Try `circle 500 500 Start here`, `box 100 100 to 450 320 Header` or `arrow 200 200 to 800 500 Continue`.

### Teach an Echo

1. Open the circular arrow and choose **Start teaching**. Run a sequence of Kestrel commands. Only completed Kestrel operations enter the routine. Manual activity is outside the recording.
2. For example, focus a text editor, hover over a distinctive formatting control, say “Click here”, then use “Type Draft heading”. Open Echo, name it “Heading”, and save. You can also save the last completed run directly.
3. Restore the starting screen. Move the window and say “Echo Heading”. In Act, review each action and provide a new heading. In Guide, follow the markers and perform the steps yourself.

Echo uses grayscale template matching for pointer targets including drag endpoints. It rejects low-confidence and duplicate matches. Zoom, theme, hover styling and large layout changes can invalidate a target. Keyboard actions use the focused app. A saved routine can still match the wrong control. Check the highlighted location before approving.

## Local data and controls

- Kestrel has no telemetry or cloud model option. Requests to Ollama use a fixed IPv4 loopback address with environment proxies disabled and an allowlist of local model names. Initial package and model downloads need internet. The microphone model comes from a pinned Hugging Face revision with SHA-256 checks. Applications you control can themselves use the network.
- Kestrel captures the primary screen on demand, hides its controls for capture, and sends compressed frames, the current request, recent context and custom instructions to the local Ollama process. Frames can include sensitive content anywhere on that display. Close private windows and handle sign-in yourself.
- Audio, full frames and conversation history are held in memory by Kestrel. Ollama manages its own model cache and logs. Kestrel keeps the last 30 exchanges and supplies up to three preceding exchanges for follow-ups. The global keyboard listener tracks shortcut modifiers and signals interruptions.
- Preferences, installed voice files and explicitly saved Echo routines live in the platform user data directory, usually `~/Library/Application Support/Kestrel` or `%LOCALAPPDATA%\Kestrel`. Saved routines store small grayscale crops around targets. Crops can contain readable text. Typed actions become input slots. These files are local and unencrypted. Delete individual routines from Echo. Quit and remove the data directory to reset all Kestrel data. Ollama models are managed separately.
- Optional automatic mode can click, move and scroll without review. It uses model-provided labels to flag risky clicks and can miss them. Run under supervision. The action validator restricts keys, coordinates, scroll sizes and app names. Plans have a 16-step limit, a repeated-action guard and a screen-change check before acting.

## Performance and verification

These observations come from a Linux x86-64 CPU VM on synthetic screens. Completion timing includes desktop dispatch and UI updates for the desktop cases. The model timings cover the planning request alone. Model choice, screen contents, hardware, warm caches and user approval time all affect latency.

| Experiment | Observed |
| --- | --- |
| Direct scroll, five runs on an isolated 800 × 500 X11 display | 67 ms median |
| Circle a unique blue button through local shape matching | 104 ms |
| Qwen3-VL 2B Instruct, new 960 × 600 order summary | 14.6 s to answer a total correctly |
| Two follow-ups on the same cached image | 0.82 s to identify the cheapest item, 0.75 s to locate Details |
| English streaming decoder on a 6.625 s reference sample plus trailing silence | 0.39 s offline decoding, matching transcript |

Real screen automation on X11 exercised clicking, typing, scrolling and relocating an Echo target shifted 220 pixels. Speech recognition can mishear short commands, especially with synthetic speech. There is no measured Skydive comparison. Native macOS and Windows builds, permissions, actual microphone hardware and multi-app workflows still need on-device validation. The vision loop operates on successive screenshots and phrase-level speech. Continuous audiovisual streaming and mid-sentence execution are outside this release.

## Development

```sh
uv sync --locked
uv run --locked pytest -q
uv run --locked ruff check .
uv run --locked ruff format --check .
```

Linux development requires X11, PortAudio and Qt's XCB libraries. On Ubuntu, install `libportaudio2`, `libxcb-cursor0` and the usual Qt X11 dependencies. Unit tests use generated images and fake action sinks. They require no model, microphone or desktop permissions.

## References and licenses

The original interaction reference is [OpenAI Skydive](https://learn.chatgpt.com/docs/features/skydive). The research included [Steelman Labs](https://github.com/Steelman-Labs/open-skydive), [OpenSkydive](https://github.com/wr-web/openskydive) and the [Omni-3B adapter](https://huggingface.co/rui232/openskydive-omni-3b-lora-v2). Kestrel uses its own implementation. The separate local vision and speech runtimes allow deterministic shortcuts and Echo to run without model inference.

Project source is MIT licensed. External downloads and dependencies retain their own licenses, including [Qwen3-VL Instruct](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct), [streaming Zipformer](https://huggingface.co/csukuangfj/sherpa-onnx-streaming-zipformer-en-2023-06-26) and [Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html). Model weights and third-party binaries are excluded from this source tree.

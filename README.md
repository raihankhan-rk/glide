<h1 align="center">
  <img src="docs/assets/glide.png" alt="Glide" width="900">
</h1>

<p align="center"><strong>A desktop assistant that can point out the next step or take it for you.</strong></p>

<p align="center">
  <a href="https://github.com/raihankhan-rk/glide/releases/latest/download/Glide-macOS-arm64.dmg"><img alt="Download the Apple Silicon DMG" src="https://img.shields.io/badge/Download%20for%20Mac-Apple%20Silicon-ffc29d?style=for-the-badge&amp;logo=apple&amp;logoColor=white&amp;labelColor=30283f"></a>
</p>

<p align="center">
  <a href="#install-on-mac">Install</a> ·
  <a href="#run-from-source">Run from source</a> ·
  <a href="docs/guide.md">User guide</a> ·
  <a href="#privacy-and-control">Privacy</a> ·
  <a href="CONTRIBUTING.md">Contribute</a> ·
  <a href="LICENSE">MIT</a>
</p>

Ask **“Where’s the Archive button?”** and Glide marks it on your screen. Ask **“Draft a reply”** and it can click into the editor, type and wait for your next instruction. Talk to Milo, the little glider at the top of your screen, or type a request. Press **Esc twice** to stop.

<p align="center"><img src="docs/assets/guide.png" width="680" alt="Glide pointing to Archive above a sample inbox"></p>

## Install on Mac

**Apple Silicon · macOS 14 or later** · [Download the DMG](https://github.com/raihankhan-rk/glide/releases/latest/download/Glide-macOS-arm64.dmg) · [Releases and SHA-256 checksums](https://github.com/raihankhan-rk/glide/releases/latest)

1. Open the disk image, drag **Glide** into **Applications**, then eject the disk image. The app includes Python and the native Home screen.
2. Open **Glide** from Applications. This preview uses an ad hoc signature and has no Apple notarization. If macOS blocks the first launch, verify the download, then use **System Settings → Privacy & Security → Open Anyway** for Glide. [Apple’s instructions](https://support.apple.com/en-us/102445)
3. In **Glide Home**, click **Allow…** for Screen Recording and Accessibility. Open **System Settings → Privacy & Security** and enable Glide in each pane below.

   **Glide missing from the list?** Click **+** at the bottom of the pane. Choose **Applications → Glide**, click **Open**, then turn on the switch next to **Glide**. Repeat this in each pane that has a **+** button.

   | Permission | When to enable it |
   | --- | --- |
   | **Screen & System Audio Recording** (or **Screen Recording**) | For screen questions and guidance. Enable screen access for Glide, even if it already has system audio access. |
   | **Accessibility** | For clicking, typing and controlling apps. |
   | **Input Monitoring** | If macOS requests it for global shortcuts. |
   | **Microphone** | For voice. If Glide is missing, download the voice pack and click **Voice → Test microphone** to trigger the macOS prompt. Choose **Allow**. |

4. Choose **Quit Glide** from the menu bar, reopen Glide from **Applications** and click **Check again** in Home. Closing the Home window leaves Glide running.

**Updating from 0.8.0 or earlier?** Quit Glide, drag the new copy to **Applications** and choose **Replace**. Open the new copy. Your settings, voice packs and Echo routines stay in place. macOS may ask you to grant permissions again.

**From 0.9.0 onward**, the Mac app checks GitHub Releases in the background. To check now, click Glide in the menu bar and choose **Check for Updates…** while idle. Click **Install Update** to download, verify and relaunch. Glide waits for an active task or call to finish. You can also choose **Remind Me Later**.

<details>
<summary>Verify the download, update or uninstall</summary>

Download the DMG and its matching `.dmg.sha256` file from the same release. In Terminal, run

```sh
cd ~/Downloads
shasum -a 256 -c Glide-macOS-arm64.dmg.sha256
```

Look for `Glide-macOS-arm64.dmg: OK`. If an in-app update fails, you can always quit Glide and replace the app in Applications using a verified download.

To uninstall, remove any saved provider keys in **Model**, forget paired phones in **Call**, quit Glide and move the app to Trash. Preferences, downloaded models and Echo routines stay in `~/Library/Application Support/Glide` until you remove that folder.

</details>

## Try it in a minute

1. **Without a key**, hover over a word in another window. Press **Control + Option + Shift + Space**, type `circle here` and press Return. Try `scroll down` on a long page. Both commands run locally.
2. **For screen questions**, choose a vision model under **Model**. Open a page, switch on **Control → Guide me** and ask “Which button exports this report?” Glide can draw an arrow and explain the choice while you do the clicking.
3. **Recommended for fast, hands-free use.** In **Glide Home → Voice**, download the **English voice pack** (or choose **Upgrade**), allow Microphone access and turn on **Listen for “Hey Milo”**. Choose **Parakeet v3 → Download and use** for more reliable recognition, especially on longer requests. Check the transcript with **Test microphone**, then say “Hey Milo, open Safari.”

| Action | macOS | Linux and Windows |
| --- | --- | --- |
| Type a request | Control + Option + Shift + Space | Ctrl + Alt + Shift + Space |
| Toggle listening | Control + Option + Space or tap right Option | Ctrl + Alt + Space or tap right Alt |
| Stop everything | Esc twice | Esc twice |

## What to try next

Ask a general question like **“Explain compound interest”**, then try **“Show the math for $500 at 5% over ten years.”** For a text-only answer, start with **`Ask:`**. This ends any active Gemini Live session and sends the question and conversation context to your chosen model without capturing the desktop. Text answers stream into the strip. You can select and copy them.

Switch from conversation to action with **“Give me three names for a newsletter”**, **“Make the second one shorter”**, then **“Type that in the title field.”** For a multi-page form, give Glide the details it should use and tell it where to stop. It checks the screen after Next or Continue. Handle sign-in and system permission prompts yourself.

| Ask Milo | What to expect |
| --- | --- |
| “What does this do?” | Hover over a control. Glide marks the item and explains it. |
| “Open docs.python.org in Dia.” | Glide opens the address directly. If you say “Open Figma in Dia,” Milo can look up the homepage. |
| “Open LinkedIn in Dia and draft replies to the first five messages.” | Finish browser setup and sign in if prompted. Review drafts in Glide. Opening conversations may mark them as read. |
| “Open Gmail in Dia and compose an email.” | On Mac, Glide looks for the draft editor. Give it the recipient and message in a follow-up. |
| “Open the Stripe dashboard and create a coupon code named Milo.” | Glide can find Coupons, ask for the discount and duration, and pause before creation. Confirm the account, mode and customer-facing code before approving. |
| “Show me the Figma email.” | With your inbox visible, Glide can point out the matching message. |

Glide runs complete commands as the model streams them. It can fill several visible fields in one pass and look again when the page changes. Complex requests and stalled navigation get extra reasoning on supported models. Results depend on the model and the screen. The Gmail and Stripe examples were tested with simulated dashboards. [How it works and performance measurements](docs/guide.md#why-it-is-fast)

<p align="center"><img src="docs/assets/cursor.png" width="540" alt="Glide Home showing the Orbit cursor with Mint and Pulse selected"></p>

Choose **Scout**, **Orbit** or **Wing** in **Home → Cursor**, then pick a color and motion. The companion stays visible while Glide works and steps aside for approvals. Guide marks leave the mouse free. Desktop actions use your system pointer.

- **Echo** remembers a sequence of steps and prompts for fresh text on replay.
- **[Call Glide](docs/guide.md#call-glide)** lets you see the desktop, speak or type requests and review actions. Choose **Call → From anywhere** for the phone microphone, even on home Wi-Fi. Scan the code and tap **Talk to Milo** once to start a conversation.
- **[MCP](docs/guide.md#drive-glide-from-claude-code-codex-or-cursor)** lets a coding agent use the same desktop controls.
- **[Gemini Live](docs/guide.md#live-voice)** adds spoken replies and interruption during a conversation.

## Choose a model

For local inference, install [Ollama](https://ollama.com/download), start it and download a vision model. For example, run

```sh
ollama pull qwen3-vl:2b-instruct
```

Select **Model → Ollama**, choose the downloaded model and click **Test speed**. A larger vision model can improve targeting if your machine has enough memory. For local use, keep Live voice and Call Glide off and use the [offline voice pack](docs/guide.md#offline-voice).

| Provider | Setup in Glide Home | Optional environment variable |
| --- | --- | --- |
| OpenRouter (default) | Sign in or add an API key. Choose a vision model. | `OPENROUTER_API_KEY` |
| Claude | Use a [Claude Console](https://console.anthropic.com/) API key. | `ANTHROPIC_API_KEY` |
| Gemini | Use a [Google AI Studio](https://aistudio.google.com/apikey) key. Live voice shares this key. | `GEMINI_API_KEY` |
| OpenAI-compatible | Enter the API base including the version path, model ID and key if required. Use HTTPS or HTTP on localhost. | `GLIDE_ENDPOINT_API_KEY` |

**Test speed** measures time to the first command using a blank image. Hosted providers may charge for requests. Glide saves keys in the OS keychain. Claude prefers the saved key. Other providers prefer the environment variable.

## Privacy and control

- **Mac updates** use [Sparkle](https://sparkle-project.org/) to fetch a signed update feed from GitHub over HTTPS. GitHub receives your IP address and the app and updater versions. Glide verifies the update signature before unpacking it. Source runs and MCP server sessions skip these checks.
- **Guide me** prevents clicking and typing. **Risky steps** is the default approval setting for actions Glide recognizes, including Send and Delete. Choose **Every step** to review routine model clicks and typing too. Labels can be wrong. Watch the target before approving and handle sign-in and payment details yourself. For local voice tasks, you can say the approval phrase and digits shown for that step. Anyone near the microphone can say the phrase.
- **Screen requests** send screenshots, your request and recent conversation with that provider to the selected vision model. Offline speech recognition keeps audio local, but a hosted model still receives the transcript. **Gemini Live** streams microphone audio and screenshots to Google while connected.
- **History** keeps up to 30 turns in memory until you clear it or quit. Typed and regular voice requests share context for the same provider and custom endpoint. Long replies and older turns may be shortened or omitted. Gemini Live has its own conversation. **Echo** stores small images of visual targets locally and replaces typed values with prompts. Those images may include nearby text.
- **Phone access** is opt-in. One paired phone can view the desktop and approve actions for up to an hour. Unused QR codes change every minute. **From anywhere** encrypts call data over a Cloudflare tunnel. **On this network** uses unencrypted HTTP for screen and text. Use it only on a trusted network. An MCP client can also receive screenshots.

## Run from source

Install [Git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/). Run these commands in Terminal, a Linux shell or PowerShell. The first launch installs Python 3.12 and the locked dependencies in a local virtual environment.

```sh
git clone https://github.com/raihankhan-rk/glide.git
cd glide
uv run --locked --no-dev python launch.py
```

### macOS

You can also double-click **Start Glide.command** once uv is installed. macOS may assign permissions to Terminal or Python for a source run. Grant access to the host macOS names, then restart it. The default source UI uses Qt. For SwiftUI Home, install the Xcode Command Line Tools with `xcode-select --install` and run

```sh
uv run --locked --no-dev python build_app.py --home-only
uv run --locked --no-dev python launch.py
```

### Linux

Use an **X11** desktop. The capture and input backends need an active display. Native Wayland sessions can restrict both. On Ubuntu 24.04, install the desktop libraries before launching if they are missing.

```sh
sudo apt install libportaudio2 libxcb-cursor0 libxkbcommon-x11-0 libgl1 libegl1 gnome-keyring
uv run --locked --no-dev python launch.py
```

Unlock a Secret Service keyring to save keys, or set the corresponding environment variable. Linux uses Qt Home. Direct named app launches and Apple Vision label matching are Mac-specific in this workflow.

### Windows

**Experimental, x64.** The Python 3.12 dependencies resolve for Windows. Desktop operation remains unverified. After installing Git and uv, use the same commands in PowerShell or double-click **Start Glide.cmd**. Allow desktop apps to use the microphone for voice. Direct app launches are limited to Calculator, Notepad and Paint.

## Benchmarks

<p align="center"><img src="docs/assets/approval.png" width="440" alt="Glide asking to click Send, with Deny and Allow buttons"></p>
<p align="center"><img src="docs/assets/home.png" width="600" alt="Glide Home listening, with every health check passing"></p>

[docs/benchmarks.md](docs/benchmarks.md) compares each release on the same Mac tasks: launch speed, Calculator, browsing, approvals, long tasks, interruption and a Shotcut edit.
In v0.11.0, the new AppleScript, watch and spoken-reply rows passed. The Shotcut edit still fails, but Milo now says when it may not be finished in 2 of 3 runs.
The harness in [bench/macos](bench/macos) reruns them, and each release adds a column.

## Contribute

See [CONTRIBUTING.md](CONTRIBUTING.md) for the project map, development setup, tests, benchmarks, packaging and pull request guidelines. For help with setup, see [Troubleshooting](docs/guide.md#troubleshooting).

## Credits and license

Glide is an independent project inspired by [OpenAI Skydive](https://openai.com/index/meet-skydive/) and [Freefall](https://github.com/walidboulanouar/freefall). Other references include [NanoSkydive](https://github.com/TianyuCodings/NanoSkydive) for streaming commands, [Rikinshah787/open-skydive](https://github.com/Rikinshah787/open-skydive) for local actions, [Steelman Labs](https://github.com/Steelman-Labs/open-skydive) and [wr-web](https://github.com/wr-web/openskydive). Offline voice uses [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx).

Glide is available under the [MIT license](LICENSE). Downloaded models have their own licenses.

# Contributing to Glide

Bug reports, improvements to speech and desktop control, platform fixes and documentation are welcome.
For a large change, describe the user-visible problem in an issue first so others can help with the design.

## Set up a checkout

Install [Git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/).
Follow the [platform notes](README.md#run-from-source) for desktop libraries and permissions.
Clone your fork if you contribute through a fork, or use the upstream URL below.

```sh
git clone https://github.com/raihankhan-rk/glide.git
cd glide
git switch -c fix/describe-the-change
uv sync --locked
uv run --locked python launch.py
```

uv selects Python 3.12 and installs the development dependencies. Quit any other running
copy of Glide before testing shortcuts. Start with `circle here` on a sample page.
The local test suite works without provider keys or a downloaded voice model.

## Where to make changes

| Area | Files |
| --- | --- |
| Task loop, retries, approvals and cancellation | [engine.py](glide/engine.py) |
| Model requests, image coordinates and streaming replies | [providers.py](glide/providers.py) |
| Command parsing, allowed inputs and risk labels | [actions.py](glide/actions.py) |
| Capture, pointer input, shortcuts and macOS window handling | [desktop.py](glide/desktop.py) |
| Application state, settings, strip and cursor | [app.py](glide/app.py), [widgets.py](glide/widgets.py), [art.py](glide/art.py) |
| SwiftUI Home and the Qt bridge | [Home.swift](native/Home.swift), [native_home.py](glide/native_home.py) |
| Offline speech, microphone comparison and Gemini Live | [voice.py](glide/voice.py), [mic_test.py](glide/mic_test.py), [live.py](glide/live.py) |
| Phone and agent integrations | [call.py](glide/call.py), [call.html](glide/call.html), [mcp.py](glide/mcp.py) |

## Test a change

Run these commands from the repository root with a graphical session available.

```sh
uv lock --check
uv run --locked ruff format --check .
uv run --locked ruff check .
uv run --locked python -m pytest -q -rs
```

On a headless Linux machine, run `QT_QPA_PLATFORM=offscreen uv run --locked python -m pytest -q -rs`.
Use Xvfb for checks that need an X11 display. macOS-only tests skip on Linux.
The macOS bundle test requires a built app in `dist/Glide.app`.

- Add a focused regression test for a bug. For a planner change, use the synthetic screens and scripted replies in [test_core.py](tests/test_core.py). Include a case where the user cancels or the target changes.
- Preserve the approval path for recognized risky actions. Use a disposable test window to check navigation, refusal and cancellation. Keep real messages, purchases and account changes out of fixtures.
- For UI changes, check both a normal window and a full-screen app. Note the OS, display scale and which steps were simulated.
- Keep credentials in the system keychain or the [documented environment variables](README.md#choose-a-model). Use synthetic text and images in logs, tests and screenshots. Remove pairing links and personal information from bug reports.

## Benchmarks

The [benchmark](bench/clicks.py) moves the real pointer. Run it in a dedicated desktop session, keep its target board in front and avoid moving the mouse during the run.

```sh
uv run --locked python bench/clicks.py reflex --seconds 15
uv run --locked python bench/clicks.py burst --looks 12 --targets 10
```

`reflex` measures local targeting. `burst` uses a simulated streaming provider.
Report hits, misses, timing, display size and mode alongside performance claims.
For a breakdown of an interactive request, see [timings](docs/guide.md#why-it-is-fast).

## Build a desktop app

Build on the target OS. PyInstaller writes the native app to `dist/`.

```sh
uv run --locked --group package python build_app.py
```

On Linux, keep the whole `dist/Glide/` directory together and run `dist/Glide/Glide`.
The experimental Windows target produces `dist\Glide\Glide.exe` with adjacent runtime files.

On macOS, install the Xcode Command Line Tools. Run the following on an Apple Silicon Mac
to build both Swift helpers, package the app, verify its signature and produce a compressed
disk image with an Applications shortcut.

```sh
uv run --isolated --managed-python --locked --group package python build_app.py --dmg
uv run --locked --group package python -m pytest -q -rs
cd dist
shasum -a 256 -c Glide-macOS-arm64.dmg.sha256
hdiutil verify Glide-macOS-arm64.dmg
```

Use a fresh uv-managed Python for release builds. A local Homebrew Python can raise the minimum macOS version of the bundled interpreter.

Open the image in Finder. Check that the arrow points from Glide on the left to
Applications on the right. Drag Glide to a fresh directory, eject the disk image
and launch the copy. Check Home, shortcuts and a local guide mark. Default builds are ad hoc signed.
See [Mac signing](docs/guide.md#keep-mac-permissions-across-updates) for local development.
Publish installers and matching checksums as release assets. Keep generated builds out of Git.

### Publish a Mac update

The Mac build downloads a pinned Sparkle framework, verifies its SHA-256 digest and bundles its license. The desktop app reads `appcast.xml` from the latest GitHub release. Forks distributing their own builds should change the release URL, bundle ID and public key under `[tool.glide.mac]` before building.

1. Bump the project and MCP versions, increment `tool.glide.mac.build` for each release and run `uv lock`. Sparkle uses the build number to decide which release is newer.
2. Build and test the final DMG as above. On a trusted signing host at the same revision, provide `GLIDE_UPDATE_SIGNING_KEY` through the secret store for the signing command only. It holds the base64-encoded 32-byte Ed25519 seed matching the public key already in installed copies. Keep it out of Git, logs and build artifacts.
3. Run `uv run --locked python sign_update.py --notes "Short description of the changes"` with the final DMG in `dist/`. The command signs both the exact DMG bytes and the feed. Leave both files untouched after signing.
4. Publish `Glide-macOS-arm64.dmg`, `Glide-macOS-arm64.dmg.sha256` and `appcast.xml` together in the latest GitHub release tagged `v<version>`. Verify the published download and use **Check for Updates…** on a Mac. Sparkle signatures are separate from Apple Developer ID signing and notarization.

## Send a pull request

Push your branch and open a pull request against `main`. Explain the problem, the behavior
after the change and how you tested it. Include a screenshot for visual changes and list
any platforms or devices still untested. Update the guide when controls or setup change.
If dependencies change, update `pyproject.toml` and regenerate `uv.lock` with `uv lock`.

For bug reports, include the Glide version, OS, provider and model, a minimal example,
the expected result and the actual result. Report sensitive issues privately to the
maintainer. Contributions use the project's [MIT license](LICENSE).

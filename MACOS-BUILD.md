# Mac version: build without owning a Mac

The Windows `.exe` cannot run natively on macOS. The Mac application is **VideoStudio.app**. This source package includes a GitHub Actions workflow that builds it on GitHub's cloud Macs, manually or when the Mac build configuration changes on `main`.

## Compatibility target

- Apple Silicon: `VideoStudio-macOS-arm64.zip`
- Intel: `VideoStudio-macOS-x86_64.zip`
- Initial target: **macOS 15 or later**. Older versions have not been validated. This deliberately does not promise every macOS release.

The same source builds both versions. A universal application would also require universal builds of all Python extensions and embedded runtimes. The current speech-recognition dependencies ship separate architecture wheels, so there are two native downloads. Both architectures were successfully built and checked on GitHub's macOS 15 machines on 28 November 2026. This does not establish live playback or authenticated service compatibility.

## Current downloads

Use the [latest complete desktop release](https://github.com/WindyJunsa/video-studio/releases/latest) for the prepared starter lessons. The older initial build links below are retained only as build history.

## Initial build history

- [Apple Silicon (M-series Macs)](https://github.com/WindyJunsa/video-studio/actions/runs/46140645368/artifacts/15261013598), about 425 MB.
- [Intel Macs](https://github.com/WindyJunsa/video-studio/actions/runs/46140645368/artifacts/15261693820), about 468 MB.
- [Successful build and logs](https://github.com/WindyJunsa/video-studio/actions/runs/46140645368).

Sign in to GitHub with access to this private repository to download. These build artifacts expire on **12 December 2026**; save a copy or run the build workflow again. Extract the downloaded artifact ZIP, then extract the architecture-specific ZIP inside it. Move `VideoStudio.app` to Applications. Check **Apple menu → About This Mac**: a `Chip` entry with an M-series name means Apple Silicon; an Intel `Processor` entry means Intel.

## Cloud build

1. Create a **private** GitHub repository for Video Studio, or choose an existing private repository.
2. Put the contents of `VideoStudio-Mac-build-sources.zip` at the repository root, including `.github/workflows/build-macos.yml`. Do not upload the parent workspace, `data`, browser profiles, accounts, recordings, or Windows build folders.
3. Open **Actions → Build Mac apps → Run workflow**.
4. When both jobs pass, download their `VideoStudio-macOS-arm64` and `VideoStudio-macOS-x86_64` artifacts. Each contains a ZIP with the `.app` bundle.
5. On the target Mac, extract the appropriate app and move it into Applications. End users do not need Python, Node, or a separate Codex installation.

After a successful build, **Check Mac interfaces** automatically downloads the apps and opens their Armenian and English interfaces in an isolated diagnostic session. Its artifacts contain native window screenshots and results. This check can also be run manually with a successful build run ID; it does not modify the downloadable app or use saved accounts.

The workflow runs on demand or when Mac build configuration changes on `main`, and uses a read-only repository token. It does not log in to ChatGPT or YouTube, generate lessons, publish a release, or upload user accounts. Native runtimes are downloaded from official sources and verified against release checksums. Each build checks native dependencies, account isolation, and its app signature before producing the downloadable ZIP. GitHub-hosted macOS runs consume the account's Actions allowance and may incur charges depending on its plan and billing settings; running the workflow does not change those settings.

## macOS behavior

The packaged app stores learning data under `~/Library/Application Support/VideoStudio`. It uses macOS Keychain through the official bundled Codex runtime for ChatGPT sign-in. The Mac build starts with a direct network connection; configure a local proxy under Settings if needed. The app declares microphone access for speaking practice.

These initial builds use local/ad-hoc signing. They are **not Apple Developer ID signed or notarized**. macOS may require approval in Privacy & Security. A broadly distributed release should add Developer ID signing and notarization; no Apple credentials are included here, and the build does not disable Gatekeeper or strip quarantine automatically.

## Remaining validation

Both native `.app` downloads exist. Packaging, native dependency imports, bundled Node execution, a disconnected Codex account check, and app signature validation passed on both architectures. The [native interface checks](https://github.com/WindyJunsa/video-studio/actions/runs/46141478372) also passed on Apple Silicon and Intel: the packaged application opened, rendered both Armenian and English starter units, displayed the preparation guide, and produced window screenshots. Live YouTube playback, saved browser sessions, ChatGPT OAuth completion, audio output, and microphone recording still require Mac testing. Passing startup and interface checks does not establish that these interactive features work.

References: [PyInstaller platform builds](https://www.pyinstaller.org/en/stable/), [GitHub-hosted macOS runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), [Qt macOS support](https://doc.qt.io/qt-6.11/macos.html), [Qt WebEngine deployment](https://doc.qt.io/qt-6.11/qtwebengine-deploying.html).

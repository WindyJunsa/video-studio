# Mac version: build without owning a Mac

The Windows `.exe` cannot run natively on macOS. The Mac application is **VideoStudio.app**. This source package includes a GitHub Actions workflow that builds it on GitHub's cloud Macs, manually or when the Mac build configuration changes on `main`.

## Compatibility target

- Apple Silicon: `VideoStudio-macOS-arm64.zip`
- Intel: `VideoStudio-macOS-x86_64.zip`
- Initial target: **macOS 15 or later**. Older versions have not been validated. This deliberately does not promise every macOS release.

The same source builds both versions. A universal application would also require universal builds of all Python extensions and embedded runtimes. The current speech-recognition dependencies ship separate architecture wheels, so two native downloads are the dependable starting point. This is a build plan, not a claim that Mac playback or authentication has already passed device testing.

## Cloud build

1. Create a **private** GitHub repository for Video Studio, or choose an existing private repository.
2. Put the contents of `VideoStudio-Mac-build-sources.zip` at the repository root, including `.github/workflows/build-macos.yml`. Do not upload the parent workspace, `data`, browser profiles, accounts, recordings, or Windows build folders.
3. Open **Actions → Build Mac apps → Run workflow**.
4. When both jobs pass, download their `VideoStudio-macOS-arm64` and `VideoStudio-macOS-x86_64` artifacts. Each contains a ZIP with the `.app` bundle.
5. On the target Mac, extract the appropriate app and move it into Applications. End users do not need Python, Node, or a separate Codex installation.

The workflow runs on demand or when Mac build configuration changes on `main`, and uses a read-only repository token. It does not log in to ChatGPT or YouTube, generate lessons, publish a release, or upload user accounts. Native runtimes are downloaded from official sources and verified against release checksums. Each build checks native dependencies, account isolation, and its app signature before producing the downloadable ZIP. GitHub-hosted macOS runs consume the account's Actions allowance and may incur charges depending on its plan and billing settings; running the workflow does not change those settings.

## macOS behavior

The packaged app stores learning data under `~/Library/Application Support/VideoStudio`. It uses macOS Keychain through the official bundled Codex runtime for ChatGPT sign-in. The Mac build starts with a direct network connection; configure a local proxy under Settings if needed. The app declares microphone access for speaking practice.

These initial builds use local/ad-hoc signing. They are **not Apple Developer ID signed or notarized**. macOS may require approval in Privacy & Security. A broadly distributed release should add Developer ID signing and notarization; no Apple credentials are included here, and the build does not disable Gatekeeper or strip quarantine automatically.

## Remaining validation

The cloud workflow has to run before native `.app` downloads exist. It currently has not run for this project. Live YouTube playback, saved browser sessions, ChatGPT OAuth completion, audio output, and microphone recording still require Mac testing. Passing import and executable checks alone does not establish that these interactive features work.

References: [PyInstaller platform builds](https://www.pyinstaller.org/en/stable/), [GitHub-hosted macOS runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), [Qt macOS support](https://doc.qt.io/qt-6.11/macos.html), [Qt WebEngine deployment](https://doc.qt.io/qt-6.11/qtwebengine-deploying.html).

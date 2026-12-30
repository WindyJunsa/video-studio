# Video Studio

## Big Ear Tutu · Mandarin starter scenes

Click the logo to switch to Chinese. Pick a scene, then choose **Play scene**. The app pauses after the selected dialogue. Press Play again to keep watching the full episode on YouTube. Study captions cover the selected scenes only.

1. [Who’s in the picture?](https://www.youtube.com/watch?v=JslvsIDoBpc&t=107s) introduces family and a homophone joke.
2. [Welcome in](https://www.youtube.com/watch?v=Evy5Br2pzBI&t=111s) practises introductions and polite greetings.
3. [I want that toy!](https://www.youtube.com/watch?v=SXmrYX1fk0k&t=137s) explores requests, refusals and consequences.

The scenes come from the official 大耳朵图图 channel. Each includes six timed captions, tone-marked pinyin, English translations, word meanings and nine activities. All study materials are ready without an AI account. YouTube playback needs a network connection. Existing watchlists and answers are preserved.

Learn Armenian, English and Mandarin Chinese through video, synchronized subtitles, and practice. Click the logo to switch languages. Settings are at the bottom left; click outside Settings to close it. The preparation guide can be hidden.

## Download

[Latest release: Windows, Apple Silicon, Intel Mac, and complete source](https://github.com/WindyJunsa/video-studio/releases/latest)

This is a private repository: sign in with an account that has access. Release downloads remain available rather than expiring as temporary build artifacts do.

- **Windows x64:** extract `VideoStudio-Windows-x64.zip` and run `VideoStudio/VideoStudio.exe`. Keep the whole folder together.
- **Apple Silicon Macs:** use `VideoStudio-macOS-arm64.zip`.
- **Intel Macs:** use `VideoStudio-macOS-x86_64.zip`.
- **Mac installation:** macOS 15 or later; extract the ZIP and move `VideoStudio.app` to Applications. In About This Mac, an M-series Chip means Apple Silicon; an Intel Processor means Intel.

Python, Qt, Node, Codex and the ASR runtime are included in the app packages. No separate Codex installation or API key is required. These are developer builds: Windows is unsigned and macOS is ad-hoc signed, without Apple notarization.

## Ready on first launch

- **Banakum, Season 1 Episode 1:** 666 timed Armenian lines, English translations, contextual word meanings, and the completed episode workbook.
- **Friends Unit 4:** 359 timed English lines plus the supplied textbook activities, matching the command-launch version. The video is the existing official compilation; the app keeps the textbook's full-episode caveat.
- **Banakum Episodes 2–4:** empty for new users; prepare each when wanted.

The two prepared examples are identical across source, Windows, and Mac packages. Updating fills older empty copies while preserving existing transcripts, custom videos, answers, and already-prepared episodes. No personal answers or accounts are shipped.

The first launch uses Armenian. Later launches restore the last selected language and episode. All three languages support adding videos. New English videos get English subtitles and transcript-based practice; they do not inherit the Friends textbook or an Armenian dictionary.

## Accounts, privacy and preparation

Click the logo to cycle through Armenian, English and Chinese. The Mandarin starter opens with an unprepared beginner video. Use Next step to fetch original Chinese captions, import a matching subtitle file or transcribe Mandarin using local Whisper. The player and transcript show Simplified Chinese, tone-marked pinyin and English on separate lines. OpenCC converts Traditional Chinese locally, including previously saved subtitles. Hover or focus a word for its contextual meaning. All nine activities remain available. Review automated translations and segmentation against the recording.

Choose a lesson generator in Settings. It applies to new Armenian and Chinese preparation jobs. Existing workbooks stay available. Different providers use separate translation caches.

- **ChatGPT** uses the existing account connection and Codex allowance.
- **Gemini, Grok or Claude personal** opens a guided exchange. Copy each prompt into a fresh chat, then paste the full JSON answer back into the app. Use text only and leave tools off. Long episodes can require many exchanges. A consumer chat receives the teacher instructions as part of the pasted message.
- **Gemini, Grok or Claude API** uses your own API access. Choose Set model and API key, confirm the model ID and enter your key. The app remembers the provider and model. Enter the key again after closing the app. API usage can cost money. Automatic preparation sends the video title and transcript to your selected provider. No YouTube cookies or account credentials are included in the lesson prompt.

The same teaching instructions and workbook tasks are used across providers for each language. English videos require no model. YouTube sign-in is separate. Whisper downloads a model on first use and processes recordings locally.

Video playback and new subtitle downloads require internet access. Set a local HTTP proxy in Settings if needed; Windows defaults to port 7897, Mac to a direct connection. Download failures caused by provider verification still require the user's verification step.

User data is separate from the packages: `%LOCALAPPDATA%/VideoStudio` on Windows, `~/Library/Application Support/VideoStudio` on Mac, and `data/` for source launches. Saved credentials use the operating system's secure store. Export learning backups from the sidebar.

## Performance

The UI now receives field-level changes instead of repeatedly transferring the whole library. Status-only or background changes do not rebuild the current transcript and activity. Repeated lyric rendering was removed; visible transcript and lyric windows remain bounded to 60 lines. The offline dictionary loads on demand; contextual starter meanings remain immediately available. Windows uses normal hardware rendering rather than forcing software rendering.

The same local 10,000-line UI regression improved from 1,032 ms to 394–463 ms in measured runs (a synthetic DOM test, not a promise for every machine). A fresh native source launch was ready in approximately 4.1 seconds on the development PC. Network downloads, CPU speech recognition, and provider generation remain dependent on the machine and service. Existing completed work is reused.

If a Windows graphics driver has problems, start with `VIDEO_STUDIO_SOFTWARE_RENDERING=1` for software rendering. `VIDEO_STUDIO_DATA_DIR` can specify a separate data directory for diagnostics or portable use.

## Run from source / command launcher

Use Python 3.12 and install `requirements-desktop.txt` in a virtual environment. Run `python bundle_codex.py` and `python bundle_node.py` on Windows; on Mac use `python bundle_macos.py --arch arm64` or `--arch x86_64`, then place its verified runtime folders under `runtime/`. Start with `python app.py`; on Windows `Start.cmd` uses `.venv`, the existing user Miniconda installation, or `pythonw` on PATH.

## Build and verify

Run **Actions → Build desktop release → Run workflow**. It runs the offline tests, builds Windows x64 and both Mac architectures, validates the prepared starters and native interfaces, and publishes the four downloads together. A failed platform prevents publishing an incomplete release.

Locally use `python run_tests.py`; UI tests use Node 26, `npm install`, then `npm test`. Native downloader and authenticated integration experiments are separate from the offline suite and are not run automatically. Build Windows with `python build_windows_release.py`; build Mac on macOS with `python build_macos.py`.

The source archive includes the application, build scripts, starter lessons, licence attribution, and tests. It excludes accounts, cookies, personal answers, recordings, raw preparation caches, and generated runtime folders. Live YouTube playback, completed account sign-in, audio output, and microphone access still need user-device testing; automated startup and rendering checks do not establish those external interactions.

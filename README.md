# Video Studio

A desktop app for learning Armenian and English through video, subtitles, and guided practice. Click the logo to switch language. Settings are in the bottom-left corner; lesson preparation can be collapsed.

## Mac downloads

For macOS 15 or later:

| Mac | Download |
| --- | --- |
| Apple Silicon (M-series) | [VideoStudio for Apple Silicon](https://github.com/WindyJunsa/video-studio/actions/runs/46140645368/artifacts/15261013598) |
| Intel | [VideoStudio for Intel](https://github.com/WindyJunsa/video-studio/actions/runs/46140645368/artifacts/15261693820) |

Sign in to GitHub with access to this private repository. Extract the artifact ZIP, then the app ZIP inside it, and move `VideoStudio.app` to Applications. Python, Node, and Codex are bundled. Each user signs in with their own account inside the app.

Both builds passed native dependency, runtime, and signature checks on 28 November 2026. These are ad-hoc signed developer builds, not Apple-notarized releases. Live playback and completed sign-in still need device testing. See [Mac installation, validation, and build instructions](MACOS-BUILD.md).

Downloads expire on **12 December 2026**. Save a copy or use **Actions → Build Mac apps → Run workflow** to generate fresh builds. Successful builds automatically trigger the separate interface checks.

## Privacy

This repository contains application sources and starter lessons only. Saved accounts, browser sessions, recordings, and personal learning progress are excluded. End users store their data locally.

## Verified on cloud Macs

[Armenian and English interface checks passed on both Apple Silicon and Intel](https://github.com/WindyJunsa/video-studio/actions/runs/46141478372). Each packaged app was launched and its rendered lesson, preparation guide, and native window screenshot checked. This does not yet verify live YouTube playback, completed sign-in, or microphone recording.

# Grabbit

A simple desktop app for downloading videos from **YouTube, Facebook, Instagram, X (Twitter) and TikTok**, for Windows and macOS.

Paste a link, pick a quality (Best, 1080p, 720p, 480p, 360p or audio-only MP3), and Grabbit saves the file to your Downloads folder.

<p align="center">
  <img src="docs/grabbit-guide.jpg" alt="Grabbit guide: features, how to download from GitHub, Windows and Mac install steps, how it works, and a QR code to the download page" width="800">
</p>

## Download

Get **Grabbit-App.zip** from the [latest release](../../releases/latest), unzip it, and follow the steps for your computer below.

### Windows 10 / 11

1. Open the `Windows` folder and double-click **Install Grabbit.bat**.
   If Windows shows "Windows protected your PC", click **More info → Run anyway**.
2. The first time, it installs Python, ffmpeg and Deno with winget (a few minutes).
3. Grabbit opens, and a **Grabbit** icon appears on your desktop and in the Start menu.

To uninstall: **Settings → Apps → Installed apps → Grabbit → Uninstall**.

### macOS 11 or later

1. Drag **Grabbit.app** from the `Mac` folder into **Applications**.
2. Open it. If macOS says *"Apple could not verify Grabbit"*, click **Done**, then either:
   - go to **System Settings → Privacy & Security** and click **Open Anyway**, or
   - run this once in Terminal: `xattr -dr com.apple.quarantine /Applications/Grabbit.app`
3. On first launch, a Terminal window installs Homebrew, Python, ffmpeg and Deno.
   It asks for your Mac password once (nothing shows while you type). Takes 5–15 minutes.
4. Grabbit opens by itself. After that, open it like any other app.

## How it works

Grabbit is a small Python app built on [yt-dlp](https://github.com/yt-dlp/yt-dlp):

- `app/app.py` opens the Grabbit window ([pywebview](https://pywebview.flowrl.com/)) and runs a local helper.
- `app/server.py` is that helper. It listens only on `127.0.0.1` (your own computer) and runs yt-dlp.
- `app/index.html` is the interface.
- yt-dlp updates itself in the background, so sites keep working.
- ffmpeg is used for the best quality and MP3; Deno helps yt-dlp with YouTube.

| Folder | Contents |
|---|---|
| `app/` | The app (shared by Windows and Mac), icons, Windows shortcut/uninstall scripts, Mac setup script |
| `win/` | Windows installer |
| `mac/` | Mac app bundle files (`Info.plist`, launcher, icon) |

## Good to know

- Private or login-only posts can't be downloaded, and some videos are blocked in some countries.
- Grabbit isn't signed with Microsoft or Apple certificates, which is why both systems warn the first time.

## Please download responsibly

Only download videos you own or have permission to save, and respect creators and each platform's terms of service.

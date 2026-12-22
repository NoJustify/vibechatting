# VibeChatting

Chat translation and Ukrainian dictation for Linux (KDE Plasma 6, GNOME), Windows and macOS.
KDE is the only one tried on a real computer; GNOME, Windows and macOS are experimental.
[Claude Code](https://claude.com/claude-code) translates using your subscription; speech recognition runs locally.

"My language" in settings (the system language by default) is what incoming translations and back-translations are shown in.
The interface itself is available in Ukrainian and English; other languages get the English one. Dictation is Ukrainian only.

> **About this project.** I'm a web developer, and I built this for my own needs. It is vibe-coded: I don't know
> Python at all. I'd love to hear your feedback, and I'll be glad if it helps someone else too.

| Keys | What it does |
|---|---|
| `Ctrl+Alt+PageUp` | Translates your message in the input field and puts the translation back |
| `Ctrl+Alt+PageDown` | Translates the selected incoming message and suggests a reply. With nothing selected, replies based on a screenshot of the window |
| `Alt+Space` (hold) | Dictation: text appears as you speak and is pasted into the field when you release |

Your messages are translated into one of 20 languages: English, Hebrew, German, Polish, Spanish, French,
Italian, Portuguese, Dutch, Czech, Slovak, Romanian, Lithuanian, Turkish, Arabic, Hindi, Chinese, Japanese, Korean
or Russian. The app never presses Enter.

## What gets sent where

- **Translation:** the selected text and a **screenshot of the active window** are sent to Claude. Don't use it on windows showing anything you aren't allowed to share.
- **Dictation:** audio is processed only on your computer.
- To grab text, the app presses `Ctrl+C` / `Ctrl+A`. **Don't use it in a terminal:** `Ctrl+C` will interrupt the running command.

## Requirements

**Translation**
- [Claude Code](https://claude.com/claude-code), signed in with a subscription, and an internet connection.
- Linux: KDE Plasma 6 on Wayland (tested on Arch Linux). Windows 10/11 with Python 3.11+ (experimental).

**Dictation** (optional), with the default Parakeet UK model
- About 1.1 GB of disk space afterwards. Setting it up downloads about 3 GB and temporarily needs up to 8 GB free,
  because the model is converted to ONNX on your computer.
- About 1.5 GB of RAM while dictating.
- No graphics card needed: it runs on the CPU, without PyTorch. A GPU is optional and not always faster.
- A microphone.

Measured on an AMD Ryzen 7 7735HS (16 threads): loading the model takes under a second and transcribing 10 seconds
of audio about half a second (test signals, not speech). A slower processor will take longer.
The Whisper model needs PyTorch (about 1.6 GB more) and has not been measured.

## Download

Ready-made packages are on the [Releases](https://github.com/NoJustify/vibechatting/releases) page: `.exe` for Windows,
`.dmg` for macOS, `.deb` and `.rpm` for Linux. For Arch there is a [PKGBUILD](packaging/aur/PKGBUILD).
After installing, open VibeChatting from the app menu.

## Installation from source (Linux)

```bash
make install
```

Other targets: `make help`.

The installer checks dependencies (on Arch it offers to install missing ones), assigns the hotkeys and starts the dictation service.
It asks whether to set up dictation: about 3 GB to download and a few minutes to convert.
To install it right away: `make dictation`.

On first run the system asks you to allow keyboard control. If a hotkey is already taken (KRunner holds `Alt+Space`
by default), the settings window tells you what holds it: pick another one or free it in System Settings.

Update: `git pull && make install`. Uninstall (including the model):

```bash
make uninstall
```

## Installation (Windows, experimental)

You need Windows 10/11, Python 3.11+ and Claude Code. Not yet tested on a real computer.

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1 -Dictation
```

Same hotkeys and features. The tray icon holds the hotkeys: if you quit it, they stop working.
Windows running as administrator don't accept the key presses. Uninstall: `install.ps1 -Remove`.

### GNOME (experimental)

Needs GNOME 48 or newer on Wayland. The system asks you to confirm the hotkeys and keyboard control.
Instead of the active window, the whole screen is captured for translation. The tray icon needs the AppIndicator extension.

### macOS (experimental)

Allow Accessibility, Microphone and Screen Recording for VibeChatting. In the hotkeys, `Ctrl` means Command and `Alt` means Option.
The whole main screen is captured for translation. The app is not notarized: right-click → Open the first time.

## Settings

Open "VibeChatting" from the app menu or the tray icon:

- hotkeys, with a check that they're free;
- choosing and downloading the dictation model (Parakeet UK or Whisper large-v3 turbo);
- microphone, with a test recording;
- running dictation on the CPU or the GPU (WebGPU), with a speed test that picks the faster one;
- your language, or "use the system language";
- Claude Code status.

The keys in the table above are the defaults.

- `rules.md` in `~/.config/vibechatting/` (Windows: `%APPDATA%\vibechatting\`): translation rules (tone, form of address, terms).
- Preset buttons are added right in the translation window.
- `VIBECHATTING_MODEL`: the Claude model, `sonnet` by default.

## Credits

Speech recognition: [parakeet-tdt-0.6b-v3-uk](https://huggingface.co/ihnatov-yuri/parakeet-tdt-0.6b-v3-uk)
(Yuri Ihnatov, based on NVIDIA Parakeet), licensed CC BY 4.0. The model is downloaded during installation and is not part of this repository.

## License

MIT

# VibeChatting

Chat translation and Ukrainian dictation for KDE Plasma 6 (Wayland) and Windows (experimental).
[Claude Code](https://claude.com/claude-code) translates using your subscription; speech recognition runs locally.

The app's interface is in Ukrainian.

| Keys | What it does |
|---|---|
| `Ctrl+Alt+PageUp` | Translates your message in the input field and puts the translation back |
| `Ctrl+Alt+PageDown` | Translates the selected incoming message and suggests a reply. With nothing selected, replies based on a screenshot of the window |
| `Alt+Space` (hold) | Dictation: text appears as you speak and is pasted into the field when you release |

Your messages are translated from Ukrainian into English or Hebrew. The app never presses Enter.

## What gets sent where

- **Translation:** the selected text and a **screenshot of the active window** are sent to Claude. Don't use it on windows showing anything you aren't allowed to share.
- **Dictation:** audio is processed only on your computer.
- To grab text, the app presses `Ctrl+C` / `Ctrl+A`. **Don't use it in a terminal:** `Ctrl+C` will interrupt the running command.

## Installation (Linux)

You need KDE Plasma 6 and Claude Code, signed in. Tested on Arch Linux.

```bash
make install
```

Other targets: `make help`.

The installer checks dependencies (on Arch it offers to install missing ones), assigns the hotkeys and starts the dictation service.
It asks whether to set up dictation: that's about 3.5 GB (PyTorch, Transformers and the model).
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

## Settings

Open "VibeChatting" from the app menu or the tray icon:

- hotkeys, with a check that they're free;
- choosing and downloading the dictation model (Parakeet UK or Whisper large-v3 turbo);
- microphone, with a test recording;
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

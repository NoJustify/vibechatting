**Changes in 0.1.1**

- Translations appear a few seconds sooner.
- Linux: the keyboard permission is asked only once.
- Images, files and passwords stay in the clipboard after using the hotkeys.
- Dictation no longer ignores a key press while the previous one is still being processed.
- Fixed crashes and lost settings around the microphone and the graphics card.

| System | File |
|---|---|
| Windows 10/11 (experimental, not yet tried on a real PC) | `VibeChatting-…-windows-x64.exe` |
| macOS on Apple Silicon (experimental, not yet tried on a real Mac) | `.dmg` |
| Debian 13 / Ubuntu with KDE Plasma 6 or GNOME 48+ | `.deb` |
| Fedora (KDE or GNOME) | `.rpm` |
| Arch Linux | `packaging/aur/PKGBUILD` in the repository |

After installing, open **VibeChatting** from the app menu: hotkeys, dictation model, language.
Translation needs [Claude Code](https://claude.com/claude-code), signed in. Linux needs Wayland; GNOME support is experimental.

macOS: the app is not notarized (right-click → Open the first time). Allow Accessibility, Microphone and Screen Recording when asked. In the hotkeys, Ctrl means Command and Alt means Option.

The Windows installer is not code-signed, so SmartScreen will warn: "More info" → "Run anyway".

#!/bin/bash
# Складає VibeChatting.app разом із Python і пакує в .dmg. Запускається на macOS:  build.sh 0.1.0
set -euo pipefail
version="$1"
python_url="https://github.com/astral-sh/python-build-standalone/releases/download/20250818/cpython-3.13.7%2B20250818-$(uname -m | sed 's/arm64/aarch64/')-apple-darwin-install_only.tar.gz"
app="dist/dmg/VibeChatting.app"
rm -rf dist/dmg
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources/app"
curl -fsSL "$python_url" | tar xz -C "$app/Contents/Resources"
"$app/Contents/Resources/python/bin/python3" -m pip install -q PyQt6 sounddevice
for f in vibechatting system mackeys mac record dictate config models settings i18n parakeet convert speedtest hold; do
    cp "$f.py" "$app/Contents/Resources/app/"
done
cp rules.md presets.json LICENSE "$app/Contents/Resources/app/"
cat > "$app/Contents/MacOS/VibeChatting" <<'SH'
#!/bin/sh
resources="$(cd "$(dirname "$0")/../Resources" && pwd)"
export PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1
"$resources/python/bin/python3" "$resources/app/settings.py" &
exec "$resources/python/bin/python3" "$resources/app/settings.py" --tray
SH
chmod +x "$app/Contents/MacOS/VibeChatting"
cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>VibeChatting</string>
<key>CFBundleIdentifier</key><string>io.github.nojustify.vibechatting</string>
<key>CFBundleExecutable</key><string>VibeChatting</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>$version</string>
<key>LSUIElement</key><true/>
<key>NSMicrophoneUsageDescription</key><string>VibeChatting records your voice for dictation. Audio stays on this Mac.</string>
</dict></plist>
PLIST
codesign --force --deep --sign - "$app"
ln -s /Applications dist/dmg/Applications
hdiutil create -volname VibeChatting -srcfolder dist/dmg -ov -format UDZO "dist/VibeChatting-$version-macos-$(uname -m).dmg"

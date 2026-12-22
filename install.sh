#!/usr/bin/env bash
# Встановлює VibeChatting і призначає клавіші в KDE Plasma 6.
# ./install.sh              — встановити VibeChatting (запитає про диктування)
# ./install.sh --dictation  — разом із диктуванням, без запитання
# ./install.sh --remove     — прибрати (правила в ~/.config/vibechatting лишаються)
set -euo pipefail

src="$(cd "$(dirname "$0")" && pwd)"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
conf="${XDG_CONFIG_HOME:-$HOME/.config}"
app="$data/vibechatting"
apps="$data/applications"

shortcut() { # режим, клавіші
    kwriteconfig6 --file kglobalshortcutsrc --group services \
        --group "vibechatting-$1.desktop" --key _launch "$2"
}

# Служба клавіш KDE пам'ятає старе призначення, тому оновлюємо його й напряму.
apply_now() { # режим, Qt-код клавіші (0 — прибрати)
    busctl --user call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel \
        setForeignShortcutKeys 'asa(ai)' 4 "vibechatting-$1.desktop" _launch "" "" \
        1 4 "$2" 0 0 0 >/dev/null 2>&1 || true
}

units="$conf/systemd/user"

usage() { sed -n '2,5s/^# //p' "$0"; }

ask() { # запитання; «ні», якщо скрипт запущено не в терміналі
    local answer
    [[ -t 0 ]] || return 1
    read -rp "$1 [y/N] " answer
    [[ "$answer" == [yYтТ]* ]]
}

check_dependencies() {
    local missing=() pair
    for pair in python3:python wl-copy:wl-clipboard spectacle:spectacle pw-record:pipewire-audio \
        notify-send:libnotify kwriteconfig6:kconfig kbuildsycoca6:kservice busctl:systemd; do
        command -v "${pair%:*}" >/dev/null || missing+=("${pair#*:}")
    done
    python3 -c 'import PyQt6.QtWidgets' 2>/dev/null || missing+=(python-pyqt6)
    python3 -c 'from gi.repository import Gio' 2>/dev/null || missing+=(python-gobject)
    if ((${#missing[@]})); then
        echo "Бракує пакетів: ${missing[*]}"
        if command -v pacman >/dev/null && ask "Встановити через sudo pacman?"; then
            sudo pacman -S --needed "${missing[@]}"
        else
            echo "Встановіть їх і запустіть скрипт знову (назви — як в Arch Linux)." >&2
            exit 1
        fi
    fi
    command -v claude >/dev/null || [[ -x "$HOME/.local/bin/claude" ]] ||
        echo "Увага: немає Claude Code (команда claude). Переклад не працюватиме, доки не встановите й не увійдете."
}

case "${1:-}" in
"" | --dictation | --remove) ;;
-h | --help) usage; exit 0 ;;
*) usage >&2; exit 2 ;;
esac

if [[ "${1:-}" == "--remove" ]]; then
    systemctl --user disable --now vibechatting-hotkey.service 2>/dev/null || true
    rm -f "$units/vibechatting-hotkey.service"
    busctl --user call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel \
        unregister ss vibechatting dictate >/dev/null 2>&1 || true
    for mode in mine theirs dictate; do
        shortcut "$mode" none
        apply_now "$mode" 0
        rm -f "$apps/vibechatting-$mode.desktop"
    done
    rm -rf "$app"
    kbuildsycoca6 >/dev/null 2>&1
    echo "Прибрано."
    exit 0
fi

check_dependencies
mkdir -p "$app" "$apps" "$conf/vibechatting"

# Розпізнавання мови: бібліотеки та модель, ~3,5 ГБ.
dictation="${1:-}"
if [[ -z "$dictation" && ! -d "$app/models/parakeet-uk" ]] &&
    ask "Встановити диктування (завантажиться близько 3,5 ГБ)?"; then
    dictation=--dictation
fi
if [[ "$dictation" == "--dictation" ]]; then
    python3 -m venv "$app/venv"
    "$app/venv/bin/python" -m pip install -q torch --index-url https://download.pytorch.org/whl/cpu
    "$app/venv/bin/python" -m pip install -q transformers accelerate
    "$app/venv/bin/python" -c 'import sys; from huggingface_hub import snapshot_download
snapshot_download("ihnatov-yuri/parakeet-tdt-0.6b-v3-uk", revision="5c4bcfa",
                  local_dir=sys.argv[1], ignore_patterns=["coreml/*"])' "$app/models/parakeet-uk"
fi
cp "$src/vibechatting.py" "$src/keys.py" "$src/dictate.py" "$src/hotkey.py" "$app/"
cp "$src/rules.md" "$src/presets.json" "$app/"
for file in rules.md presets.json; do
    [[ -f "$conf/vibechatting/$file" ]] || cp "$src/$file" "$conf/vibechatting/$file"
done

entry() { # режим, назва, клавіші
    cat > "$apps/vibechatting-$1.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=$2
Exec=/usr/bin/python3 "$app/vibechatting.py" $1
Icon=accessories-dictionary
NoDisplay=true
StartupNotify=false
X-KDE-Shortcuts=$3
EOF
    shortcut "$1" "$3"
}

entry mine "Перекласти моє повідомлення" "Ctrl+Alt+PgUp"
entry theirs "Перекласти чуже і відповісти" "Ctrl+Alt+PgDown"
# Диктуванню ярлик не потрібен: клавішу тримає служба hotkey.py, бо лише так видно відпускання.
entry dictate "Диктування в поле" none
apply_now dictate 0
kbuildsycoca6 >/dev/null 2>&1
# Ctrl 0x04000000 + Alt 0x08000000 + PgUp 0x01000016 / PgDown 0x01000017
apply_now mine $((0x0D000016))
apply_now theirs $((0x0D000017))
mkdir -p "$units"
cat > "$units/vibechatting-hotkey.service" <<EOF
[Unit]
Description=VibeChatting: диктування, поки тримаєте Alt+Пробіл
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart=/usr/bin/python3 "$app/hotkey.py"
Restart=on-failure

[Install]
WantedBy=graphical-session.target
EOF
# Alt+Пробіл у KDE типово належить KRunner: чужих клавіш не забираємо, лише попереджаємо.
owner="$(busctl --user call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel \
    action i $((0x08000020)) 2>/dev/null || true)"
if [[ "$owner" == *'"'[!\"]* && "$owner" != *'"vibechatting"'* ]]; then
    echo "Увага: Alt+Пробіл уже зайнятий ($owner)."
    echo "Звільніть клавішу в «Параметри системи → Клавіатурні скорочення» й запустіть скрипт знову."
fi
systemctl --user daemon-reload
systemctl --user enable -q vibechatting-hotkey.service
systemctl --user restart vibechatting-hotkey.service

echo "Встановлено. Ctrl+Alt+PgUp — моє, Ctrl+Alt+PgDown — чуже, Alt+Space (тримати) — диктування."
echo "Правила: $conf/vibechatting/rules.md"
echo "Якщо клавіші не реагують, вийдіть із сеансу KDE та зайдіть знову."

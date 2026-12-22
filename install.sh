#!/usr/bin/env bash
# Встановлює VibeChatting у KDE Plasma 6 або GNOME 48+.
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
kde=no
[[ ":${XDG_CURRENT_DESKTOP:-}:" != *:KDE:* ]] || kde=yes

usage() { sed -n '2,5s/^# //p' "$0"; }

ask() { # запитання; «ні», якщо скрипт запущено не в терміналі
    local answer
    [[ -t 0 ]] || return 1
    read -rp "$1 [y/N] " answer
    [[ "$answer" == [yYтТ]* ]]
}

check_dependencies() {
    local missing=() pair
    local needed=(python3:python wl-copy:wl-clipboard pw-record:pipewire-audio notify-send:libnotify busctl:systemd)
    [[ "$kde" == no ]] || needed+=(spectacle:spectacle kwriteconfig6:kconfig kbuildsycoca6:kservice)
    for pair in "${needed[@]}"; do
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
        [[ "$kde" == yes ]] || break
        shortcut "$mode" none
        apply_now "$mode" 0
        rm -f "$apps/vibechatting-$mode.desktop"
    done
    rm -f "$apps/vibechatting.desktop" "$conf/autostart/vibechatting.desktop"
    pkill -f "$app/settings.py" || true
    rm -rf "$app"
    [[ "$kde" == no ]] || kbuildsycoca6 >/dev/null 2>&1
    echo "Прибрано."
    exit 0
fi

check_dependencies
mkdir -p "$app" "$apps" "$conf/vibechatting"

cp "$src"/{vibechatting,keys,dictate,hotkey,config,models,linux,system,settings,i18n,parakeet,convert,speedtest,portal,hold}.py "$app/"
cp "$src/rules.md" "$src/presets.json" "$app/"
for file in rules.md presets.json; do
    [[ -f "$conf/vibechatting/$file" ]] || cp "$src/$file" "$conf/vibechatting/$file"
done

# Розпізнавання мови. Модель і клавіші далі можна змінити у вікні налаштувань.
dictation="${1:-}"
if [[ -z "$dictation" && ! -d "$app/models/parakeet-uk" ]] &&
    ask "Встановити диктування (завантажиться близько 3 ГБ, на диску залишиться близько 1 ГБ)?"; then
    dictation=--dictation
fi
if [[ "$dictation" == "--dictation" ]]; then
    python3 "$app/models.py" parakeet-uk
fi

launcher() { # файл, аргумент
    cat > "$1" <<EOF
[Desktop Entry]
Type=Application
Name=VibeChatting
Comment=Клавіші, модель диктування, мікрофон
Exec=/usr/bin/python3 "$app/settings.py" $2
Icon=accessories-dictionary
Categories=Utility;
StartupNotify=false
EOF
}
mkdir -p "$conf/autostart"
launcher "$apps/vibechatting.desktop" ""
launcher "$conf/autostart/vibechatting.desktop" --tray

mkdir -p "$units"
cat > "$units/vibechatting-hotkey.service" <<EOF
[Unit]
Description=VibeChatting: диктування, поки тримаєте клавішу
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart=/usr/bin/python3 "$app/hotkey.py"
Restart=on-failure

[Install]
WantedBy=graphical-session.target
EOF
systemctl --user daemon-reload
systemctl --user enable -q vibechatting-hotkey.service
python3 "$app/linux.py" apply
pkill -f "$app/settings.py --tray" || true
[[ -z "${WAYLAND_DISPLAY:-}${DISPLAY:-}" ]] || setsid -f python3 "$app/settings.py" --tray >/dev/null 2>&1
# Перший запуск у терміналі: показуємо налаштування.
if [[ -t 0 && ! -f "$conf/vibechatting/settings.json" ]]; then
    setsid -f python3 "$app/settings.py" >/dev/null 2>&1
fi

echo "Встановлено. Клавіші й модель: «VibeChatting» у меню програм або значок у треї."
echo "Правила: $conf/vibechatting/rules.md"
echo "Якщо клавіші не реагують, вийдіть із сеансу KDE та зайдіть знову."

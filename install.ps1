# Встановлює VibeChatting у Windows 10/11.
#   .\install.ps1              — встановити або оновити
#   .\install.ps1 -Dictation   — разом із моделлю диктування (≈3 ГБ завантаження, ≈1 ГБ на диску)
#   .\install.ps1 -Remove      — прибрати (правила в %APPDATA%\vibechatting лишаються)
param([switch]$Dictation, [switch]$Remove)
$ErrorActionPreference = "Stop"

$app = Join-Path $env:LOCALAPPDATA "vibechatting"
$conf = Join-Path $env:APPDATA "vibechatting"
$menu = Join-Path ([Environment]::GetFolderPath("Programs")) "VibeChatting.lnk"
$startup = Join-Path ([Environment]::GetFolderPath("Startup")) "VibeChatting.lnk"

function Stop-App {
    Get-CimInstance Win32_Process -Filter "Name LIKE 'python%'" |
        Where-Object { $_.CommandLine -like "*$app*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

function Assert-Ok($what) { if ($LASTEXITCODE -ne 0) { throw "Не вдалося: $what" } }

Stop-App
if ($Remove) {
    Remove-Item $menu, $startup -ErrorAction SilentlyContinue
    Remove-Item $app -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "Прибрано."
    exit 0
}

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Немає Python. Встановіть: winget install Python.Python.3.13"
}
New-Item -ItemType Directory -Force $app, $conf | Out-Null
$python = Join-Path $app "venv\Scripts\python.exe"
if (-not (Test-Path $python)) { py -3 -m venv (Join-Path $app "venv"); Assert-Ok "створити venv" }
& $python -m pip install -q PyQt6 sounddevice
Assert-Ok "встановити PyQt6 і sounddevice"

$files = "vibechatting", "system", "winkeys", "windows", "record", "dictate", "config", "models", "settings", "i18n", "parakeet", "convert", "speedtest", "hold"
foreach ($file in $files) { Copy-Item (Join-Path $PSScriptRoot "$file.py") $app -Force }
foreach ($file in "rules.md", "presets.json") {
    Copy-Item (Join-Path $PSScriptRoot $file) $app -Force
    if (-not (Test-Path (Join-Path $conf $file))) { Copy-Item (Join-Path $PSScriptRoot $file) $conf }
}
if ($Dictation) {
    $env:PYTHONUTF8 = "1"
    & $python (Join-Path $app "models.py") parakeet-uk
    Assert-Ok "встановити модель"
}

$pythonw = Join-Path $app "venv\Scripts\pythonw.exe"
$script = Join-Path $app "settings.py"
$shell = New-Object -ComObject WScript.Shell
foreach ($link in @(@($menu, ""), @($startup, " --tray"))) {
    $shortcut = $shell.CreateShortcut($link[0])
    $shortcut.TargetPath = $pythonw
    $shortcut.Arguments = "`"$script`"" + $link[1]
    $shortcut.Save()
}
# Значок у треї тримає гарячі клавіші; вікно налаштувань відкриваємо при першому запуску.
Start-Process $pythonw "`"$script`" --tray"
if (-not (Test-Path (Join-Path $conf "settings.json"))) { Start-Process $pythonw "`"$script`"" }
if (-not (Get-Command claude -ErrorAction SilentlyContinue)) {
    Write-Warning "Немає Claude Code (команда claude): переклад не працюватиме, доки не встановите й не увійдете."
}
Write-Host "Встановлено. Налаштування: «VibeChatting» у меню «Пуск» або значок у треї."

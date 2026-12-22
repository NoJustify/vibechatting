; Inno Setup. CI складає в dist\app програму разом із Python, а звідси виходить один .exe.
#ifndef Version
  #define Version "0.1.0"
#endif

[Setup]
AppId={{6E0B4C52-8F0A-4F6E-9E57-6A6F2B7C1D4A}
AppName=VibeChatting
AppVersion={#Version}
AppPublisher=NoJustify
AppPublisherURL=https://github.com/NoJustify/vibechatting
DefaultDirName={localappdata}\Programs\VibeChatting
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
DisableDirPage=yes
OutputDir=..\..\dist
OutputBaseFilename=VibeChatting-{#Version}-windows-x64
Compression=lzma2
SolidCompression=yes

[Files]
Source: "..\..\dist\app\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{userprograms}\VibeChatting"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\settings.py"""
Name: "{userstartup}\VibeChatting"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\settings.py"" --tray"

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\settings.py"" --tray"; Flags: nowait
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\settings.py"""; Description: "VibeChatting"; Flags: nowait postinstall skipifsilent

[Code]
// Перед оновленням і видаленням зупиняємо програму, інакше файли зайняті.
procedure StopApp;
var
  Code: Integer;
begin
  Exec('powershell.exe', '-NoProfile -Command "Get-Process python, pythonw -ErrorAction SilentlyContinue | ' +
       'Where-Object { $_.Path -like ''' + ExpandConstant('{app}') + '\*'' -or $_.Path -like ''' +
       ExpandConstant('{localappdata}') + '\vibechatting\*'' } | Stop-Process -Force"',
       '', SW_HIDE, ewWaitUntilTerminated, Code);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopApp;
  Result := '';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then StopApp;
end;

; ============================================================================
;  Transcriber Whisper Modern - online (bootstrapping) installer
;  Builds a single small Setup.exe that:
;    - installs the app source per-user (no admin) under %LocalAppData%\Programs
;    - runs scripts\install.bat /auto to download the Python runtime,
;      dependencies and FFmpeg into the install folder
;    - adds a Start Menu entry (+ optional desktop shortcut) and an uninstaller
;  Compile:  tools\innosetup\ISCC.exe installer.iss   ->  installer\*-Setup.exe
; ============================================================================

#define AppName "Whisperbox"
#define AppVersion "1.0.0"
#define AppPublisher "necta"

[Setup]
AppId={{8F3A1C2E-6B4D-4E9A-9C1F-7A2B5D8E3F40}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; per-user, no administrator rights required
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=installer
OutputBaseFilename=Whisperbox-Setup-{#AppVersion}
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\assets\icon.ico
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
DisableReadyPage=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; --- application source (small) ---
Source: "app\*";   DestDir: "{app}\app";   Flags: recursesubdirs createallsubdirs ignoreversion; Excludes: "__pycache__\*,*.pyc"
Source: "scripts\*"; DestDir: "{app}\scripts"; Flags: recursesubdirs createallsubdirs ignoreversion; Excludes: "__pycache__\*,*.pyc"
Source: "assets\icon.svg"; DestDir: "{app}\assets"; Flags: ignoreversion
Source: "assets\icon.ico"; DestDir: "{app}\assets"; Flags: ignoreversion
Source: "requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "requirements-export.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; Start Menu + optional desktop shortcut. Target is created by the bootstrap [Run] step.
Name: "{group}\{#AppName}"; Filename: "{app}\runtime\python\pythonw.exe"; Parameters: "-m app.main"; WorkingDir: "{app}"; IconFilename: "{app}\assets\icon.ico"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\runtime\python\pythonw.exe"; Parameters: "-m app.main"; WorkingDir: "{app}"; IconFilename: "{app}\assets\icon.ico"; Tasks: desktopicon

[Run]
; Download the runtime + dependencies + FFmpeg (needs internet; several minutes).
Filename: "{cmd}"; Parameters: "/c ""{app}\scripts\install.bat"" /auto"; WorkingDir: "{app}"; StatusMsg: "Downloading Python runtime, dependencies and FFmpeg (needs internet; several minutes)..."; Flags: waituntilterminated
; Offer to launch after setup finishes.
Filename: "{app}\runtime\python\pythonw.exe"; Parameters: "-m app.main"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
; Remove what the bootstrap created (Inno doesn't track those). Keep user data: models\, output\.
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\logs"
Type: filesandordirs; Name: "{app}\cache"
Type: filesandordirs; Name: "{app}\app\__pycache__"
Type: files; Name: "{app}\Launcher.exe"
Type: files; Name: "{app}\launcher_error.log"
Type: files; Name: "{app}\config.json"
